"""Endpoint tests: each one sends a real HTTP request to the Flask app."""


# ---------------- Authentication ---------------- #
def test_missing_api_key_is_rejected(client):
    r = client.get("/api/v1/books/978-0132350884")
    assert r.status_code == 401
    assert r.get_json()["error"]["code"] == "UNAUTHORIZED"


def test_wrong_api_key_is_rejected(client):
    r = client.get("/api/v1/books", headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_bearer_token_is_accepted(client, auth):
    r = client.get("/api/v1/books", headers={"Authorization": f"Bearer {auth['X-API-Key']}"})
    assert r.status_code == 200


def test_health_needs_no_key(client):
    assert client.get("/api/v1/health").get_json()["status"] == "ok"


# ---------------- Inventory endpoints ---------------- #
def test_get_book_success(client, auth):
    r = client.get("/api/v1/books/978-0132350884", headers=auth)
    assert r.status_code == 200
    body = r.get_json()
    assert body["title"] == "Clean Code" and body["stock_level"] == 42


def test_get_unknown_book_returns_404(client, auth):
    r = client.get("/api/v1/books/000-0000000000", headers=auth)
    assert r.status_code == 404
    assert r.get_json()["error"]["code"] == "BOOK_NOT_FOUND"


def test_list_books_with_filter(client, auth):
    r = client.get("/api/v1/books?genre=Fiction", headers=auth)
    assert r.status_code == 200 and r.get_json()["count"] == 2


# ---------------- Sales endpoints ---------------- #
def test_place_order_success_reduces_stock(client, auth, place_order):
    r = place_order(quantity=2)
    assert r.status_code == 201
    order = r.get_json()
    assert order["total_amount"] == 5000.0
    assert order["status"] == "CONFIRMED" and order["payment"]["status"] == "PAID"
    assert r.headers["Location"] == f"/api/v1/orders/{order['order_id']}"
    stock = client.get("/api/v1/books/978-0132350884", headers=auth).get_json()["stock_level"]
    assert stock == 40


def test_order_missing_fields(place_order, client, auth):
    r = client.post("/api/v1/orders", json={"isbn": "978-0132350884"}, headers=auth)
    assert r.status_code == 400
    assert set(r.get_json()["error"]["fields"]) == {"customer_id", "quantity", "payment_method"}


def test_order_invalid_quantity(place_order):
    for bad in (0, -1, 1.5, "2", True):
        assert place_order(quantity=bad).status_code == 400


def test_order_invalid_payment_method(place_order):
    r = place_order(payment_method="bitcoin")
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "INVALID_PAYMENT_METHOD"


def test_order_unknown_book(place_order):
    assert place_order(isbn="111-1111111111").status_code == 404


def test_order_out_of_stock(place_order):
    r = place_order(isbn="978-1449373320", quantity=1)  # stock is 0
    assert r.status_code == 409
    assert r.get_json()["error"]["available"] == 0


def test_declined_payment_restores_stock(client, auth, place_order):
    r = place_order(payment_method="credit_card", payment_details={"card_token": "tok_decline"}, quantity=5)
    assert r.status_code == 402 and r.get_json()["error"]["code"] == "PAYMENT_DECLINED"
    stock = client.get("/api/v1/books/978-0132350884", headers=auth).get_json()["stock_level"]
    assert stock == 42  # the 5 reserved copies were given back


def test_last_copies_cannot_be_sold_twice(place_order):
    assert place_order(isbn="978-0143106692", quantity=3).status_code == 201
    assert place_order(isbn="978-0143106692", quantity=1).status_code == 409


def test_get_order(client, auth, place_order):
    order_id = place_order().get_json()["order_id"]
    r = client.get(f"/api/v1/orders/{order_id}", headers=auth)
    assert r.status_code == 200 and r.get_json()["delivery"] is None
    assert client.get("/api/v1/orders/nope", headers=auth).status_code == 404


# ---------------- Delivery endpoints ---------------- #
DELIVERY = {
    "shipping_address": "Kimathi Street, Nairobi",
    "courier_service": "G4S Courier",
    "estimated_delivery_date": "2026-12-15",
}


def test_create_then_update_delivery(client, auth, place_order):
    order_id = place_order().get_json()["order_id"]
    r = client.put(f"/api/v1/deliveries/{order_id}", json=DELIVERY, headers=auth)
    assert r.status_code == 201 and r.get_json()["status"] == "SCHEDULED"

    r = client.put(f"/api/v1/deliveries/{order_id}", json={**DELIVERY, "status": "DISPATCHED"}, headers=auth)
    assert r.status_code == 200 and r.get_json()["status"] == "DISPATCHED"
    order = client.get(f"/api/v1/orders/{order_id}", headers=auth).get_json()
    assert order["status"] == "SHIPPED" and order["delivery"]["status"] == "DISPATCHED"


def test_cash_on_delivery_paid_when_delivered(client, auth, place_order):
    r = place_order(payment_method="cash_on_delivery", payment_details=None)
    order = r.get_json()
    assert order["status"] == "AWAITING_PAYMENT"
    client.put(f"/api/v1/deliveries/{order['order_id']}", json={**DELIVERY, "status": "DELIVERED"}, headers=auth)
    order = client.get(f"/api/v1/orders/{order['order_id']}", headers=auth).get_json()
    assert order["status"] == "DELIVERED" and order["payment"]["status"] == "PAID"


def test_delivery_for_unknown_order(client, auth):
    assert client.put("/api/v1/deliveries/missing", json=DELIVERY, headers=auth).status_code == 404


def test_delivery_missing_fields_and_bad_date(client, auth, place_order):
    order_id = place_order().get_json()["order_id"]
    r = client.put(f"/api/v1/deliveries/{order_id}", json={"courier_service": "G4S"}, headers=auth)
    assert r.status_code == 400 and "shipping_address" in r.get_json()["error"]["fields"]
    r = client.put(f"/api/v1/deliveries/{order_id}", json={**DELIVERY, "estimated_delivery_date": "next week"}, headers=auth)
    assert r.status_code == 400


def test_get_delivery(client, auth, place_order):
    order_id = place_order().get_json()["order_id"]
    assert client.get(f"/api/v1/deliveries/{order_id}", headers=auth).status_code == 404
    client.put(f"/api/v1/deliveries/{order_id}", json=DELIVERY, headers=auth)
    assert client.get(f"/api/v1/deliveries/{order_id}", headers=auth).get_json()["courier_service"] == "G4S Courier"


# ---------------- Documentation ---------------- #
def test_swagger_docs_served(client):
    assert client.get("/docs").status_code == 200
    assert b"openapi: 3.0.3" in client.get("/openapi.yaml").data
