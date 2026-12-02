from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.payment_sslcommerz.tests.common import SSLCommerzCommon

PROVIDER_PATH = "odoo.addons.payment.models.payment_provider.PaymentProvider"



@tagged("post_install", "-at_install")
class TestPaymentTransaction(SSLCommerzCommon):
    def test_rendering_values_redirect_to_gateway(self):
        tx = self._create_transaction(flow="redirect")
        session = {
            "status": "SUCCESS",
            "GatewayPageURL": "https://sandbox.sslcommerz.com/EasyCheckOut/testcde?a=1",
        }
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value=session) as send_mock:
            values = tx._get_specific_rendering_values(None)
        self.assertEqual(values, {
            "api_url": "https://sandbox.sslcommerz.com/EasyCheckOut/testcde",
            "http_method": "get",
            "url_params": {"a": "1"},
        })
        payload = send_mock.call_args.kwargs["data"]
        self.assertEqual(payload["tran_id"], tx.reference)
        self.assertEqual(payload["total_amount"], "1111.11")
        self.assertEqual(payload["currency"], "EUR")

    def _get_method(self, code):
        return self.sslcommerz.with_context(active_test=False).payment_method_ids.filtered(
            lambda pm: pm.code == code
        )

    def test_direct_gateway_method_skips_checkout_page(self):
        tx = self._create_transaction(flow="redirect", payment_method_id=self._get_method("bkash").id)
        session = {
            "status": "SUCCESS",
            "GatewayPageURL": "https://sandbox.sslcommerz.com/EasyCheckOut/testcde",
            "desc": [
                {"gw": "nagad", "redirectGatewayURL": "https://gw.example/nagad?x=1"},
                {"gw": "bkash", "redirectGatewayURL": "https://gw.example/bkash?ssl_id=42&Q=REDIRECT"},
            ],
        }
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value=session):
            values = tx._get_specific_rendering_values(None)
        self.assertEqual(values["api_url"], "https://gw.example/bkash")
        self.assertEqual(values["url_params"], {"ssl_id": "42", "Q": "REDIRECT"})

    def test_missing_direct_gateway_falls_back_to_checkout_page(self):
        tx = self._create_transaction(flow="redirect", payment_method_id=self._get_method("rocket").id)
        session = {
            "status": "SUCCESS",
            "GatewayPageURL": "https://sandbox.sslcommerz.com/EasyCheckOut/testcde",
            "desc": [{"gw": "bkash", "redirectGatewayURL": "https://gw.example/bkash"}],
        }
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value=session):
            values = tx._get_specific_rendering_values(None)
        self.assertEqual(values["api_url"], "https://sandbox.sslcommerz.com/EasyCheckOut/testcde")

    def test_payment_method_from_card_type(self):
        tx = self._create_transaction(flow="redirect")
        for card_type, brand, code in (
            ("NAGAD-Nagad", "MOBILEBANKING", "nagad"),
            ("DBBLMOBILEB-Dbbl Mobile Banking", "MOBILEBANKING", "rocket"),
            ("UPAY-Upay", "MOBILEBANKING", "mobile"),
            ("VISA-Dutch Bangla", "VISA", "visa"),
        ):
            method = tx._sslcommerz_find_payment_method({"card_type": card_type, "card_brand": brand})
            self.assertEqual(method.code, code, card_type)

    def test_session_failure_raises(self):
        tx = self._create_transaction(flow="redirect")
        session = {"status": "FAILED", "failedreason": "Store Credential Error"}
        with (
            patch(f"{PROVIDER_PATH}._send_api_request", return_value=session),
            self.assertRaises(ValidationError),
        ):
            tx._get_specific_rendering_values(None)

    def test_api_url_depends_on_mode(self):
        self.assertIn("sandbox", self.sslcommerz._build_request_url("/x"))
        self.sslcommerz.is_live = True
        self.assertIn("securepay", self.sslcommerz._build_request_url("/x"))

    def test_search_by_reference_returns_tx(self):
        tx = self._create_transaction(flow="redirect")
        found = self.env["payment.transaction"]._search_by_reference(
            "sslcommerz", self.posted_data
        )
        self.assertEqual(tx, found)

    def test_processing_valid_payment_confirms_tx(self):
        self._disable_process_patcher()
        tx = self._create_transaction(flow="redirect")
        tx.with_context(payment_safe_write=True)._process(self.validated_data)
        self.assertEqual(tx.state, "done")
        self.assertEqual(tx.provider_reference, "251202123456789")
        self.assertEqual(tx.payment_method_id.code, "bkash")
        self.assertEqual(tx.sslcommerz_bdt_amount, 150000.0)

    def test_processing_amount_mismatch_sets_error(self):
        self._disable_process_patcher()
        tx = self._create_transaction(flow="redirect")
        data = {**self.validated_data, "currency_amount": "1.00"}
        tx.with_context(payment_safe_write=True)._process(data)
        self.assertEqual(tx.state, "error")

    def test_risky_payment_stays_pending(self):
        self._disable_process_patcher()
        tx = self._create_transaction(flow="redirect")
        data = {**self.validated_data, "risk_level": "1", "risk_title": "Unsafe"}
        tx.with_context(payment_safe_write=True)._process(data)
        self.assertEqual(tx.state, "pending")

    def test_cancelled_payment_cancels_tx(self):
        self._disable_process_patcher()
        tx = self._create_transaction(flow="redirect")
        tx.with_context(payment_safe_write=True)._process(
            {"tran_id": tx.reference, "status": "CANCELLED"}
        )
        self.assertEqual(tx.state, "cancel")

    def test_signature_matches_sslcommerz_algorithm(self):
        import hashlib

        data = {"tran_id": "T1", "status": "FAILED", "verify_key": "status,tran_id"}
        passwd_md5 = hashlib.md5(b"qwerty").hexdigest()
        expected = hashlib.md5(
            f"status=FAILED&store_passwd={passwd_md5}&tran_id=T1".encode()
        ).hexdigest()
        self.assertEqual(self.sslcommerz._sslcommerz_calculate_signature(data), expected)
