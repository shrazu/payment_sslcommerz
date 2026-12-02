# SSLCommerz Payment Provider for Odoo 20

![SSLCommerz for Odoo](payment_sslcommerz/static/description/banner.png)

Accept **bKash**, **Nagad**, **Rocket**, **Visa / MasterCard / Amex**, other mobile banking and
internet banking in Odoo through [SSLCommerz](https://www.sslcommerz.com/), and refund customers
from Odoo.

Free and open source (LGPL-3). Also on the [Odoo Apps Store](https://apps.odoo.com/apps/modules/20.0/payment_sslcommerz).

## Features

- **bKash, Nagad and Rocket** are payment methods of their own, with their logos, and send the
  customer straight to the wallet's page.
- **Card, Other Mobile Banking and Internet Banking** open the secure SSLCommerz checkout page.
- Successful payments are **confirmed with the SSLCommerz validation API** (amount and currency
  checked); failed and cancelled payments are checked with their signature; IPN supported.
- **Full and partial refunds** from Odoo; an hourly scheduled action follows each refund until
  SSLCommerz completes it.
- **Foreign currencies**: SSLCommerz converts to BDT, Odoo keeps the settled BDT amount and converts
  refunds at the same rate.
- Payments SSLCommerz flags as **risky** stay pending for review.

## Installation

Clone this repository and add its folder to the Odoo `addons_path` (the module is in the
`payment_sslcommerz` folder), then install **Payment Provider: SSLCommerz** from Apps.

## Configuration

1. Get free sandbox credentials at <https://developer.sslcommerz.com/registration/>. SSLCommerz
   emails a **Store ID** and a **Store Password (API/Secret Key)**.
2. In Odoo: *Invoicing / Accounting → Configuration → Payment Providers → SSLCommerz*, enter both in
   the *Configuration* tab. Leave **Live** unticked for sandbox credentials, tick it for live ones.
3. Make sure `web.base.url` is the public address of your Odoo (SSLCommerz redirects and notifies
   to it).
4. For live mode, register the public IP of your Odoo server with SSLCommerz (required by the
   refund API).

| Credentials | Payment methods |
| --- | --- |
| ![Credentials](payment_sslcommerz/static/description/images/setup_credentials.png) | ![Payment methods](payment_sslcommerz/static/description/images/setup_payment_methods.png) |

## Customer payment

| 1. Accept & Pay | 2. Choose a method |
| --- | --- |
| ![Quotation](payment_sslcommerz/static/description/images/customer_quotation.png) | ![Methods](payment_sslcommerz/static/description/images/customer_payment_methods.png) |
| **3a. bKash / Nagad / Rocket (sandbox page)** | **3b. Card (SSLCommerz checkout)** |
| ![Sandbox](payment_sslcommerz/static/description/images/customer_bkash_sandbox.png) | ![Checkout](payment_sslcommerz/static/description/images/customer_card_checkout.png) |
| **4. Paid** | **Backend transaction** |
| ![Paid](payment_sslcommerz/static/description/images/customer_order_paid.png) | ![Transaction](payment_sslcommerz/static/description/images/backend_transaction.png) |

Sandbox testing: on the sandbox page click **Success**, **Success with risk** or **Failed** (no OTP
needed). Test card: `4111 1111 1111 1111`, any future expiry, CVV `111`.

## Refunds

1. *Invoicing → Customers → Payments*, open the payment and click **Refund**.
2. Enter the full or a partial amount and confirm. The refund transaction becomes **Pending**.
3. Odoo checks the refund status every hour. To check now: developer mode → *Settings → Technical →
   Scheduled Actions → SSLCommerz: Check Refund Status → Run Manually*.
4. When SSLCommerz completes it, the refund is confirmed and Odoo posts the refund payment.

| Refund | Pending | History |
| --- | --- | --- |
| ![Wizard](payment_sslcommerz/static/description/images/refund_wizard.png) | ![Pending](payment_sslcommerz/static/description/images/refund_pending.png) | ![History](payment_sslcommerz/static/description/images/refund_history.png) |

## Troubleshooting

- **"Store Credential Error Or Store is De-active"**: the *Live* box doesn't match the credentials,
  or the Store Password is wrong (use the API/Secret Key).
- **Status page stuck on "Please wait"**: scheduled actions must run on the server.
- **Refund stays Pending**: SSLCommerz is still processing it; in live mode check the IP
  registration.

## Tests

```sh
odoo-bin -d <db> -u payment_sslcommerz --test-tags /payment_sslcommerz --stop-after-init
```

## Support

[hsrazu001@gmail.com](mailto:hsrazu001@gmail.com) or a GitHub issue.

SSLCommerz, bKash, Nagad, Rocket, Visa, MasterCard and American Express are trademarks of their
respective owners. This module is an independent integration, not affiliated with or endorsed by
them.
