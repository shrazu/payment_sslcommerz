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
DEFAULT_PAYMENT_METHOD_CODES = {"card", "mobile", "bank"}

# Mapping of Odoo payment method codes to SSLCommerz `multi_card_name` gateway groups. It restricts
# the gateways shown on the SSLCommerz checkout page to the method the customer picked in Odoo.
PAYMENT_METHODS_MAPPING = {
    "card": "visacard,mastercard,amexcard,othercard",
    "visa": "visacard",
    "mastercard": "mastercard",
    "amex": "amexcard",
    "mobile": "mobilebank",
    "bank": "internetbank",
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
