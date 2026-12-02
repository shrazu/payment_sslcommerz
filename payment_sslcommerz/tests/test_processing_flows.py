from unittest.mock import patch

from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.payment.tests.http_common import PaymentHttpCommon
from odoo.addons.payment_sslcommerz.controllers.main import SSLCommerzController
from odoo.addons.payment_sslcommerz.tests.common import SSLCommerzCommon

CONTROLLER_PATH = "odoo.addons.payment_sslcommerz.controllers.main.SSLCommerzController"
PROVIDER_PATH = "odoo.addons.payment_sslcommerz.models.payment_provider.PaymentProvider"
TX_PATH = "odoo.addons.payment.models.payment_transaction.PaymentTransaction"


@tagged("post_install", "-at_install")
class TestProcessingFlows(SSLCommerzCommon, PaymentHttpCommon):
    @mute_logger("odoo.addons.payment_sslcommerz.controllers.main")
    def test_return_triggers_processing(self):
        self._create_transaction("redirect")
        url = self._build_url(SSLCommerzController._return_url)
        with patch(f"{CONTROLLER_PATH}._verify_and_process") as verify_mock:
            self._make_http_post_request(url, data=self.posted_data)
        self.assertEqual(verify_mock.call_count, 1)

    @mute_logger("odoo.addons.payment_sslcommerz.controllers.main")
    def test_ipn_validates_then_records(self):
        self._create_transaction("redirect")
        url = self._build_url(SSLCommerzController._ipn_url)
        with (
            patch(
                f"{PROVIDER_PATH}._sslcommerz_validate_payment", return_value=self.validated_data
            ) as validate_mock,
            patch(f"{TX_PATH}._record") as record_mock,
        ):
            response = self._make_http_post_request(url, data=self.posted_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(validate_mock.call_count, 1)
        self.assertEqual(record_mock.call_count, 1)

    @mute_logger("odoo.addons.payment_sslcommerz.controllers.main")
    def test_ipn_ignores_validation_for_other_tx(self):
        self._create_transaction("redirect")
        url = self._build_url(SSLCommerzController._ipn_url)
        with (
            patch(
                f"{PROVIDER_PATH}._sslcommerz_validate_payment",
                return_value={**self.validated_data, "tran_id": "OTHER"},
            ),
            patch(f"{TX_PATH}._record") as record_mock,
        ):
            self._make_http_post_request(url, data=self.posted_data)
        self.assertEqual(record_mock.call_count, 0)

    @mute_logger("odoo.addons.payment_sslcommerz.controllers.main")
    def test_unsigned_failure_is_ignored(self):
        self._create_transaction("redirect")
        url = self._build_url(SSLCommerzController._ipn_url)
        with patch(f"{TX_PATH}._record") as record_mock:
            self._make_http_post_request(
                url, data={"tran_id": self.reference, "status": "CANCELLED"}
            )
        self.assertEqual(record_mock.call_count, 0)

    @mute_logger("odoo.addons.payment_sslcommerz.controllers.main")
    def test_signed_failure_is_recorded(self):
        self._create_transaction("redirect")
        url = self._build_url(SSLCommerzController._ipn_url)
        data = {"tran_id": self.reference, "status": "FAILED", "verify_key": "status,tran_id"}
        data["verify_sign"] = self.sslcommerz._sslcommerz_calculate_signature(data)
        with patch(f"{TX_PATH}._record") as record_mock:
            self._make_http_post_request(url, data=data)
        self.assertEqual(record_mock.call_count, 1)
