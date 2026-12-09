# Bookstore Management System API

A RESTful API, built with Python and Flask, that integrates three bookstore subsystems through one interface:

| Subsystem | Mock service | What it does |
| --- | --- | --- |
| Inventory System | `services/inventory.py` | Book details and stock levels, loaded from `data/books.json` |
| Sales System | `services/sales.py` | Orders and simulated payments (M-Pesa, card, cash on delivery) |
| Delivery System | `services/delivery.py` | Delivery records with a forward-only status flow |

Each mock service keeps its own in-memory store. Only the API in `main.py` talks to all three, which is the integration point.

All data is exchanged as JSON, and every endpoint except the health check needs an API key.

## Endpoints

| Method | Endpoint | Subsystem | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | - | Check the API is running (no key needed) |
| GET | `/api/v1/books` | Inventory | List books; filter with `author`, `genre`, `in_stock=true` |
| GET | `/api/v1/books/{isbn}` | Inventory | Retrieve one book's details and stock |
| POST | `/api/v1/orders` | Sales (+ Inventory) | Place an order: check stock, reserve it, process payment |
| GET | `/api/v1/orders/{order_id}` | Sales (+ Delivery) | Retrieve an order with its delivery |
| PUT | `/api/v1/deliveries/{order_id}` | Delivery (+ Sales) | Create or update the delivery for an order |
| GET | `/api/v1/deliveries/{order_id}` | Delivery | Retrieve a delivery |
| GET | `/docs` | - | Interactive Swagger UI |

Full request and response formats are in [`openapi.yaml`](openapi.yaml) (OpenAPI 3.0.3).

## Authentication

Send the key in either header:

```http
X-API-Key: bookstore-secret-token-2026
Authorization: Bearer bookstore-secret-token-2026
```

The key is read from the `BOOKSTORE_API_KEY` environment variable; the value above is the development default. A missing or wrong key returns `401`.

## How an order flows through the subsystems

1. The API checks the book in the **Inventory System** (`404` if unknown).
2. It reserves the stock (`409` if there are not enough copies). Reserving first stops two customers buying the same last copy.
3. The **Sales System** processes the payment. If the payment is declined, the reserved stock is released and the API returns `402`.
4. The order is stored and returned with `201` and a `Location` header.
5. `PUT /api/v1/deliveries/{order_id}` creates the delivery in the **Delivery System**. Status changes (`DISPATCHED`, `DELIVERED`, ...) are copied back to the order, and a cash-on-delivery order is marked paid when it is delivered.

### Simulated payments

| `payment_method` | `payment_details` | Always declined (for testing) |
| --- | --- | --- |
| `mpesa` | `{"phone_number": "254712345678"}` | `254700000000` |
| `credit_card` | `{"card_token": "tok_visa"}` | `tok_decline` |
| `cash_on_delivery` | none | - |

## Usage examples (cURL)

```bash
KEY=bookstore-secret-token-2026

# Retrieve book details
curl -H "X-API-Key: $KEY" http://127.0.0.1:5000/api/v1/books/978-0132350884

# List books in stock by an author
curl -H "X-API-Key: $KEY" "http://127.0.0.1:5000/api/v1/books?author=achebe&in_stock=true"

# Place an order and pay with M-Pesa
curl -X POST http://127.0.0.1:5000/api/v1/orders \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"customer_id":"cust-001","isbn":"978-0132350884","quantity":2,
       "payment_method":"mpesa","payment_details":{"phone_number":"254712345678"}}'

# Create the delivery (use the order_id from the previous response)
curl -X PUT http://127.0.0.1:5000/api/v1/deliveries/<order_id> \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier",
       "estimated_delivery_date":"2026-12-15"}'

# Mark it dispatched
curl -X PUT http://127.0.0.1:5000/api/v1/deliveries/<order_id> \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier",
       "estimated_delivery_date":"2026-12-15","status":"DISPATCHED"}'

# Check the order and its delivery
curl -H "X-API-Key: $KEY" http://127.0.0.1:5000/api/v1/orders/<order_id>
```

Errors always have the same shape:

```json
{ "error": { "code": "INSUFFICIENT_STOCK", "message": "Not enough copies in stock.", "requested": 1, "available": 0 } }
```

## Setup

```bash
git clone https://github.com/anyangobrilla-bit/Bookstore_API.git
cd Bookstore_API
python -m venv venv
venv\Scripts\Activate.ps1          # Windows PowerShell  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python main.py                     # http://127.0.0.1:5000  -  docs at http://127.0.0.1:5000/docs
```

## Testing

| Method | How to run | Result |
| --- | --- | --- |
| Unit and endpoint tests (pytest) | `python -m pytest` | 34 passed ([docs/pytest_results.txt](docs/pytest_results.txt)) |
| cURL tests against the running server | `bash scripts/curl_tests.sh` | 14 of 14 passed ([docs/curl_results.md](docs/curl_results.md)) |
| Postman | Import `docs/Bookstore_API.postman_collection.json`, start the API, run the collection | 11 requests with built-in checks |
| Swagger UI | Open `http://127.0.0.1:5000/docs`, click **Authorize**, enter the key, use **Try it out** | - |

The pytest suite has 12 unit tests for the mock services (stock reservation, payment rules, delivery status flow) and 22 endpoint tests (authentication, validation, out-of-stock, declined payments releasing stock, delivery updates and order status).

## Project structure

```
main.py                  Flask app: routes, authentication, error handling
services/
  inventory.py           Mock Inventory System
  sales.py               Mock Sales System and payment simulation
  delivery.py            Mock Delivery System
data/books.json          Seed data for the Inventory System
openapi.yaml             OpenAPI 3.0.3 specification (served at /docs)
tests/                   pytest unit and endpoint tests
scripts/curl_tests.sh    cURL test script
docs/                    Test results and Postman collection
```

## Limitations

Data is held in memory and resets when the server restarts, payments are simulated, and there is a single shared API key. A production version would use a database per subsystem, a real payment provider such as M-Pesa Daraja, per-client keys or OAuth 2.0, and HTTPS.
