{
    "name": "Payment Provider: SSLCommerz",
    "version": "20.0.1.4.1",
    "category": "Accounting/Payment Providers",
    "sequence": 350,
    "summary": "Accept bKash, Nagad, Rocket, cards and internet banking with SSLCommerz, with refunds from Odoo.",
    "description": " ",  # Non-empty string to avoid loading the README file.
    "depends": ["payment"],
    "data": [
        "views/payment_provider_views.xml",
        "views/payment_transaction_views.xml",
        "data/payment_provider_data.xml",
        "data/payment_method_data.xml",
        "data/ir_cron_data.xml",
    ],
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "author": "Shamim Hossen",
    "website": "https://github.com/shrazu/payment_sslcommerz",
    "support": "hsrazu001@gmail.com",
    "images": ["static/description/banner.png"],
    "license": "LGPL-3",
    "installable": True,
}
