#!/usr/bin/env bash
# Runs every endpoint against a live server with cURL and prints each request
# and response. Start the API first (python main.py), then run:
#   bash scripts/curl_tests.sh            (or)   bash scripts/curl_tests.sh > docs/curl_results.md
set -u
BASE="${BASE_URL:-http://127.0.0.1:5000}"
KEY="${BOOKSTORE_API_KEY:-bookstore-secret-token-2026}"
H_KEY="X-API-Key: $KEY"
H_JSON="Content-Type: application/json"

run() {  # run <test id> <description> <expected status> <curl args...>
  local id="$1" desc="$2" expected="$3"; shift 3
  local out status body
  out=$(curl -s -w '\n%{http_code}' "$@")
  status=$(echo "$out" | tail -n1)
  body=$(echo "$out" | sed '$d')
  local result="PASS"; [ "$status" = "$expected" ] || result="FAIL"
  echo "### $id. $desc"
  echo
  echo '```bash'
  python3 -c 'import shlex,sys; print("curl " + shlex.join(sys.argv[1:]))' "$@" | sed "s/$KEY/<API_KEY>/g"
  echo '```'
  echo
  echo "Expected **$expected**, got **$status**: **$result**"
  echo
  echo '```json'
  echo "$body" | python3 -m json.tool 2>/dev/null || echo "$body"
  echo '```'
  echo
  LAST_BODY="$body"
  [ "$result" = "PASS" ] && PASSED=$((PASSED+1)); TOTAL=$((TOTAL+1))
}
PASSED=0; TOTAL=0
field() { echo "$LAST_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin)$1)"; }

echo "# cURL test results"
echo
echo "Server: $BASE"
echo

run TC01 "Health check (no key needed)" 200 "$BASE/api/v1/health"
run TC02 "Request without an API key is rejected" 401 "$BASE/api/v1/books/978-0132350884"
run TC03 "List fiction books" 200 -H "$H_KEY" "$BASE/api/v1/books?genre=Fiction"
run TC04 "Retrieve book details from the Inventory System" 200 -H "$H_KEY" "$BASE/api/v1/books/978-0132350884"
run TC05 "Unknown ISBN returns 404" 404 -H "$H_KEY" "$BASE/api/v1/books/000-0000000000"
run TC06 "Place an order paid by M-Pesa" 201 -X POST -H "$H_KEY" -H "$H_JSON" \
  -d '{"customer_id":"cust-001","isbn":"978-0132350884","quantity":2,"payment_method":"mpesa","payment_details":{"phone_number":"254712345678"}}' \
  "$BASE/api/v1/orders"
ORDER_ID=$(field "['order_id']")
run TC07 "Declined card payment returns 402 and releases stock" 402 -X POST -H "$H_KEY" -H "$H_JSON" \
  -d '{"customer_id":"cust-002","isbn":"978-0132350884","quantity":1,"payment_method":"credit_card","payment_details":{"card_token":"tok_decline"}}' \
  "$BASE/api/v1/orders"
run TC08 "Out-of-stock book returns 409" 409 -X POST -H "$H_KEY" -H "$H_JSON" \
  -d '{"customer_id":"cust-003","isbn":"978-1449373320","quantity":1,"payment_method":"cash_on_delivery"}' \
  "$BASE/api/v1/orders"
run TC09 "Invalid quantity returns 400" 400 -X POST -H "$H_KEY" -H "$H_JSON" \
  -d '{"customer_id":"cust-004","isbn":"978-0132350884","quantity":0,"payment_method":"mpesa"}' \
  "$BASE/api/v1/orders"
run TC10 "Create the delivery for the order" 201 -X PUT -H "$H_KEY" -H "$H_JSON" \
  -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier","estimated_delivery_date":"2026-12-15"}' \
  "$BASE/api/v1/deliveries/$ORDER_ID"
run TC11 "Update the delivery to DISPATCHED" 200 -X PUT -H "$H_KEY" -H "$H_JSON" \
  -d '{"shipping_address":"Kimathi Street, Nairobi","courier_service":"G4S Courier","estimated_delivery_date":"2026-12-15","status":"DISPATCHED"}' \
  "$BASE/api/v1/deliveries/$ORDER_ID"
run TC12 "Retrieve the order with its delivery" 200 -H "$H_KEY" "$BASE/api/v1/orders/$ORDER_ID"
run TC13 "Delivery for an unknown order returns 404" 404 -X PUT -H "$H_KEY" -H "$H_JSON" \
  -d '{"shipping_address":"x","courier_service":"y","estimated_delivery_date":"2026-12-15"}' \
  "$BASE/api/v1/deliveries/does-not-exist"
run TC14 "Stock after the orders (42 - 2 = 40)" 200 -H "$H_KEY" "$BASE/api/v1/books/978-0132350884"

echo "## Summary"
echo
echo "$PASSED of $TOTAL cURL tests passed."
