"""The calculations: each person's share, their balance, and who should pay whom.

Nothing here knows about web pages or the database.
"""

from dataclasses import dataclass

from eventab.models import Group


@dataclass
class Balance:
    """Where one person stands. A positive ``cents`` means the group owes them money."""

    person_id: int
    paid: int = 0
    share: int = 0
    settled: int = 0  # payments sent minus payments received

    @property
    def cents(self) -> int:
        return self.paid - self.share + self.settled


@dataclass(frozen=True)
class Transfer:
    """A suggested payment."""

    sender_id: int
    receiver_id: int
    cents: int


def split(cents: int, parts: dict[int, int]) -> dict[int, int]:
    """Divide an amount by parts, so that the shares add up to exactly that amount.

    Everyone's share is first rounded down. The cents left over go to those who lost
    the most by rounding, and to the first in the list when several lost the same.
    """
    total = sum(parts.values())
    shares = {person: cents * count // total for person, count in parts.items()}
    left_over = cents - sum(shares.values())
    by_loss = sorted(parts, key=lambda person: cents * parts[person] % total, reverse=True)
    for person in by_loss[:left_over]:
        shares[person] += 1
    return shares


def balances(group: Group) -> list[Balance]:
    """Return one balance per person. Together they always add up to zero."""
    result = {person.id: Balance(person.id) for person in group.people}
    for expense in group.expenses:
        result[expense.payer_id].paid += expense.cents
        for person_id, cents in split(expense.cents, expense.parts).items():
            result[person_id].share += cents
    for payment in group.payments:
        result[payment.sender_id].settled += payment.cents
        result[payment.receiver_id].settled -= payment.cents
    return list(result.values())


def settle_up(group_balances: list[Balance]) -> list[Transfer]:
    """Suggest payments that bring every balance to zero.

    The person who owes the most pays the person who is owed the most, until nothing
    is left. Each payment brings at least one of the two to zero, and the last payment
    brings both, so a group of N people needs at most N - 1 payments.
    """
    open_cents = {balance.person_id: balance.cents for balance in group_balances}
    transfers = []
    while any(open_cents.values()):
        sender = min(open_cents, key=open_cents.__getitem__)
        receiver = max(open_cents, key=open_cents.__getitem__)
        cents = min(-open_cents[sender], open_cents[receiver])
        open_cents[sender] += cents
        open_cents[receiver] -= cents
        transfers.append(Transfer(sender, receiver, cents))
    return transfers
