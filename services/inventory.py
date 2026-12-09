"""Mock Inventory System.

Holds book details and stock levels in memory. The catalog is loaded from
data/books.json each time the service is reset, so every test run and every
server start begins from the same known state.
"""
import copy
import json
import os
import threading

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "books.json")

inventory_db = {}
_lock = threading.Lock()  # stops two orders taking the same last copy


def _normalize(isbn):
    """Compare ISBNs without hyphens or spaces, so 9780132350884 == 978-0132350884."""
    return str(isbn).replace("-", "").replace(" ", "")


def reset():
    """Reload the catalog from the JSON file (used at start-up and in tests)."""
    with open(DATA_FILE, encoding="utf-8") as f:
        books = json.load(f)
    inventory_db.clear()
    for book in books:
        inventory_db[_normalize(book["isbn"])] = book


def list_books(author=None, genre=None, in_stock=None):
    """Return copies of all books, optionally filtered."""
    books = list(inventory_db.values())
    if author:
        books = [b for b in books if author.lower() in b["author"].lower()]
    if genre:
        books = [b for b in books if genre.lower() == b["genre"].lower()]
    if in_stock is True:
        books = [b for b in books if b["stock_level"] > 0]
    return copy.deepcopy(books)


def get_book(isbn):
    """Return a copy of one book, or None if the ISBN is unknown."""
    book = inventory_db.get(_normalize(isbn))
    return copy.deepcopy(book) if book else None


def check_stock(isbn, quantity):
    """True if the requested quantity is available."""
    book = inventory_db.get(_normalize(isbn))
    return book is not None and book["stock_level"] >= quantity


def reserve_stock(isbn, quantity):
    """Take stock for an order. Returns False if there is not enough."""
    with _lock:
        book = inventory_db.get(_normalize(isbn))
        if book is None or book["stock_level"] < quantity:
            return False
        book["stock_level"] -= quantity
        return True


def release_stock(isbn, quantity):
    """Give stock back, for example when a payment is declined."""
    with _lock:
        book = inventory_db.get(_normalize(isbn))
        if book is not None:
            book["stock_level"] += quantity


reset()
