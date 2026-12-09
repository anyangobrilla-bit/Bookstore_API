"""Mock Delivery System.

Keeps one delivery record per order in memory and enforces a simple status
flow so a delivery cannot jump backwards (for example from DELIVERED to
DISPATCHED).
"""
import uuid
from datetime import date, datetime, timezone

STATUSES = ("SCHEDULED", "DISPATCHED", "IN_TRANSIT", "DELIVERED", "FAILED")
_ORDER = {s: i for i, s in enumerate(("SCHEDULED", "DISPATCHED", "IN_TRANSIT", "DELIVERED"))}

delivery_db = {}


class DeliveryError(Exception):
    """Raised for an invalid delivery update."""


def reset():
    delivery_db.clear()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _check_date(value):
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError):
        raise DeliveryError("estimated_delivery_date must be a date in YYYY-MM-DD format.")


def upsert_delivery(order_id, shipping_address, courier_service, estimated_delivery_date, status=None):
    """Create the delivery for an order, or update it if it already exists.

    Returns (record, created) where created is True for a new record.
    """
    _check_date(estimated_delivery_date)
    status = (status or "SCHEDULED").upper()
    if status not in STATUSES:
        raise DeliveryError(f"status must be one of: {', '.join(STATUSES)}.")

    existing = delivery_db.get(order_id)
    if existing:
        old, new = existing["status"], status
        if old in ("DELIVERED", "FAILED"):
            raise DeliveryError(f"Delivery is already {old} and can no longer be changed.")
        if new in _ORDER and old in _ORDER and _ORDER[new] < _ORDER[old]:
            raise DeliveryError(f"Status cannot move back from {old} to {new}.")
        existing.update({
            "shipping_address": shipping_address,
            "courier_service": courier_service,
            "estimated_delivery_date": estimated_delivery_date,
            "status": new,
            "updated_at": _now(),
        })
        existing["history"].append({"status": new, "at": existing["updated_at"]})
        return existing, False

    record = {
        "delivery_id": str(uuid.uuid4()),
        "order_id": order_id,
        "status": status,
        "courier_service": courier_service,
        "shipping_address": shipping_address,
        "estimated_delivery_date": estimated_delivery_date,
        "created_at": _now(),
        "updated_at": _now(),
        "history": [{"status": status, "at": _now()}],
    }
    delivery_db[order_id] = record
    return record, True


def get_delivery(order_id):
    return delivery_db.get(order_id)
