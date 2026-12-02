import hashlib

from odoo import fields, models
from odoo.exceptions import ValidationError

from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_sslcommerz import const

_logger = get_payment_logger(__name__)


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    code = fields.Selection(
        selection_add=[("sslcommerz", "SSLCommerz")], ondelete={"sslcommerz": "set default"}
    )
    sslcommerz_store_id = fields.Char(
        string="SSLCommerz Store ID", required_if_provider="sslcommerz", copy=False
    )
    sslcommerz_store_passwd = fields.Char(
        string="SSLCommerz Store Password",
        required_if_provider="sslcommerz",
        copy=False,
        groups="base.group_system",
    )

    # === COMPUTE METHODS === #

    def _compute_feature_support_fields(self):
        """Override of `payment` to enable refunds."""
        super()._compute_feature_support_fields()
        self.filtered(lambda p: p.code == "sslcommerz").update({"support_refund": "partial"})

    # === BUSINESS METHODS === #

    def _get_supported_currencies(self):
        """Override of `payment` to return the supported currencies."""
        supported_currencies = super()._get_supported_currencies()
        if self.code == "sslcommerz":
            supported_currencies = supported_currencies.filtered(
                lambda c: c.name in const.SUPPORTED_CURRENCIES
            )
        return supported_currencies

    def _get_default_payment_method_codes(self):
        """Override of `payment` to return the default payment method codes."""
        self.ensure_one()
        if self.code != "sslcommerz":
            return super()._get_default_payment_method_codes()
        return const.DEFAULT_PAYMENT_METHOD_CODES

    def _sslcommerz_get_api_url(self):
        """Return the base URL of the SSLCommerz API, depending on the provider's mode."""
        self.ensure_one()
        return const.API_URLS["live" if self.is_live else "test"]

    def _sslcommerz_calculate_signature(self, data):
        """Compute the `verify_sign` of the data posted by SSLCommerz.

        SSLCommerz lists the signed fields in `verify_key`. The signature is the MD5 of these
        fields, plus `store_passwd` (itself MD5-hashed), sorted by key and joined as a query string.

        :param dict data: The payment data posted by SSLCommerz.
        :return: The expected signature, or None if the data don't list the signed fields.
        :rtype: str|None
        """
        self.ensure_one()
        verify_key = data.get("verify_key")
        if not verify_key:
            return None

        signed_values = {key: data.get(key, "") for key in verify_key.split(",")}
        signed_values["store_passwd"] = hashlib.md5(
            (self.sslcommerz_store_passwd or "").encode()
        ).hexdigest()
        signing_string = "&".join(f"{key}={signed_values[key]}" for key in sorted(signed_values))
        return hashlib.md5(signing_string.encode()).hexdigest()

    def _sslcommerz_validate_payment(self, val_id, reference=None):
        """Confirm a payment with the SSLCommerz validation API.

        :param str val_id: The validation id posted by SSLCommerz.
        :param str reference: The reference of the transaction, for the logs.
        :return: The validated payment data.
        :rtype: dict
        :raise ValidationError: If the request fails.
        """
        self.ensure_one()
        return self._send_api_request(
            "GET",
            const.VALIDATION_ENDPOINT,
            params={
                "val_id": val_id,
                "store_id": self.sslcommerz_store_id,
                "store_passwd": self.sslcommerz_store_passwd,
                "format": "json",
                "v": 1,
            },
            reference=reference,
        )

    def _sslcommerz_send_refund_api_request(self, params, reference=None):
        """Call the SSLCommerz refund API (initiation or status query).

        :param dict params: The request-specific query parameters.
        :param str reference: The reference of the refund transaction, for the logs.
        :return: The response data.
        :rtype: dict
        :raise ValidationError: If the request fails or SSLCommerz rejects the credentials.
        """
        self.ensure_one()
        response_data = self._send_api_request(
            "GET",
            const.REFUND_ENDPOINT,
            params={
                **params,
                "store_id": self.sslcommerz_store_id,
                "store_passwd": self.sslcommerz_store_passwd,
                "format": "json",
                "v": 1,
            },
            reference=reference,
        )
        api_connect = response_data.get("APIConnect")
        if api_connect != "DONE":
            raise ValidationError(self.env._(
                "SSLCommerz rejected the refund request (%(code)s): %(reason)s",
                code=api_connect,
                reason=response_data.get("errorReason") or self.env._(
                    "check the store credentials, and that the public IP of this server is"
                    " registered with SSLCommerz (required in live mode)."
                ),
            ))
        return response_data

    # === REQUEST HELPERS === #

    def _log_request(self, method, url, payload, *, reference=None):
        """Override of `payment` to keep the store password out of the logs."""
        if self.code == "sslcommerz" and isinstance(payload, dict) and "store_passwd" in payload:
            payload = {**payload, "store_passwd": "********"}
        return super()._log_request(method, url, payload, reference=reference)

    def _log_response(self, response, *, reference=None):
        """Override of `payment` to keep the store password, sent in the query string of
        validation requests, out of the logs."""
        if self.code != "sslcommerz":
            return super()._log_response(response, reference=reference)
        log_values = {
            "code": response.status_code,
            "status": response.reason,
            "url": response.url.split("?", 1)[0],
            "ref": reference or f"provider {self.id}",
            "data": response.text,
        }
        log_msg = "Received HTTP %(code)s %(status)s API response from %(url)s for %(ref)s.\n%(data)s"
        if response.ok:
            _logger.info(log_msg, log_values)
        else:
            _logger.error(log_msg, log_values)
        return None

    def _build_request_url(self, endpoint, **kwargs):
        """Override of `payment` to build the request URL."""
        if self.code != "sslcommerz":
            return super()._build_request_url(endpoint, **kwargs)
        return f"{self._sslcommerz_get_api_url()}{endpoint}"

    def _parse_response_error(self, response):
        """Override of `payment` to parse the error message."""
        if self.code != "sslcommerz":
            return super()._parse_response_error(response)
        try:
            content = response.json()
        except ValueError:
            return response.text
        return content.get("failedreason") or content.get("APIConnect") or response.text
