"""Opens the SQLite database and creates its tables the first time."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from slicedesk.errors import StorageError

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE menu_items (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    category    TEXT NOT NULL CHECK (category IN ('pizza', 'topping', 'side', 'drink')),
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    active      INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);
CREATE TABLE discounts (
    code               TEXT PRIMARY KEY COLLATE NOCASE,
    kind               TEXT NOT NULL CHECK (kind IN ('percent', 'fixed')),
    value              INTEGER NOT NULL CHECK (value > 0),
    min_subtotal_cents INTEGER NOT NULL DEFAULT 0 CHECK (min_subtotal_cents >= 0),
    active             INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);
CREATE TABLE orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL,
    customer_name   TEXT NOT NULL,
    subtotal_cents  INTEGER NOT NULL,
    discount_code   TEXT,
    discount_cents  INTEGER NOT NULL,
    tax_rate_points INTEGER NOT NULL,
    tax_cents       INTEGER NOT NULL,
    total_cents     INTEGER NOT NULL,
    payment_method  TEXT NOT NULL CHECK (payment_method IN ('cash', 'card')),
    tendered_cents  INTEGER NOT NULL CHECK (tendered_cents >= total_cents),
    status          TEXT NOT NULL DEFAULT 'paid' CHECK (status IN ('paid', 'void')),
    void_reason     TEXT
);
CREATE INDEX idx_orders_created_at ON orders (created_at);
CREATE TABLE order_lines (
    id               INTEGER PRIMARY KEY,
    order_id         INTEGER NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    item_name        TEXT NOT NULL,
    category         TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    quantity         INTEGER NOT NULL CHECK (quantity > 0)
);
CREATE INDEX idx_order_lines_order_id ON order_lines (order_id);
CREATE TABLE line_toppings (
    line_id     INTEGER NOT NULL REFERENCES order_lines (id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    PRIMARY KEY (line_id, name)
);
"""

# The pizza, pepperoni and cheese prices come from the original "Pizza Order.py".
_STARTER_MENU = [
    ("Small Pizza", "pizza", 1500),
    ("Medium Pizza", "pizza", 2000),
    ("Large Pizza", "pizza", 2500),
    ("Pepperoni", "topping", 200),
    ("Extra Cheese", "topping", 100),
    ("Mushrooms", "topping", 150),
    ("Olives", "topping", 100),
    ("Garlic Bread", "side", 550),
    ("Potato Wedges", "side", 450),
    ("Cola", "drink", 250),
    ("Mineral Water", "drink", 150),
]
_STARTER_DISCOUNTS = [
    ("WELCOME10", "percent", 1000, 0),
    ("FAMILY5", "fixed", 500, 4000),
]


@contextmanager
def storage_errors() -> Iterator[None]:
    """Turn low-level SQLite failures into a StorageError with a clear message."""
    try:
        yield
    except sqlite3.Error as error:
        raise StorageError(f"Database problem: {error}") from error


def connect(path: str | Path) -> sqlite3.Connection:
    """Open the database at ``path``, setting it up if it is new.

    Pass ``":memory:"`` for a temporary database that lives only in memory.
    """
    if str(path) != ":memory:":
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise StorageError(f"Cannot create the folder for {path}: {error}") from error
    with storage_errors():
        connection = sqlite3.connect(path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            _prepare(connection)
        except BaseException:
            connection.close()
            raise
    return connection


def _prepare(connection: sqlite3.Connection) -> None:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return
    if version != 0:
        raise StorageError("This database was made by a different version of SliceDesk.")
    if connection.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]:
        raise StorageError("This file is a database, but it does not belong to SliceDesk.")
    # One transaction: a crash half way leaves an empty file, never a partial setup.
    with connection:
        connection.execute("BEGIN")
        for statement in _SCHEMA.split(";"):
            if statement.strip():
                connection.execute(statement)
        connection.executemany(
            "INSERT INTO menu_items (name, category, price_cents) VALUES (?, ?, ?)", _STARTER_MENU
        )
        connection.executemany(
            "INSERT INTO discounts (code, kind, value, min_subtotal_cents) VALUES (?, ?, ?, ?)",
            _STARTER_DISCOUNTS,
        )
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
