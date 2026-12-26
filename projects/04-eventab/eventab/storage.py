"""Reads and writes groups. All SQL queries that the pages need are in this file."""

import sqlite3
from datetime import date

from eventab.models import Expense, Group, GroupSummary, Payment, Person


def list_groups(connection: sqlite3.Connection) -> list[GroupSummary]:
    rows = connection.execute(
        """
        SELECT id, name, currency,
               (SELECT COUNT(*) FROM people WHERE group_id = groups.id) AS people,
               (SELECT COALESCE(SUM(cents), 0) FROM expenses WHERE group_id = groups.id) AS spent
        FROM groups ORDER BY id DESC
        """
    )
    return [GroupSummary(**row) for row in rows]


def load_group(connection: sqlite3.Connection, group_id: int) -> Group | None:
    """Read one group with its people, expenses and payments, the newest first."""
    with connection:
        # One transaction, so that a change in another window cannot come between the queries.
        connection.execute("BEGIN")
        row = connection.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
        if row is None:
            return None
        return Group(
            id=row["id"],
            name=row["name"],
            currency=row["currency"],
            people=_load_people(connection, group_id),
            expenses=_load_expenses(connection, group_id),
            payments=_load_payments(connection, group_id),
        )


def _load_people(connection: sqlite3.Connection, group_id: int) -> list[Person]:
    rows = connection.execute(
        "SELECT id, name FROM people WHERE group_id = ? ORDER BY id", (group_id,)
    )
    return [Person(**row) for row in rows]


def _load_payments(connection: sqlite3.Connection, group_id: int) -> list[Payment]:
    rows = connection.execute(
        "SELECT * FROM payments WHERE group_id = ? ORDER BY day DESC, id DESC", (group_id,)
    )
    return [
        Payment(
            id=row["id"],
            cents=row["cents"],
            day=date.fromisoformat(row["day"]),
            sender_id=row["sender_id"],
            receiver_id=row["receiver_id"],
        )
        for row in rows
    ]


def _load_expenses(connection: sqlite3.Connection, group_id: int) -> list[Expense]:
    parts: dict[int, dict[int, int]] = {}
    for row in connection.execute(
        """
        SELECT expense_id, person_id, parts FROM expense_parts
        WHERE expense_id IN (SELECT id FROM expenses WHERE group_id = ?) ORDER BY person_id
        """,
        (group_id,),
    ):
        parts.setdefault(row["expense_id"], {})[row["person_id"]] = row["parts"]
    rows = connection.execute(
        "SELECT * FROM expenses WHERE group_id = ? ORDER BY day DESC, id DESC", (group_id,)
    )
    return [
        Expense(
            id=row["id"],
            description=row["description"],
            cents=row["cents"],
            day=date.fromisoformat(row["day"]),
            payer_id=row["payer_id"],
            parts=parts[row["id"]],
        )
        for row in rows
    ]


def create_group(
    connection: sqlite3.Connection, name: str, currency: str, people: list[str]
) -> int:
    with connection:
        cursor = connection.execute(
            "INSERT INTO groups (name, currency) VALUES (?, ?)", (name, currency)
        )
        _add_people(connection, cursor.lastrowid, people)
    return cursor.lastrowid


def update_group(
    connection: sqlite3.Connection,
    group_id: int,
    name: str,
    currency: str,
    names: dict[int, str],
    new_people: list[str],
) -> None:
    """Change the group, rename its people (person id -> name) and add new ones."""
    with connection:
        connection.execute(
            "UPDATE groups SET name = ?, currency = ? WHERE id = ?", (name, currency, group_id)
        )
        connection.executemany(
            "UPDATE people SET name = ? WHERE id = ?",
            [(person_name, person_id) for person_id, person_name in names.items()],
        )
        _add_people(connection, group_id, new_people)


def _add_people(connection: sqlite3.Connection, group_id: int, names: list[str]) -> None:
    connection.executemany(
        "INSERT INTO people (group_id, name) VALUES (?, ?)", [(group_id, name) for name in names]
    )


def save_expense(connection: sqlite3.Connection, group_id: int, expense: Expense) -> None:
    """Add the expense, or replace the saved one if it has an id."""
    values = (expense.description, expense.cents, expense.day.isoformat(), expense.payer_id)
    with connection:
        if expense.id is None:
            expense_id = connection.execute(
                "INSERT INTO expenses (description, cents, day, payer_id, group_id)"
                " VALUES (?, ?, ?, ?, ?)",
                (*values, group_id),
            ).lastrowid
        else:
            expense_id = expense.id
            connection.execute(
                "UPDATE expenses SET description = ?, cents = ?, day = ?, payer_id = ?"
                " WHERE id = ?",
                (*values, expense_id),
            )
            connection.execute("DELETE FROM expense_parts WHERE expense_id = ?", (expense_id,))
        connection.executemany(
            "INSERT INTO expense_parts (expense_id, person_id, parts) VALUES (?, ?, ?)",
            [(expense_id, person_id, parts) for person_id, parts in expense.parts.items()],
        )


def add_payment(connection: sqlite3.Connection, group_id: int, payment: Payment) -> None:
    with connection:
        connection.execute(
            "INSERT INTO payments (group_id, cents, day, sender_id, receiver_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                group_id,
                payment.cents,
                payment.day.isoformat(),
                payment.sender_id,
                payment.receiver_id,
            ),
        )


def delete_group(connection: sqlite3.Connection, group_id: int) -> None:
    with connection:
        # People go last: expenses and payments still point to them.
        connection.execute("DELETE FROM expenses WHERE group_id = ?", (group_id,))
        connection.execute("DELETE FROM payments WHERE group_id = ?", (group_id,))
        connection.execute("DELETE FROM groups WHERE id = ?", (group_id,))


def delete_person(connection: sqlite3.Connection, person_id: int) -> None:
    with connection:
        connection.execute("DELETE FROM people WHERE id = ?", (person_id,))


def delete_expense(connection: sqlite3.Connection, expense_id: int) -> None:
    with connection:
        connection.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))


def delete_payment(connection: sqlite3.Connection, payment_id: int) -> None:
    with connection:
        connection.execute("DELETE FROM payments WHERE id = ?", (payment_id,))
