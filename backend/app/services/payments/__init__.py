"""Payment provider clients.

Each module exposes minimal HTTP-based helpers for the six gateways supported
by the legacy Laravel project (Stripe, PayPal, Razorpay, Paystack, YooMoney,
PhonePe). Methods return structured dicts with `configured`, `success`, and
`response` keys; callers use these to decide whether to proceed with the
business workflow.
"""
from app.services.payments.stripe import StripeClient, load_stripe_config  # noqa: F401
from app.services.payments.paypal import PaypalClient, load_paypal_config  # noqa: F401
from app.services.payments.razorpay import RazorpayClient, load_razorpay_config  # noqa: F401
from app.services.payments.paystack import PaystackClient, load_paystack_config  # noqa: F401
from app.services.payments.yoomoney import YoomoneyClient, load_yoomoney_config  # noqa: F401
from app.services.payments.phonepe import PhonePeClient, load_phonepe_config  # noqa: F401
