"""Mock Sales System.

Stores orders in memory and simulates a payment provider. Payments follow
simple, predictable rules so every outcome can be tested:

* mpesa         - needs a Kenyan phone number (2547XXXXXXXX or 07XXXXXXXX);
                  the test number 254700000000 is always declined.
* credit_card   - needs a card token starting with "tok_";
                  the token "tok_decline" is always declined.
* cash_on_delivery - always accepted; the order stays PENDING_PAYMENT
                  until the delivery is completed.
"""
import re
import uuid
from datetime import datetime, timezone

PAYMENT_METHODS = ("mpesa", "credit_card", "cash_on_delivery")
DECLINED_MPESA_NUMBER = "254700000000"
DECLINED_CARD_TOKEN = "tok_decline"

sales_db = {}


class PaymentError(Exception):
    """Raised when the simulated payment provider declines a payment."""


def reset():
    sales_db.clear()


def _now():
    return datetime.now(timezone.utc).isoformat()


def process_payment(method, details, amount, currency):
    """Simulate a payment and return a payment record, or raise PaymentError."""
    details = details or {}
    if method == "mpesa":
        phone = re.sub(r"\D", "", str(details.get("phone_number", "")))
        if phone.startswith("0") and len(phone) == 10:
            phone = "254" + phone[1:]
        if not re.fullmatch(r"254[17]\d{8}", phone):
            raise PaymentError("A valid M-Pesa phone number is required (e.g. 254712345678).")
        if phone == DECLINED_MPESA_NUMBER:
            raise PaymentError("M-Pesa payment was declined by the customer or provider.")
        reference = "MPESA-" + uuid.uuid4().hex[:10].upper()
        status = "PAID"
    elif method == "credit_card":
        token = str(details.get("card_token", ""))
        if not token.startswith("tok_"):
            raise PaymentError("A card token starting with 'tok_' is required.")
        if token == DECLINED_CARD_TOKEN:
            raise PaymentError("Card payment was declined by the issuing bank.")
        reference = "CARD-" + uuid.uuid4().hex[:10].upper()
        status = "PAID"
    elif method == "cash_on_delivery":
        reference = None
        status = "PENDING_PAYMENT"
    else:
        raise PaymentError(f"Unsupported payment method '{method}'.")

    return {
        "method": method,
        "status": status,
        "amount": amount,
        "currency": currency,
        "reference": reference,
        "processed_at": _now(),
    }


def create_order(customer_id, book, quantity, payment):
    """Store a new order and return it."""
    order_id = str(uuid.uuid4())
    order = {
        "order_id": order_id,
        "customer_id": customer_id,
        "isbn": book["isbn"],
        "title": book["title"],
        "quantity": quantity,
        "unit_price": book["price"],
        "total_amount": round(book["price"] * quantity, 2),
        "currency": book["currency"],
        "status": "CONFIRMED" if payment["status"] == "PAID" else "AWAITING_PAYMENT",
        "payment": payment,
        "created_at": _now(),
    }
    sales_db[order_id] = order
    return order


def get_order(order_id):
    return sales_db.get(order_id)


def update_order_status(order_id, status):
    order = sales_db.get(order_id)
    if order:
        order["status"] = status
    return order
