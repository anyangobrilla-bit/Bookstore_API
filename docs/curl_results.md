# cURL test results

Server: http://127.0.0.1:5000

### TC01. Health check (no key needed)

```bash
curl http://127.0.0.1:5000/api/v1/health
```

Expected **200**, got **200**: **PASS**

```json
{
    "status": "ok",
    "services": [
        "inventory",
        "sales",
        "delivery"
    ]
}
```

### TC02. Request without an API key is rejected

```bash
curl http://127.0.0.1:5000/api/v1/books/978-0132350884
```

Expected **401**, got **401**: **PASS**

```json
{
    "error": {
        "code": "UNAUTHORIZED",
        "message": "Invalid or missing API key. Send it in the X-API-Key header."
    }
}
```

### TC03. List fiction books

```bash
curl -H 'X-API-Key: <API_KEY>' 'http://127.0.0.1:5000/api/v1/books?genre=Fiction'
```

Expected **200**, got **200**: **PASS**

```json
{
    "count": 2,
    "books": [
        {
            "isbn": "978-0435905255",
            "title": "Things Fall Apart",
            "author": "Chinua Achebe",
            "genre": "Fiction",
            "price": 1200.0,
            "currency": "KES",
            "stock_level": 60
        },
        {
            "isbn": "978-0143106692",
            "title": "Weep Not, Child",
            "author": "Ngugi wa Thiong'o",
            "genre": "Fiction",
            "price": 1100.0,
            "currency": "KES",
            "stock_level": 3
        }
    ]
}
```

### TC04. Retrieve book details from the Inventory System

```bash
curl -H 'X-API-Key: <API_KEY>' http://127.0.0.1:5000/api/v1/books/978-0132350884
```

Expected **200**, got **200**: **PASS**

```json
{
    "isbn": "978-0132350884",
    "title": "Clean Code",
    "author": "Robert C. Martin",
    "genre": "Software Engineering",
    "price": 2500.0,
    "currency": "KES",
    "stock_level": 42
}
```

### TC05. Unknown ISBN returns 404

```bash
curl -H 'X-API-Key: <API_KEY>' http://127.0.0.1:5000/api/v1/books/000-0000000000
```

Expected **404**, got **404**: **PASS**

```json
{
    "error": {
        "code": "BOOK_NOT_FOUND",
        "message": "No book with ISBN 000-0000000000 in the Inventory System."
    }
}
```

### TC06. Place an order paid by M-Pesa

```bash
curl -X POST -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"customer_id":"cust-001","isbn":"978-0132350884","quantity":2,"payment_method":"mpesa","payment_details":{"phone_number":"254712345678"}}' http://127.0.0.1:5000/api/v1/orders
```

Expected **201**, got **201**: **PASS**

```json
{
    "order_id": "7261a41c-f508-4c93-a9f7-11415e982099",
    "customer_id": "cust-001",
    "isbn": "978-0132350884",
    "title": "Clean Code",
    "quantity": 2,
    "unit_price": 2500.0,
    "total_amount": 5000.0,
    "currency": "KES",
    "status": "CONFIRMED",
    "payment": {
        "method": "mpesa",
        "status": "PAID",
        "amount": 5000.0,
        "currency": "KES",
        "reference": "MPESA-2C2AC6FF72",
        "processed_at": "2026-12-09T15:18:05.101035+00:00"
    },
    "created_at": "2026-12-09T15:18:05.101066+00:00"
}
```

### TC07. Declined card payment returns 402 and releases stock

```bash
curl -X POST -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"customer_id":"cust-002","isbn":"978-0132350884","quantity":1,"payment_method":"credit_card","payment_details":{"card_token":"tok_decline"}}' http://127.0.0.1:5000/api/v1/orders
```

Expected **402**, got **402**: **PASS**

```json
{
    "error": {
        "code": "PAYMENT_DECLINED",
        "message": "Card payment was declined by the issuing bank."
    }
}
```

### TC08. Out-of-stock book returns 409

```bash
curl -X POST -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"customer_id":"cust-003","isbn":"978-1449373320","quantity":1,"payment_method":"cash_on_delivery"}' http://127.0.0.1:5000/api/v1/orders
```

Expected **409**, got **409**: **PASS**

```json
{
    "error": {
        "code": "INSUFFICIENT_STOCK",
        "message": "Not enough copies in stock.",
        "requested": 1,
        "available": 0
    }
}
```

### TC09. Invalid quantity returns 400

```bash
curl -X POST -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"customer_id":"cust-004","isbn":"978-0132350884","quantity":0,"payment_method":"mpesa"}' http://127.0.0.1:5000/api/v1/orders
```

Expected **400**, got **400**: **PASS**

```json
{
    "error": {
        "code": "INVALID_QUANTITY",
        "message": "quantity must be a positive whole number."
    }
}
```

### TC10. Create the delivery for the order

```bash
curl -X PUT -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier","estimated_delivery_date":"2026-12-15"}' http://127.0.0.1:5000/api/v1/deliveries/7261a41c-f508-4c93-a9f7-11415e982099
```

Expected **201**, got **201**: **PASS**

```json
{
    "delivery_id": "9870b7b2-97f0-48d6-9f4a-c7f3447332ff",
    "order_id": "7261a41c-f508-4c93-a9f7-11415e982099",
    "status": "SCHEDULED",
    "courier_service": "G4S Courier",
    "shipping_address": "Kimathi Street, Nairobi",
    "estimated_delivery_date": "2026-12-15",
    "created_at": "2026-12-09T15:18:05.353320+00:00",
    "updated_at": "2026-12-09T15:18:05.353338+00:00",
    "history": [
        {
            "status": "SCHEDULED",
            "at": "2026-12-09T15:18:05.353340+00:00"
        }
    ]
}
```

### TC11. Update the delivery to DISPATCHED

```bash
curl -X PUT -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier","estimated_delivery_date":"2026-12-15","status":"DISPATCHED"}' http://127.0.0.1:5000/api/v1/deliveries/7261a41c-f508-4c93-a9f7-11415e982099
```

Expected **200**, got **200**: **PASS**

```json
{
    "delivery_id": "9870b7b2-97f0-48d6-9f4a-c7f3447332ff",
    "order_id": "7261a41c-f508-4c93-a9f7-11415e982099",
    "status": "DISPATCHED",
    "courier_service": "G4S Courier",
    "shipping_address": "Kimathi Street, Nairobi",
    "estimated_delivery_date": "2026-12-15",
    "created_at": "2026-12-09T15:18:05.353320+00:00",
    "updated_at": "2026-12-09T15:18:05.412065+00:00",
    "history": [
        {
            "status": "SCHEDULED",
            "at": "2026-12-09T15:18:05.353340+00:00"
        },
        {
            "status": "DISPATCHED",
            "at": "2026-12-09T15:18:05.412065+00:00"
        }
    ]
}
```

### TC12. Retrieve the order with its delivery

```bash
curl -H 'X-API-Key: <API_KEY>' http://127.0.0.1:5000/api/v1/orders/7261a41c-f508-4c93-a9f7-11415e982099
```

Expected **200**, got **200**: **PASS**

```json
{
    "order_id": "7261a41c-f508-4c93-a9f7-11415e982099",
    "customer_id": "cust-001",
    "isbn": "978-0132350884",
    "title": "Clean Code",
    "quantity": 2,
    "unit_price": 2500.0,
    "total_amount": 5000.0,
    "currency": "KES",
    "status": "SHIPPED",
    "payment": {
        "method": "mpesa",
        "status": "PAID",
        "amount": 5000.0,
        "currency": "KES",
        "reference": "MPESA-2C2AC6FF72",
        "processed_at": "2026-12-09T15:18:05.101035+00:00"
    },
    "created_at": "2026-12-09T15:18:05.101066+00:00",
    "delivery": {
        "delivery_id": "9870b7b2-97f0-48d6-9f4a-c7f3447332ff",
        "order_id": "7261a41c-f508-4c93-a9f7-11415e982099",
        "status": "DISPATCHED",
        "courier_service": "G4S Courier",
        "shipping_address": "Kimathi Street, Nairobi",
        "estimated_delivery_date": "2026-12-15",
        "created_at": "2026-12-09T15:18:05.353320+00:00",
        "updated_at": "2026-12-09T15:18:05.412065+00:00",
        "history": [
            {
                "status": "SCHEDULED",
                "at": "2026-12-09T15:18:05.353340+00:00"
            },
            {
                "status": "DISPATCHED",
                "at": "2026-12-09T15:18:05.412065+00:00"
            }
        ]
    }
}
```

### TC13. Delivery for an unknown order returns 404

```bash
curl -X PUT -H 'X-API-Key: <API_KEY>' -H 'Content-Type: application/json' -d '{"shipping_address":"x","courier_service":"y","estimated_delivery_date":"2026-12-15"}' http://127.0.0.1:5000/api/v1/deliveries/does-not-exist
```

Expected **404**, got **404**: **PASS**

```json
{
    "error": {
        "code": "ORDER_NOT_FOUND",
        "message": "Associated order not found in the Sales System."
    }
}
```

### TC14. Stock after the orders (42 - 2 = 40)

```bash
curl -H 'X-API-Key: <API_KEY>' http://127.0.0.1:5000/api/v1/books/978-0132350884
```

Expected **200**, got **200**: **PASS**

```json
{
    "isbn": "978-0132350884",
    "title": "Clean Code",
    "author": "Robert C. Martin",
    "genre": "Software Engineering",
    "price": 2500.0,
    "currency": "KES",
    "stock_level": 40
}
```

## Summary

14 of 14 cURL tests passed.
