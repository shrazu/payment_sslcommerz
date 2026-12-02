"""Update the payment methods of databases installed before 20.0.1.3.0.

The payment method data are `noupdate`: the records created at install keep their old values, and
the new bKash, Nagad and Rocket methods are created inactive.
"""

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    PaymentMethod = env["payment.method"].with_context(active_test=False)

    # SSLCommerz converts foreign currencies to BDT, and wallet users may live abroad: drop the
    # BDT-only and Bangladesh-only restrictions of the checkout page methods.
    for xmlid in ("payment_method_mobile", "payment_method_bank"):
        method = env.ref(f"payment_sslcommerz.{xmlid}", raise_if_not_found=False)
        if method:
            method.write({"supported_currency_ids": [(5, 0, 0)], "supported_country_ids": [(5, 0, 0)]})
    mobile = env.ref("payment_sslcommerz.payment_method_mobile", raise_if_not_found=False)
    if mobile:
        mobile.write({"name": "Other Mobile Banking", "sequence": 15})

    # Activate the new direct gateway methods on the providers that are set up.
    new_methods = PaymentMethod.search([
        ("provider_id.code", "=", "sslcommerz"),
        ("code", "in", ("bkash", "nagad", "rocket")),
    ])
    new_methods.active = True
