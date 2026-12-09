"""Mock subsystems for the Bookstore Management System.

Each module stands in for a separate system with its own in-memory store:
inventory (books and stock), sales (orders and payments) and delivery.
The API in main.py is the only part that talks to all three.
"""
from . import delivery, inventory, sales


def reset_all():
    """Return every mock system to its starting state."""
    inventory.reset()
    sales.reset()
    delivery.reset()
