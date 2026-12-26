"""Opens the SQLite database and creates its tables the first time."""

import sqlite3
from pathlib import Path

from eventab.errors import StorageError

SCHEMA_VERSION = 1

# A person who is part of an expense or payment cannot be deleted: those references
# have no CASCADE, so SQLite refuses.
_SCHEMA = """
BEGIN;
CREATE TABLE groups (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    currency TEXT NOT NULL
);
CREATE TABLE people (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL REFERENCES groups (id) ON DELETE CASCADE,
    name     TEXT NOT NULL
);
CREATE TABLE expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id    INTEGER NOT NULL REFERENCES groups (id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    cents       INTEGER NOT NULL CHECK (cents > 0),
    day         TEXT NOT NULL,
    payer_id    INTEGER NOT NULL REFERENCES people (id)
);
CREATE TABLE expense_parts (
    expense_id INTEGER NOT NULL REFERENCES expenses (id) ON DELETE CASCADE,
    person_id  INTEGER NOT NULL REFERENCES people (id),
    parts      INTEGER NOT NULL CHECK (parts > 0),
    PRIMARY KEY (expense_id, person_id)
);
CREATE TABLE payments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id    INTEGER NOT NULL REFERENCES groups (id) ON DELETE CASCADE,
    cents       INTEGER NOT NULL CHECK (cents > 0),
    day         TEXT NOT NULL,
    sender_id   INTEGER NOT NULL REFERENCES people (id),
    receiver_id INTEGER NOT NULL REFERENCES people (id),
    CHECK (sender_id <> receiver_id)
);
CREATE INDEX people_by_group ON people (group_id);
CREATE INDEX expenses_by_group ON expenses (group_id);
CREATE INDEX payments_by_group ON payments (group_id);
PRAGMA user_version = 1;
COMMIT;
"""


def connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def prepare(path: Path) -> None:
    """Create the database if it is new, and check that it belongs to EvenTab if it is not."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = connect(path)
        try:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            tables = connection.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
            if version == 0 and tables == 0:
                connection.executescript(_SCHEMA)
            elif version != SCHEMA_VERSION or not _has_our_tables(connection):
                raise StorageError(f"{path} was not made by this version of EvenTab.")
        finally:
            connection.close()
    except (OSError, sqlite3.Error) as error:
        raise StorageError(f"Cannot use {path} as the database: {error}") from error


def _has_our_tables(connection: sqlite3.Connection) -> bool:
    query = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'expense_parts'"
    return connection.execute(query).fetchone() is not None
