{
    "name": "Payment Provider: SSLCommerz",
    "version": "20.0.1.3.0",
    "category": "Accounting/Payment Providers",
    "sequence": 350,
    "summary": "Bangladeshi payment gateway: bKash, Nagad, Rocket, cards and internet banking.",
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
    "author": "Shamim",
    "license": "LGPL-3",
    "installable": True,
}
