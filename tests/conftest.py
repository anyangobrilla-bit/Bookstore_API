import pytest

import services
from main import API_KEY, app


@pytest.fixture(autouse=True)
def fresh_data():
    """Every test starts with the original catalog and no orders or deliveries."""
    services.reset_all()
    yield
    services.reset_all()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture
def auth():
    return {"X-API-Key": API_KEY}


@pytest.fixture
def place_order(client, auth):
    """Helper that places an order and returns the response."""
    def _place(**overrides):
        body = {
            "customer_id": "cust-001",
            "isbn": "978-0132350884",
            "quantity": 2,
            "payment_method": "mpesa",
            "payment_details": {"phone_number": "254712345678"},
        }
        body.update(overrides)
        return client.post("/api/v1/orders", json=body, headers=auth)
    return _place
