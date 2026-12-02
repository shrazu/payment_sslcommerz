from urllib.parse import parse_qsl, urlsplit, urlunsplit

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import urls

from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_sslcommerz import const
from odoo.addons.payment_sslcommerz.controllers.main import SSLCommerzController

_logger = get_payment_logger(__name__)


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    sslcommerz_bdt_amount = fields.Float(
        string="SSLCommerz Amount (BDT)",
        help="The amount SSLCommerz settled (payments) or refunded (refunds), in BDT. It differs"
        " from the amount of payments made in a foreign currency, which SSLCommerz converts.",
        digits=(16, 2),
        readonly=True,
        copy=False,
    )

    def _get_specific_rendering_values(self, processing_values):
        """Override of `payment` to open an SSLCommerz session and redirect to its checkout page.

        Note: self.ensure_one() from `_get_processing_values`.

        :param dict processing_values: The generic processing values of the transaction.
        :return: The dict of provider-specific rendering values.
        :rtype: dict
        :raise ValidationError: If SSLCommerz refuses to open the session.
        """
        if self.provider_code != "sslcommerz":
            return super()._get_specific_rendering_values(processing_values)

        session_data = self._sslcommerz_create_session()
        gateway_url = self._sslcommerz_get_gateway_url(session_data)

        # The redirect form is submitted with GET, which drops the query string of its action: pass
        # the query parameters of the gateway URL as form inputs instead.
        split_url = urlsplit(gateway_url)
        return {
            "api_url": urlunsplit(split_url._replace(query="")),
            "http_method": "get",
            "url_params": dict(parse_qsl(split_url.query)),
        }

    def _sslcommerz_get_gateway_url(self, session_data):
        """Return the URL to redirect the customer to.

        Methods with a direct gateway (bKash, Nagad, Rocket) skip the SSLCommerz checkout page and
        open the gateway's own page, when the store offers that gateway.

        :param dict session_data: The session data returned by SSLCommerz.
        :return: The redirection URL.
        :rtype: str
        """
        if gateway := const.DIRECT_GATEWAYS.get(self.payment_method_id.code):
            for gateway_data in session_data.get("desc") or []:
                if gateway_data.get("gw") == gateway and gateway_data.get("redirectGatewayURL"):
                    return gateway_data["redirectGatewayURL"]
            _logger.warning(
                "SSLCommerz offers no %s gateway for transaction %s: opening the checkout page.",
                gateway,
                self.reference,
            )
        return session_data["GatewayPageURL"]

    def _sslcommerz_create_session(self):
        """Open a payment session with SSLCommerz.

        :return: The session data, including the `GatewayPageURL` to redirect the customer to.
        :rtype: dict
        :raise ValidationError: If the request fails or SSLCommerz refuses it.
        """
        self.ensure_one()

        provider = self.provider_id
        base_url = provider.get_base_url()
        return_url = urls.urljoin(base_url, SSLCommerzController._return_url)
        ipn_url = urls.urljoin(base_url, SSLCommerzController._ipn_url)
        payload = {
            "store_id": provider.sslcommerz_store_id,
            "store_passwd": provider.sslcommerz_store_passwd,
            "total_amount": f"{self.amount:.2f}",
            "currency": self.currency_id.name,
            "tran_id": self.reference,
            "success_url": return_url,
            "fail_url": return_url,
            "cancel_url": return_url,
            "ipn_url": ipn_url,
            # Customer information (required by SSLCommerz).
            "cus_name": self.partner_name or "Customer",
            "cus_email": self.partner_email or "",
            "cus_phone": self.partner_phone or "N/A",
            "cus_add1": self.partner_address or "N/A",
            "cus_city": self.partner_city or "N/A",
            "cus_postcode": self.partner_zip or "",
            "cus_state": self.partner_state_id.name or "",
            "cus_country": self.partner_country_id.name or "Bangladesh",
            # Product information (required by SSLCommerz).
            "shipping_method": "NO",
            "num_of_item": 1,
            "product_name": self.reference,
            "product_category": "General",
            "product_profile": "general",
        }
        session_data = provider._send_api_request(
            "POST", const.SESSION_ENDPOINT, data=payload, reference=self.reference
        )
        if session_data.get("status") != "SUCCESS" or not session_data.get("GatewayPageURL"):
            reason = session_data.get("failedreason") or self.env._("Unknown error")
            raise ValidationError(
                self.env._("SSLCommerz could not open the payment session: %s", reason)
            )
        return session_data

    def _send_refund_request(self):
        """Override of `payment` to send a refund request to SSLCommerz.

        Note: self.ensure_one() from `_refund`.
        """
        if self.provider_code != "sslcommerz":
            return super()._send_refund_request()

        source_tx = self.source_transaction_id
        if not source_tx.provider_reference:
            raise ValidationError(self.env._(
                "The payment %s has no SSLCommerz bank transaction id to refund.",
                source_tx.reference,
            ))

        # SSLCommerz refunds in BDT. Save the BDT amount before the request: the write is rolled back
        # with the refund if the request fails.
        refund_bdt_amount = self._sslcommerz_compute_refund_bdt_amount()
        self.with_context(payment_safe_write=True).sslcommerz_bdt_amount = refund_bdt_amount

        refund_trans_id = self.reference
        if len(refund_trans_id) > const.REFUND_TRANS_ID_MAX_LENGTH:
            refund_trans_id = f"ODOO-R-{self.id}"
        refund_data = self.provider_id._sslcommerz_send_refund_api_request(
            {
                "bank_tran_id": source_tx.provider_reference,
                "refund_trans_id": refund_trans_id,
                "refund_amount": f"{refund_bdt_amount:.2f}",
                "refund_remarks": self.env._("Refund of %s", source_tx.reference),
                "refe_id": self.reference,
            },
            reference=self.reference,
        )
        status = refund_data.get("status")
        if status != "success":
            # `processing` here means a refund of this payment is already in progress.
            raise ValidationError(self.env._(
                "SSLCommerz could not initiate the refund (%(status)s): %(reason)s",
                status=status,
                reason=refund_data.get("errorReason") or "-",
            ))
        self._record(refund_data)

    def _sslcommerz_compute_refund_bdt_amount(self):
        """Compute the amount to refund in BDT, the currency SSLCommerz refunds in.

        BDT refunds are refunded as is. Refunds of foreign currency payments are converted at the
        rate SSLCommerz applied to the payment (its BDT amount over its original amount), so that
        all the refunds of a payment never exceed the BDT amount SSLCommerz settled for it.

        Note: self.ensure_one() from `_send_refund_request`.

        :return: The amount to refund, in BDT.
        :rtype: float
        :raise ValidationError: If the BDT amount of the payment is unknown or already refunded.
        """
        amount_to_refund = -self.amount  # Refund transactions are negative.
        if self.currency_id.name == "BDT":
            return amount_to_refund

        source_tx = self.source_transaction_id
        source_bdt_amount = source_tx._sslcommerz_get_bdt_amount()
        other_refunds = source_tx.child_transaction_ids.filtered(
            lambda tx: tx.operation == "refund"
            and tx != self
            # Refunds stay in draft until their initiation response is processed.
            and tx.state not in ("cancel", "error")
        )
        already_refunded_bdt = sum(other_refunds.mapped("sslcommerz_bdt_amount"))
        remaining_bdt = round(source_bdt_amount - already_refunded_bdt, 2)
        if remaining_bdt <= 0:
            raise ValidationError(self.env._(
                "The payment %s was already fully refunded in BDT.", source_tx.reference
            ))

        refunded_amount = -sum(other_refunds.mapped("amount")) + amount_to_refund
        if self.currency_id.compare_amounts(refunded_amount, source_tx.amount) >= 0:
            return remaining_bdt  # Last refund: refund what remains, free of rounding errors.
        bdt_amount = round(source_bdt_amount * amount_to_refund / source_tx.amount, 2)
        return min(bdt_amount, remaining_bdt)

    def _sslcommerz_get_bdt_amount(self):
        """Return the BDT amount SSLCommerz settled for this payment, fetching it if unknown.

        Payments confirmed before the BDT amount was saved don't have it: it is then fetched from
        the SSLCommerz transaction query API and saved.

        :return: The settled amount, in BDT.
        :rtype: float
        :raise ValidationError: If SSLCommerz doesn't return the payment.
        """
        self.ensure_one()
        if self.sslcommerz_bdt_amount:
            return self.sslcommerz_bdt_amount

        query_data = self.provider_id._sslcommerz_send_refund_api_request(
            {"tran_id": self.reference}, reference=self.reference
        )
        payments = [
            payment for payment in query_data.get("element") or []
            if (payment.get("status") or "").upper() in const.PAYMENT_STATUS_MAPPING["done"]
            and payment.get("bank_tran_id") == self.provider_reference
        ]
        if not payments or not payments[0].get("amount"):
            raise ValidationError(self.env._(
                "SSLCommerz returned no settled amount in BDT for the payment %s.", self.reference
            ))
        bdt_amount = float(payments[0]["amount"])
        self.with_context(payment_safe_write=True).sslcommerz_bdt_amount = bdt_amount
        return bdt_amount

    @api.model
    def _sslcommerz_cron_check_refunds(self):
        """Query SSLCommerz for the status of pending refunds, as it sends no notification."""
        refund_txs = self.search([
            ("provider_code", "=", "sslcommerz"),
            ("operation", "=", "refund"),
            ("state", "=", "pending"),
            ("provider_reference", "!=", False),
        ])
        for refund_tx in refund_txs:
            try:
                refund_data = refund_tx.provider_id._sslcommerz_send_refund_api_request(
                    {"refund_ref_id": refund_tx.provider_reference},
                    reference=refund_tx.reference,
                )
            except ValidationError:
                _logger.exception("Unable to check the refund %s.", refund_tx.reference)
                continue
            if refund_data.get("refund_ref_id") == refund_tx.provider_reference:
                refund_tx._record(refund_data)

    @api.model
    def _extract_reference(self, provider_code, payment_data):
        """Override of `payment` to extract the reference from the payment data."""
        if provider_code != "sslcommerz":
            return super()._extract_reference(provider_code, payment_data)
        return payment_data.get("tran_id")

    def _apply_updates(self, payment_data):
        """Override of `payment` to update the transaction based on the payment data."""
        if self.provider_code != "sslcommerz":
            return super()._apply_updates(payment_data)

        if self.operation == "refund":
            self._sslcommerz_apply_refund_updates(payment_data)
            return

        # Update the provider reference: `bank_tran_id` is the one SSLCommerz needs for refunds.
        if provider_reference := payment_data.get("bank_tran_id") or payment_data.get("val_id"):
            self.provider_reference = provider_reference

        # Save the amount SSLCommerz settled in BDT, needed to refund foreign currency payments.
        if payment_data.get("currency") == "BDT" and payment_data.get("amount"):
            self.sslcommerz_bdt_amount = float(payment_data["amount"])

        # Update the payment method with the one the customer actually used.
        if payment_method := self._sslcommerz_find_payment_method(payment_data):
            self.payment_method_id = payment_method

        # Update the payment state.
        status = (payment_data.get("status") or "").upper()
        if status in const.PAYMENT_STATUS_MAPPING["done"]:
            if payment_data.get("risk_level") == const.HIGH_RISK_LEVEL:
                self._set_pending(state_message=self.env._(
                    "SSLCommerz flagged this payment as risky (%s). Check it in the SSLCommerz"
                    " merchant panel before delivering.",
                    payment_data.get("risk_title") or "high risk",
                ))
            else:
                self._set_done()
        elif status in const.PAYMENT_STATUS_MAPPING["pending"]:
            self._set_pending()
        elif status in const.PAYMENT_STATUS_MAPPING["cancel"]:
            self._set_canceled()
        elif status in const.PAYMENT_STATUS_MAPPING["error"]:
            self._set_error(self.env._(
                "The payment failed (%(status)s: %(reason)s). Please try again.",
                status=status,
                reason=payment_data.get("error") or payment_data.get("failedreason") or "-",
            ))
        else:
            _logger.warning(
                "Received data with invalid payment status (%s) for transaction %s.",
                status,
                self.reference,
            )
            self._set_error(self.env._("Unknown payment status: %s", status))

    def _sslcommerz_apply_refund_updates(self, refund_data):
        """Update a refund transaction based on SSLCommerz refund data.

        :param dict refund_data: The response of the refund initiation or status query.
        :rtype: None
        """
        if refund_ref_id := refund_data.get("refund_ref_id"):
            self.provider_reference = refund_ref_id

        status = (refund_data.get("status") or "").lower()
        if status in const.REFUND_STATUS_MAPPING["pending"]:
            self._set_pending()
        elif status in const.REFUND_STATUS_MAPPING["done"]:
            self._set_done()
        elif status in const.REFUND_STATUS_MAPPING["cancel"]:
            self._set_canceled(state_message=self.env._("SSLCommerz cancelled the refund."))
        elif status in const.REFUND_STATUS_MAPPING["error"]:
            self._set_error(self.env._(
                "The refund failed: %s", refund_data.get("errorReason") or "-"
            ))
        else:
            _logger.warning(
                "Received refund data with invalid status (%s) for transaction %s.",
                status,
                self.reference,
            )

    def _sslcommerz_find_payment_method(self, payment_data):
        """Return the payment method matching the gateway the customer used, if any.

        :param dict payment_data: The payment data sent by SSLCommerz.
        :return: The matching payment method, or an empty recordset.
        :rtype: payment.method
        """
        brand = (payment_data.get("card_brand") or "").upper()
        card_type = (payment_data.get("card_type") or "").upper()
        direct_codes = [
            code for prefix, code in const.CARD_TYPE_PREFIXES.items()
            if card_type.startswith(prefix)
        ]
        if direct_codes:
            code = direct_codes[0]
        elif "MOBILE" in brand:
            code = "mobile"
        elif brand in ("IB", "INTERNETBANKING") or "INTERNET" in brand:
            code = "bank"
        elif "VISA" in brand or card_type.startswith("VISA"):
            code = "visa"
        elif "MASTER" in brand or card_type.startswith("MASTER"):
            code = "mastercard"
        elif "AMEX" in brand or "AMERICAN" in brand or card_type.startswith("AMEX"):
            code = "amex"
        else:
            return self.env["payment.method"]
        return self.provider_id.with_context(active_test=False).payment_method_ids.filtered(
            lambda pm: pm.code == code
        )[:1]

    def _extract_amount_data(self, payment_data):
        """Override of `payment` to extract the amount and currency from the payment data.

        SSLCommerz converts foreign currencies to BDT: `currency_type` and `currency_amount` hold
        the amount in the transaction's original currency.
        """
        if self.provider_code != "sslcommerz":
            return super()._extract_amount_data(payment_data)
        if self.operation == "refund":
            return None  # The refund status data carry no amount.

        amount = payment_data.get("currency_amount") or payment_data.get("amount")
        currency_code = payment_data.get("currency_type") or payment_data.get("currency")
        return {
            "amount": float(amount) if amount else None,
            "currency_code": currency_code,
            "precision_digits": 2,
        }
