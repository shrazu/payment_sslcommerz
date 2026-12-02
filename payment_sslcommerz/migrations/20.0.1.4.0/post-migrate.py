"""Enable refunds on the payment methods of databases installed before 20.0.1.4.0.

Odoo only offers to refund a payment when both its provider and its payment method support
refunds; the method data are `noupdate`, so the installed methods keep `support_refund = none`.
"""

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["payment.method"].with_context(active_test=False).search([
        ("provider_id.code", "=", "sslcommerz"),
        ("primary_payment_method_id", "=", False),
    ]).support_refund = "partial"
