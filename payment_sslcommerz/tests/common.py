from odoo.addons.payment.tests.common import PaymentCommon


class SSLCommerzCommon(PaymentCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.sslcommerz = cls._prepare_provider(
            "sslcommerz",
            update_values={
                "sslcommerz_store_id": "testbox",
                "sslcommerz_store_passwd": "qwerty",
            },
        )
        cls.provider = cls.sslcommerz

        # Data posted by SSLCommerz on the success URL / IPN.
        cls.posted_data = {
            "tran_id": cls.reference,
            "val_id": "2512021234567abcdef",
            "status": "VALID",
            "amount": "1111.11",
            "currency": "EUR",
        }
        # Data returned by the validation API.
        cls.validated_data = {
            "status": "VALID",
            "tran_id": cls.reference,
            "val_id": "2512021234567abcdef",
            "bank_tran_id": "251202123456789",
            "amount": "150000.00",
            "currency": "BDT",
            "currency_type": "EUR",
            "currency_amount": "1111.11",
            "card_type": "BKASH-BKash",
            "card_brand": "MOBILEBANKING",
            "risk_level": "0",
        }
