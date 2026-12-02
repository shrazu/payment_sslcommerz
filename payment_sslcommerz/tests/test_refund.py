from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.payment_sslcommerz.tests.common import SSLCommerzCommon

PROVIDER_PATH = "odoo.addons.payment.models.payment_provider.PaymentProvider"
TX_PATH = "odoo.addons.payment.models.payment_transaction.PaymentTransaction"


@tagged("post_install", "-at_install")
class TestRefund(SSLCommerzCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.currency = cls._enable_currency("BDT")
        cls.amount = 1000.0

    def _create_done_tx(self, **values):
        tx = self._create_transaction(
            flow="redirect", state="done", provider_reference="BANKTRAN123", **values
        )
        return tx

    def test_refund_sends_request_and_records_response(self):
        tx = self._create_done_tx()
        response = {
            "APIConnect": "DONE",
            "bank_tran_id": "BANKTRAN123",
            "trans_id": tx.reference,
            "refund_ref_id": "59bd63fea5455",
            "status": "success",
            "errorReason": "",
        }
        with (
            patch(f"{PROVIDER_PATH}._send_api_request", return_value=response) as send_mock,
            patch(f"{TX_PATH}._record") as record_mock,
        ):
            refund_tx = tx._refund(amount_to_refund=250.0)

        params = send_mock.call_args.kwargs["params"]
        self.assertEqual(params["bank_tran_id"], "BANKTRAN123")
        self.assertEqual(params["refund_amount"], "250.00")
        self.assertEqual(params["refe_id"], refund_tx.reference)
        self.assertLessEqual(len(params["refund_trans_id"]), 30)
        record_mock.assert_called_once_with(response)

    def test_refund_rejected_sets_error(self):
        tx = self._create_done_tx()
        response = {"APIConnect": "DONE", "status": "failed", "errorReason": "Amount too high"}
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value=response):
            refund_tx = tx._refund()
        self.assertEqual(refund_tx.state, "error")
        self.assertIn("Amount too high", refund_tx.state_message)

    def test_refund_bad_credentials_sets_error(self):
        tx = self._create_done_tx()
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value={"APIConnect": "FAILED"}):
            refund_tx = tx._refund()
        self.assertEqual(refund_tx.state, "error")

    def _refund_and_get_bdt_amount(self, tx, amount):
        response = {"APIConnect": "DONE", "status": "success", "refund_ref_id": "REF"}
        with (
            patch(f"{PROVIDER_PATH}._send_api_request", return_value=response) as send_mock,
            patch(f"{TX_PATH}._record"),
        ):
            refund_tx = tx._refund(amount_to_refund=amount)
        self.assertNotEqual(refund_tx.state, "error", refund_tx.state_message)
        return send_mock.call_args.kwargs["params"]["refund_amount"], refund_tx

    def test_foreign_currency_refund_is_converted_to_bdt(self):
        # 100 EUR settled as 13,000.00 BDT by SSLCommerz.
        tx = self._create_done_tx(
            currency_id=self.currency_euro.id, amount=100.0, sslcommerz_bdt_amount=13000.0
        )
        refund_amount, refund_tx = self._refund_and_get_bdt_amount(tx, 25.0)
        self.assertEqual(refund_amount, "3250.00")
        self.assertEqual(refund_tx.sslcommerz_bdt_amount, 3250.0)
        self.assertEqual(refund_tx.amount, -25.0)  # Still in the payment's currency.

    def test_last_partial_refund_refunds_remaining_bdt(self):
        # 3 x 33.33 + 0.01 EUR must refund exactly the 10,000.00 BDT settled, no rounding left.
        tx = self._create_done_tx(
            currency_id=self.currency_euro.id, amount=100.0, sslcommerz_bdt_amount=10000.0
        )
        refunded = [self._refund_and_get_bdt_amount(tx, 33.33)[0] for _i in range(3)]
        last, _refund_tx = self._refund_and_get_bdt_amount(tx, 0.01)
        self.assertEqual(refunded, ["3333.00", "3333.00", "3333.00"])
        self.assertEqual(last, "1.00")

    def test_failed_refunds_dont_count_as_refunded(self):
        tx = self._create_done_tx(
            currency_id=self.currency_euro.id, amount=100.0, sslcommerz_bdt_amount=13000.0
        )
        with patch(f"{PROVIDER_PATH}._send_api_request", return_value={"APIConnect": "FAILED"}):
            failed_refund = tx._refund()
        self.assertEqual(failed_refund.state, "error")
        refund_amount, _refund_tx = self._refund_and_get_bdt_amount(tx, 100.0)
        self.assertEqual(refund_amount, "13000.00")

    def test_missing_bdt_amount_is_fetched_from_sslcommerz(self):
        tx = self._create_done_tx(currency_id=self.currency_euro.id, amount=100.0)
        query_response = {
            "APIConnect": "DONE",
            "no_of_trans_found": 1,
            "element": [{
                "status": "VALID",
                "tran_id": tx.reference,
                "bank_tran_id": "BANKTRAN123",
                "amount": "12500.00",
                "currency_type": "EUR",
                "currency_amount": "100.00",
            }],
        }
        refund_response = {"APIConnect": "DONE", "status": "success", "refund_ref_id": "REF"}
        with (
            patch(
                f"{PROVIDER_PATH}._send_api_request",
                side_effect=[query_response, refund_response],
            ) as send_mock,
            patch(f"{TX_PATH}._record"),
        ):
            tx._refund(amount_to_refund=50.0)
        self.assertEqual(send_mock.call_args_list[0].kwargs["params"]["tran_id"], tx.reference)
        self.assertEqual(send_mock.call_args_list[1].kwargs["params"]["refund_amount"], "6250.00")
        self.assertEqual(tx.sslcommerz_bdt_amount, 12500.0)

    def test_unknown_bdt_amount_blocks_refund(self):
        tx = self._create_done_tx(currency_id=self.currency_euro.id, amount=100.0)
        with patch(
            f"{PROVIDER_PATH}._send_api_request",
            return_value={"APIConnect": "DONE", "no_of_trans_found": 0},
        ) as send_mock:
            refund_tx = tx._refund()
        self.assertEqual(refund_tx.state, "error")
        self.assertEqual(send_mock.call_count, 1)  # No refund request sent.

    def test_refund_lifecycle(self):
        self._disable_process_patcher()
        tx = self._create_done_tx()
        refund_tx = tx._create_child_transaction(tx.amount, is_refund=True)
        refund_tx = refund_tx.with_context(payment_safe_write=True)

        refund_tx._process({"refund_ref_id": "REF1", "status": "success"})
        self.assertEqual(refund_tx.state, "pending")
        self.assertEqual(refund_tx.provider_reference, "REF1")

        refund_tx._process({"refund_ref_id": "REF1", "status": "refunded"})
        self.assertEqual(refund_tx.state, "done")

    def test_cron_queries_pending_refunds(self):
        tx = self._create_done_tx()
        refund_tx = tx._create_child_transaction(tx.amount, is_refund=True)
        self._update_transaction(refund_tx, state="pending", provider_reference="REF1")
        response = {"APIConnect": "DONE", "refund_ref_id": "REF1", "status": "refunded"}
        with (
            patch(f"{PROVIDER_PATH}._send_api_request", return_value=response) as send_mock,
            patch(f"{TX_PATH}._record") as record_mock,
        ):
            self.env["payment.transaction"]._sslcommerz_cron_check_refunds()
        self.assertEqual(send_mock.call_args.kwargs["params"]["refund_ref_id"], "REF1")
        record_mock.assert_called_once_with(response)

    def test_primary_payment_methods_support_refunds(self):
        """Odoo only shows the Refund button when the payment method supports refunds too."""
        methods = self.sslcommerz.with_context(active_test=False).payment_method_ids.filtered(
            lambda pm: not pm.primary_payment_method_id
        )
        self.assertTrue(methods)
        self.assertEqual(set(methods.mapped("support_refund")), {"partial"})
