"""Sample data for trying EvenTab without typing anything."""

from contextlib import closing
from datetime import date
from pathlib import Path

from eventab import storage
from eventab.database import connect, prepare
from eventab.models import Expense, Payment


def fill_demo(database: Path) -> None:
    prepare(database)
    with closing(connect(database)) as connection:
        group_id = storage.create_group(
            connection, "Weekend in Lisbon", "€", ["Asha", "Ben", "Chloe", "Dev"]
        )
        asha, ben, chloe, dev = (
            person.id for person in storage.load_group(connection, group_id).people
        )
        everyone = {asha: 1, ben: 1, chloe: 1, dev: 1}
        expenses = [
            ("Apartment, 2 nights", 31000, date(2026, 5, 8), asha, everyone),
            ("Groceries", 4735, date(2026, 5, 8), ben, everyone),
            ("Seafood dinner", 9680, date(2026, 5, 9), chloe, {asha: 1, ben: 2, chloe: 1}),
            ("Tram tickets", 1290, date(2026, 5, 9), dev, everyone),
            ("Surf lesson", 7000, date(2026, 5, 10), ben, {ben: 1, dev: 1}),
        ]
        for description, cents, day, payer_id, parts in expenses:
            expense = Expense(None, description, cents, day, payer_id, parts)
            storage.save_expense(connection, group_id, expense)
        storage.add_payment(connection, group_id, Payment(None, 5000, date(2026, 5, 11), dev, asha))
