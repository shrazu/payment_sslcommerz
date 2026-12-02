# Payment Provider: SSLCommerz (Odoo 20)

Odoo 20 payment provider for [SSLCommerz](https://www.sslcommerz.com/), the Bangladeshi payment
gateway: bKash, Nagad, Rocket and other mobile banking, Visa / MasterCard / Amex cards and internet
banking.

## Features

- Redirect checkout to the SSLCommerz hosted payment page (sandbox and live).
- Payment methods in Odoo: *bKash*, *Nagad* and *Rocket* send the customer straight to the
  gateway's own page; *Card*, *Other Mobile Banking* and *Internet Banking* open the SSLCommerz
  checkout page. All methods accept foreign currencies, which SSLCommerz converts to BDT.
- Successful payments are confirmed with the SSLCommerz validation API (amount and currency
  checked); failed and canceled payments are checked with their `verify_sign` signature.
- IPN (server-to-server notification) support.
- Payments flagged as risky by SSLCommerz (`risk_level=1`) stay pending for review.
- Full and partial refunds from Odoo, including payments in foreign currencies: the refund is
  converted to BDT at the rate SSLCommerz applied to the payment. An hourly cron polls the status
  of pending refunds, as SSLCommerz sends no refund notification.

## Setup

1. Add the folder containing this module to the Odoo `addons_path` and install
   *Payment Provider: SSLCommerz*.
2. Get sandbox credentials (free) at https://developer.sslcommerz.com/registration/.
3. In *Invoicing / Configuration / Payment Providers / SSLCommerz*, enter the **Store ID** and
   **Store Password**; leave *Live* off for the sandbox.
4. SSLCommerz must reach Odoo for the IPN: when developing on localhost, expose Odoo with a tunnel
   (e.g. `ngrok http 8069`) and set `web.base.url` to the tunnel URL.
5. For live mode, register the public IP of the Odoo server with SSLCommerz: the refund API
   only accepts registered IPs.

## Routes

| Route | Purpose |
| --- | --- |
| `/payment/sslcommerz/return` | Success, fail and cancel URL of the customer redirection |
| `/payment/sslcommerz/ipn` | Instant Payment Notification |

## Tests

```sh
odoo-bin -d <db> -u payment_sslcommerz --test-tags /payment_sslcommerz --stop-after-init
```
