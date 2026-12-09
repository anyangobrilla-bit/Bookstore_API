"""Unit tests for the three mock subsystems, without going through HTTP."""
import pytest

from services import delivery, inventory, sales
from services.delivery import DeliveryError
from services.sales import PaymentError


# ---------------- Inventory System ---------------- #
def test_get_book_ignores_hyphens():
    assert inventory.get_book("9780132350884")["title"] == "Clean Code"


def test_get_book_returns_copy_not_live_record():
    book = inventory.get_book("978-0132350884")
    book["stock_level"] = 0
    assert inventory.get_book("978-0132350884")["stock_level"] == 42


def test_reserve_and_release_stock():
    assert inventory.reserve_stock("978-0143106692", 3) is True
    assert inventory.get_book("978-0143106692")["stock_level"] == 0
    assert inventory.reserve_stock("978-0143106692", 1) is False
    inventory.release_stock("978-0143106692", 3)
    assert inventory.get_book("978-0143106692")["stock_level"] == 3


def test_list_books_filters():
    assert len(inventory.list_books()) == 6
    assert len(inventory.list_books(genre="fiction")) == 2
    assert all(b["stock_level"] > 0 for b in inventory.list_books(in_stock=True))
    assert inventory.list_books(author="achebe")[0]["title"] == "Things Fall Apart"


# ---------------- Sales System ---------------- #
def test_mpesa_payment_accepts_local_number_format():
    p = sales.process_payment("mpesa", {"phone_number": "0712 345 678"}, 100.0, "KES")
    assert p["status"] == "PAID" and p["reference"].startswith("MPESA-")


def test_mpesa_test_number_is_declined():
    with pytest.raises(PaymentError):
        sales.process_payment("mpesa", {"phone_number": "254700000000"}, 100.0, "KES")


def test_card_payment_rules():
    assert sales.process_payment("credit_card", {"card_token": "tok_visa"}, 1, "KES")["status"] == "PAID"
    with pytest.raises(PaymentError):
        sales.process_payment("credit_card", {"card_token": "tok_decline"}, 1, "KES")
    with pytest.raises(PaymentError):
        sales.process_payment("credit_card", {"card_token": "4111111111111111"}, 1, "KES")


def test_cash_on_delivery_is_pending():
    assert sales.process_payment("cash_on_delivery", None, 1, "KES")["status"] == "PENDING_PAYMENT"


def test_create_order_calculates_total():
    book = inventory.get_book("978-0201633610")
    payment = sales.process_payment("credit_card", {"card_token": "tok_visa"}, 7600.0, "KES")
    order = sales.create_order("cust-9", book, 2, payment)
    assert order["total_amount"] == 7600.0
    assert sales.get_order(order["order_id"]) is order


# ---------------- Delivery System ---------------- #
def test_delivery_create_then_update():
    rec, created = delivery.upsert_delivery("o1", "Moi Ave, Nairobi", "G4S", "2026-12-15")
    assert created and rec["status"] == "SCHEDULED"
    rec, created = delivery.upsert_delivery("o1", "Moi Ave, Nairobi", "G4S", "2026-12-15", "DISPATCHED")
    assert not created and rec["status"] == "DISPATCHED" and len(rec["history"]) == 2


def test_delivery_cannot_move_backwards_or_change_after_delivered():
    delivery.upsert_delivery("o2", "A", "G4S", "2026-12-15", "IN_TRANSIT")
    with pytest.raises(DeliveryError):
        delivery.upsert_delivery("o2", "A", "G4S", "2026-12-15", "SCHEDULED")
    delivery.upsert_delivery("o2", "A", "G4S", "2026-12-15", "DELIVERED")
    with pytest.raises(DeliveryError):
        delivery.upsert_delivery("o2", "A", "G4S", "2026-12-15", "IN_TRANSIT")


def test_delivery_rejects_bad_date_and_status():
    with pytest.raises(DeliveryError):
        delivery.upsert_delivery("o3", "A", "G4S", "15/12/2026")
    with pytest.raises(DeliveryError):
        delivery.upsert_delivery("o3", "A", "G4S", "2026-12-15", "LOST")
