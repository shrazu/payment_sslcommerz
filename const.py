# SSLCommerz API (v4) endpoints.
API_URLS = {
    "test": "https://sandbox.sslcommerz.com",
    "live": "https://securepay.sslcommerz.com",
}
SESSION_ENDPOINT = "/gwprocess/v4/api.php"
VALIDATION_ENDPOINT = "/validator/api/validationserverAPI.php"
# Refund initiation and refund status queries share this endpoint.
REFUND_ENDPOINT = "/validator/api/merchantTransIDvalidationAPI.php"

# Currencies accepted by SSLCommerz (non-BDT amounts are converted to BDT by the gateway).
SUPPORTED_CURRENCIES = ("BDT", "USD", "EUR", "GBP", "AUD", "CAD", "SGD", "INR", "MYR")

# SSLCommerz limits the amount of a single transaction (in BDT).
MIN_AMOUNT_BDT = 10.0

# The codes of the default primary payment methods to activate.
DEFAULT_PAYMENT_METHOD_CODES = {"bkash", "nagad", "rocket", "card", "mobile", "bank"}

# Mapping of Odoo payment method codes to SSLCommerz gateways (`gw` of the session's `desc`).
# These methods send the customer straight to the gateway's own page; the other methods open the
# SSLCommerz checkout page, where the customer picks the gateway.
DIRECT_GATEWAYS = {
    "bkash": "bkash",
    "nagad": "nagad",
    "rocket": "dbblmobilebanking",
}

# Mapping of the `card_type` prefixes SSLCommerz reports to the Odoo payment method codes.
CARD_TYPE_PREFIXES = {
    "BKASH": "bkash",
    "NAGAD": "nagad",
    "DBBLMOBILEB": "rocket",
    "ROCKET": "rocket",
}

# Mapping of transaction states to SSLCommerz statuses.
PAYMENT_STATUS_MAPPING = {
    "done": ("VALID", "VALIDATED"),
    "pending": ("PENDING", "PROCESSING", "UNATTEMPTED"),
    "cancel": ("CANCELLED", "EXPIRED"),
    "error": ("FAILED", "INVALID_TRANSACTION"),
}

# SSLCommerz `risk_level` value flagging a payment for manual review.
HIGH_RISK_LEVEL = "1"

# SSLCommerz `refund_trans_id` is limited to 30 characters.
REFUND_TRANS_ID_MAX_LENGTH = 30

# Mapping of refund transaction states to SSLCommerz refund statuses (initiation and query).
REFUND_STATUS_MAPPING = {
    "pending": ("success", "processing"),
    "done": ("refunded",),
    "cancel": ("cancelled",),
    "error": ("failed",),
}
