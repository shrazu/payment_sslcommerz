import pprint

from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request
from odoo.tools import consteq

from odoo.addons.payment.logging import get_payment_logger

_logger = get_payment_logger(__name__)


class SSLCommerzController(http.Controller):
    _return_url = "/payment/sslcommerz/return"
    _ipn_url = "/payment/sslcommerz/ipn"

    @http.route(
        _return_url,
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
        save_session=False,
    )
    def sslcommerz_return_from_checkout(self, **data):
        """Process the payment data posted by SSLCommerz after redirection (success, fail, cancel).

        The route is flagged with `save_session=False` so that Odoo doesn't assign a new session to
        the customer when the browser drops the session cookie on the cross-site POST from
        SSLCommerz. The redirection to `/payment/status` retrieves the session again.

        :param dict data: The payment data.
        """
        _logger.info("Handling redirection from SSLCommerz with data:\n%s", pprint.pformat(data))
        self._verify_and_process(data)
        return request.redirect("/payment/status")

    @http.route(_ipn_url, type="http", auth="public", methods=["POST"], csrf=False)
    def sslcommerz_ipn(self, **data):
        """Process the Instant Payment Notification (IPN) sent by SSLCommerz.

        :param dict data: The payment data.
        :return: An empty string to acknowledge the notification.
        :rtype: str
        """
        _logger.info("IPN received from SSLCommerz with data:\n%s", pprint.pformat(data))
        self._verify_and_process(data)
        return ""

    @staticmethod
    def _verify_and_process(data):
        """Verify the payment data with SSLCommerz, then record them on the transaction.

        Successful payments are never trusted as posted: they are confirmed with the SSLCommerz
        validation API. Failed and canceled payments carry no `val_id` to validate, so their
        `verify_sign` signature is checked instead.

        :param dict data: The payment data posted by SSLCommerz.
        :rtype: None
        """
        tx_sudo = request.env["payment.transaction"].sudo()._search_by_reference(
            "sslcommerz", data
        )
        if not tx_sudo:
            return

        provider_sudo = tx_sudo.provider_id
        if val_id := data.get("val_id"):
            try:
                verified_data = provider_sudo._sslcommerz_validate_payment(
                    val_id, reference=tx_sudo.reference
                )
            except ValidationError:
                _logger.exception("Unable to validate the payment %s with SSLCommerz.", val_id)
                return
            if verified_data.get("tran_id") != tx_sudo.reference:
                _logger.warning(
                    "Validation of %s by SSLCommerz returned no payment for transaction %s:\n%s",
                    val_id,
                    tx_sudo.reference,
                    pprint.pformat(verified_data),
                )
                return
            tx_sudo._record({**data, **verified_data})
        else:
            received_signature = data.get("verify_sign")
            expected_signature = provider_sudo._sslcommerz_calculate_signature(data)
            if not (
                received_signature
                and expected_signature
                and consteq(received_signature, expected_signature)
            ):
                _logger.warning(
                    "Ignored SSLCommerz data with missing or invalid signature for transaction %s.",
                    tx_sudo.reference,
                )
                return
            tx_sudo._record(data)
