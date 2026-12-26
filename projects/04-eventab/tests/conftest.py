"""A fresh database for every test, and a helper that uses the pages like a browser."""

from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from flask.testing import FlaskClient

from eventab import storage
from eventab.app import create_app
from eventab.database import connect
from eventab.forms import expense_values
from eventab.models import Expense, Group


class Site:
    """The app with one group: Asha (1), Ben (2) and Chloe (3)."""

    def __init__(self, database: Path) -> None:
        self.database = database
        self.client: FlaskClient = create_app(database).test_client()
        self.post("/groups/new", name="Trip", currency="$", new_people="Asha\nBen\nChloe")

    def get(self, address: str, status: int = 200) -> str:
        response = self.client.get(address)
        assert response.status_code == status
        return response.text

    def post(self, address: str, status: int = 302, **fields: str) -> str:
        response = self.client.post(address, data=fields)
        assert response.status_code == status, response.text
        return response.text

    def add_expense(self, status: int = 302, **changes: str) -> str:
        """Send the expense form: Asha pays 30.00 for everyone, unless changed."""
        fields = {
            "description": "Dinner",
            "amount": "30",
            "day": "2026-03-10",
            "payer": "1",
            "parts-1": "1",
            "parts-2": "1",
            "parts-3": "1",
        }
        return self.post("/groups/1/expenses/new", status, **(fields | changes))

    def group(self, group_id: int = 1) -> Group | None:
        with closing(connect(self.database)) as connection:
            return storage.load_group(connection, group_id)


@pytest.fixture
def site(tmp_path: Path) -> Site:
    return Site(tmp_path / "test.db")


def expense(cents: int, payer_id: int, parts: dict[int, int]) -> Expense:
    return Expense(None, "Something", cents, date(2026, 3, 10), payer_id, parts)


def form_of(group: Group) -> dict[str, str]:
    """What the browser would send for the first expense if nothing was changed."""
    return expense_values(group, group.expenses[0])
