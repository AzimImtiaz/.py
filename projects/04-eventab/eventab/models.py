"""The data that the other modules pass around."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Person:
    id: int
    name: str


@dataclass(frozen=True)
class Expense:
    id: int | None  # None until it is saved
    description: str
    cents: int
    day: date
    payer_id: int
    parts: dict[int, int]  # person id -> number of parts, only for people who take part


@dataclass(frozen=True)
class Payment:
    """Money that one person gave to another to settle up."""

    id: int | None
    cents: int
    day: date
    sender_id: int
    receiver_id: int


@dataclass(frozen=True)
class Group:
    """A group with everything in it, so pages and calculations need no more queries."""

    id: int
    name: str
    currency: str
    people: list[Person]
    expenses: list[Expense]
    payments: list[Payment]

    def name_of(self, person_id: int) -> str:
        return next(person.name for person in self.people if person.id == person_id)

    def can_remove(self, person_id: int) -> bool:
        """Only people without expenses or payments can go, and two must always remain."""
        involved = {expense.payer_id for expense in self.expenses}
        involved.update(person for expense in self.expenses for person in expense.parts)
        involved.update(payment.sender_id for payment in self.payments)
        involved.update(payment.receiver_id for payment in self.payments)
        return person_id not in involved and len(self.people) > 2


@dataclass(frozen=True)
class GroupSummary:
    """One line in the list of groups."""

    id: int
    name: str
    currency: str
    people: int
    spent: int
