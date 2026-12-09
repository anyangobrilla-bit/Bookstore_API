"""Bookstore Management System API.

A Flask REST API that integrates three mock subsystems:
  Inventory -> book details and stock     (services/inventory.py)
  Sales     -> orders and payments        (services/sales.py)
  Delivery  -> delivery records           (services/delivery.py)

Run:   python main.py          (http://127.0.0.1:5000, docs at /docs)
"""
import hmac
import os

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from services import delivery, inventory, sales
from services.delivery import DeliveryError
from services.sales import PAYMENT_METHODS, PaymentError

try:  # optional: lets a browser-based client on another origin call the API
    from flask_cors import CORS
except ImportError:  # pragma: no cover
    CORS = None

API_KEY = os.environ.get("BOOKSTORE_API_KEY", "bookstore-secret-token-2026")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_PATHS = {"/api/v1/health", "/docs", "/openapi.yaml"}


def error(status, code, message, **extra):
    """Every error uses the same JSON shape."""
    body = {"error": {"code": code, "message": message}}
    body["error"].update(extra)
    return jsonify(body), status


def create_app():
    app = Flask(__name__)
    app.json.sort_keys = False
    if CORS:
        CORS(app)

    # ------------------------------------------------------------------ #
    # Authentication: every /api/v1 route except /health needs the key.
    # Accepted as "X-API-Key: <key>" or "Authorization: Bearer <key>".
    # ------------------------------------------------------------------ #
    @app.before_request
    def require_api_key():
        if request.path in PUBLIC_PATHS or not request.path.startswith("/api/"):
            return None
        supplied = request.headers.get("X-API-Key", "")
        auth = request.headers.get("Authorization", "")
        if not supplied and auth.lower().startswith("bearer "):
            supplied = auth[7:].strip()
        if not supplied or not hmac.compare_digest(supplied, API_KEY):
            return error(401, "UNAUTHORIZED", "Invalid or missing API key. Send it in the X-API-Key header.")
        return None

    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        return error(exc.code, exc.name.upper().replace(" ", "_"), exc.description)

    # ------------------------------------------------------------------ #
    # Health and documentation
    # ------------------------------------------------------------------ #
    @app.get("/api/v1/health")
    def health():
        return jsonify({"status": "ok", "services": ["inventory", "sales", "delivery"]})

    @app.get("/openapi.yaml")
    def openapi_spec():
        return send_from_directory(BASE_DIR, "openapi.yaml", mimetype="application/yaml")

    @app.get("/docs")
    def swagger_ui():
        return """<!DOCTYPE html>
<html><head><title>Bookstore API docs</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css"></head>
<body><div id="swagger-ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>SwaggerUIBundle({url: '/openapi.yaml', dom_id: '#swagger-ui'});</script>
</body></html>"""

    # ------------------------------------------------------------------ #
    # 1. Inventory System
    # ------------------------------------------------------------------ #
    @app.get("/api/v1/books")
    def list_books():
        in_stock = request.args.get("in_stock")
        books = inventory.list_books(
            author=request.args.get("author"),
            genre=request.args.get("genre"),
            in_stock=True if in_stock and in_stock.lower() == "true" else None,
        )
        return jsonify({"count": len(books), "books": books})

    @app.get("/api/v1/books/<isbn>")
    def get_book(isbn):
        book = inventory.get_book(isbn)
        if not book:
            return error(404, "BOOK_NOT_FOUND", f"No book with ISBN {isbn} in the Inventory System.")
        return jsonify(book)

    # ------------------------------------------------------------------ #
    # 2. Sales System: place an order and process payment
    # ------------------------------------------------------------------ #
    @app.post("/api/v1/orders")
    def place_order():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(400, "INVALID_JSON", "Request body must be a JSON object.")

        required = ["customer_id", "isbn", "quantity", "payment_method"]
        missing = [f for f in required if f not in data or data[f] in (None, "")]
        if missing:
            return error(400, "MISSING_FIELDS", "Missing required fields.", fields=missing)

        quantity = data["quantity"]
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return error(400, "INVALID_QUANTITY", "quantity must be a positive whole number.")

        method = str(data["payment_method"]).lower()
        if method not in PAYMENT_METHODS:
            return error(400, "INVALID_PAYMENT_METHOD",
                         f"payment_method must be one of: {', '.join(PAYMENT_METHODS)}.")

        book = inventory.get_book(data["isbn"])
        if not book:
            return error(404, "BOOK_NOT_FOUND", f"No book with ISBN {data['isbn']} in the Inventory System.")

        # Reserve stock first so two customers cannot buy the same last copy.
        if not inventory.reserve_stock(book["isbn"], quantity):
            return error(409, "INSUFFICIENT_STOCK", "Not enough copies in stock.",
                         requested=quantity, available=book["stock_level"])

        amount = round(book["price"] * quantity, 2)
        try:
            payment = sales.process_payment(method, data.get("payment_details"), amount, book["currency"])
        except PaymentError as exc:
            inventory.release_stock(book["isbn"], quantity)  # compensate: give the stock back
            return error(402, "PAYMENT_DECLINED", str(exc))

        order = sales.create_order(str(data["customer_id"]), book, quantity, payment)
        return jsonify(order), 201, {"Location": f"/api/v1/orders/{order['order_id']}"}

    @app.get("/api/v1/orders/<order_id>")
    def get_order(order_id):
        order = sales.get_order(order_id)
        if not order:
            return error(404, "ORDER_NOT_FOUND", "No such order in the Sales System.")
        result = dict(order)
        result["delivery"] = delivery.get_delivery(order_id)
        return jsonify(result)

    # ------------------------------------------------------------------ #
    # 3. Delivery System: create or update delivery details
    # ------------------------------------------------------------------ #
    @app.put("/api/v1/deliveries/<order_id>")
    def upsert_delivery(order_id):
        order = sales.get_order(order_id)
        if not order:
            return error(404, "ORDER_NOT_FOUND", "Associated order not found in the Sales System.")

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(400, "INVALID_JSON", "Request body must be a JSON object.")
        required = ["shipping_address", "courier_service", "estimated_delivery_date"]
        missing = [f for f in required if not data.get(f)]
        if missing:
            return error(400, "MISSING_FIELDS", "Missing delivery fields.", fields=missing)

        try:
            record, created = delivery.upsert_delivery(
                order_id,
                data["shipping_address"],
                data["courier_service"],
                data["estimated_delivery_date"],
                data.get("status"),
            )
        except DeliveryError as exc:
            return error(400, "INVALID_DELIVERY_UPDATE", str(exc))

        # Keep the Sales System in step with the Delivery System.
        if record["status"] == "DELIVERED":
            if order["payment"]["status"] == "PENDING_PAYMENT":
                order["payment"]["status"] = "PAID"  # cash collected on delivery
            sales.update_order_status(order_id, "DELIVERED")
        elif record["status"] in ("DISPATCHED", "IN_TRANSIT"):
            sales.update_order_status(order_id, "SHIPPED")
        elif record["status"] == "FAILED":
            sales.update_order_status(order_id, "DELIVERY_FAILED")

        return jsonify(record), 201 if created else 200

    @app.get("/api/v1/deliveries/<order_id>")
    def get_delivery(order_id):
        record = delivery.get_delivery(order_id)
        if not record:
            return error(404, "DELIVERY_NOT_FOUND", "No delivery recorded for this order.")
        return jsonify(record)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
