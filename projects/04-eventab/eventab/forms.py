"""Checks what was typed into a form and turns it into data the program can trust.

A browser sends every field as text, and anyone can send a form without using our
page. So nothing is taken for granted here, not even the choices in a drop-down list.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date

from eventab.errors import InvalidForm
from eventab.models import Expense, Group, Payment
from eventab.money import parse_money, plain_money

MAX_NAME = 40
MAX_TITLE = 80
MAX_CURRENCY = 5
MAX_PEOPLE = 50
MAX_PARTS = 99

_PARTS = re.compile(r"[0-9]{1,2}")


@dataclass(frozen=True)
class GroupInput:
    name: str
    currency: str
    names: dict[int, str]  # person id -> name, for people already in the group
    new_people: list[str]


class _Reader:
    """Reads fields one by one and collects the mistakes, so all are shown at once."""

    def __init__(self, form: Mapping[str, str]) -> None:
        self._form = form
        self.errors: dict[str, str] = {}

    def raw(self, field: str) -> str:
        return self._form.get(field, "")

    def text(self, field: str, longest: int) -> str:
        text = " ".join(self.raw(field).split())
        if not text:
            self.errors[field] = "Please fill this in."
        elif len(text) > longest:
            self.errors[field] = f"Please use at most {longest} characters."
        elif not text.isprintable():
            self.errors[field] = "This contains a character that cannot be shown."
        return text

    def money(self, field: str) -> int:
        cents = parse_money(self.raw(field))
        if cents is None:
            self.errors[field] = "Enter an amount like 12.50, up to 1000000."
        return cents or 0

    def day(self, field: str) -> date:
        try:
            return date.fromisoformat(self.raw(field))
        except ValueError:
            self.errors[field] = "Choose a date."
            return date.min

    def person(self, field: str, group: Group) -> int:
        for person in group.people:
            if self.raw(field) == str(person.id):
                return person.id
        self.errors[field] = "Choose a person."
        return 0

    def parts(self, group: Group) -> dict[int, int]:
        """Read the number of parts per person, and leave out everyone with zero."""
        result = {}
        for person in group.people:
            text = self.raw(parts_field(person.id)).strip() or "0"
            if not _PARTS.fullmatch(text):
                self.errors["parts"] = f"Parts must be whole numbers from 0 to {MAX_PARTS}."
                return {}
            if int(text):
                result[person.id] = int(text)
        if not result:
            self.errors["parts"] = "At least one person must take part."
        return result

    def new_people(self, field: str) -> list[str]:
        """Read one name per line."""
        names = [" ".join(line.split()) for line in self.raw(field).splitlines()]
        names = [name for name in names if name]
        if any(len(name) > MAX_NAME or not name.isprintable() for name in names):
            self.errors[field] = f"Each name can have at most {MAX_NAME} ordinary characters."
        return names

    def finish(self) -> None:
        if self.errors:
            raise InvalidForm(self.errors)


def parts_field(person_id: int) -> str:
    return f"parts-{person_id}"


def name_field(person_id: int) -> str:
    return f"name-{person_id}"


def read_group(form: Mapping[str, str], group: Group | None = None) -> GroupInput:
    """Read the form for a new group, or the settings of an existing one."""
    reader = _Reader(form)
    people = group.people if group else []
    result = GroupInput(
        name=reader.text("name", MAX_TITLE),
        currency=reader.text("currency", MAX_CURRENCY),
        names={person.id: reader.text(name_field(person.id), MAX_NAME) for person in people},
        new_people=reader.new_people("new_people"),
    )
    everyone = [*result.names.values(), *result.new_people]
    if "new_people" not in reader.errors:
        repeated = _first_repeated(name for name in everyone if name)
        if repeated:
            reader.errors["new_people"] = f"Two people are called {repeated}. Make them different."
        elif not 2 <= len(everyone) <= MAX_PEOPLE:
            reader.errors["new_people"] = f"A group needs 2 to {MAX_PEOPLE} people."
    reader.finish()
    return result


def _first_repeated(names: Iterable[str]) -> str | None:
    seen = set()
    for name in names:
        if name.casefold() in seen:
            return name
        seen.add(name.casefold())
    return None


def read_expense(form: Mapping[str, str], group: Group, expense_id: int | None = None) -> Expense:
    reader = _Reader(form)
    expense = Expense(
        id=expense_id,
        description=reader.text("description", MAX_TITLE),
        cents=reader.money("amount"),
        day=reader.day("day"),
        payer_id=reader.person("payer", group),
        parts=reader.parts(group),
    )
    reader.finish()
    return expense


def read_payment(form: Mapping[str, str], group: Group) -> Payment:
    reader = _Reader(form)
    payment = Payment(
        id=None,
        cents=reader.money("amount"),
        day=reader.day("day"),
        sender_id=reader.person("sender", group),
        receiver_id=reader.person("receiver", group),
    )
    if payment.sender_id == payment.receiver_id and "receiver" not in reader.errors:
        reader.errors["receiver"] = "Choose two different people."
    reader.finish()
    return payment


def group_values(group: Group) -> dict[str, str]:
    """The text that the settings form shows at first."""
    names = {name_field(person.id): person.name for person in group.people}
    return {"name": group.name, "currency": group.currency, **names}


def new_expense_values(group: Group, today: date) -> dict[str, str]:
    """An empty expense that everyone shares equally."""
    return {
        "day": today.isoformat(),
        **{parts_field(person.id): "1" for person in group.people},
    }


def expense_values(group: Group, expense: Expense) -> dict[str, str]:
    return {
        "description": expense.description,
        "amount": plain_money(expense.cents),
        "day": expense.day.isoformat(),
        "payer": str(expense.payer_id),
        **{parts_field(person.id): str(expense.parts.get(person.id, 0)) for person in group.people},
    }
