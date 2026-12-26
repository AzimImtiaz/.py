import random
from datetime import date

from eventab.models import Group, Payment, Person
from eventab.splitting import Balance, Transfer, balances, settle_up, split
from tests.conftest import expense


def make_group(size, expenses=(), payments=()):
    people = [Person(number, f"Person {number}") for number in range(1, size + 1)]
    return Group(1, "Trip", "$", people, list(expenses), list(payments))


def test_equal_split_gives_the_left_over_cent_to_the_first():
    assert split(1000, {1: 1, 2: 1, 3: 1}) == {1: 334, 2: 333, 3: 333}


def test_split_by_parts():
    assert split(900, {1: 2, 2: 1}) == {1: 600, 2: 300}


def test_left_over_cent_goes_to_whoever_lost_the_most():
    # The exact shares are 14.28..., 28.57... and 57.14..., so person 2 lost the most.
    assert split(100, {1: 1, 2: 2, 3: 4}) == {1: 14, 2: 29, 3: 57}


def test_one_cent_between_three_people():
    assert split(1, {1: 1, 2: 1, 3: 1}) == {1: 1, 2: 0, 3: 0}


def test_balance_of_payer_and_others():
    result = balances(make_group(3, [expense(3000, 1, {1: 1, 2: 1})]))
    assert [balance.cents for balance in result] == [1500, -1500, 0]
    assert (result[0].paid, result[0].share) == (3000, 1500)


def test_payer_who_does_not_take_part_gets_everything_back():
    result = balances(make_group(2, [expense(3000, 1, {2: 1})]))
    assert [balance.cents for balance in result] == [3000, -3000]


def test_payment_reduces_both_balances():
    payment = Payment(1, 500, date(2026, 3, 11), sender_id=2, receiver_id=1)
    result = balances(make_group(2, [expense(3000, 1, {1: 1, 2: 1})], [payment]))
    assert [balance.cents for balance in result] == [1000, -1000]


def test_settle_up_skips_the_person_in_the_middle():
    # Person 1 owes 2 and person 2 owes 3 the same amount, so 1 can pay 3 directly.
    group = make_group(3, [expense(1000, 2, {1: 1}), expense(1000, 3, {2: 1})])
    assert settle_up(balances(group)) == [Transfer(1, 3, 1000)]


def test_nothing_to_settle():
    assert settle_up([Balance(1), Balance(2)]) == []


def test_random_groups_always_settle_exactly():
    chance = random.Random(4)  # a fixed seed, so a failure can be repeated
    for _ in range(300):
        size = chance.randint(2, 9)
        people = range(1, size + 1)
        expenses = []
        for _ in range(chance.randint(1, 12)):
            involved = chance.sample(people, chance.randint(1, size))
            parts = {person: chance.randint(1, 5) for person in involved}
            made = expense(chance.randint(1, 99_999), chance.choice(people), parts)
            assert sum(split(made.cents, parts).values()) == made.cents
            expenses.append(made)

        transfers = settle_up(balances(make_group(size, expenses)))
        payments = [
            Payment(None, move.cents, date(2026, 3, 11), move.sender_id, move.receiver_id)
            for move in transfers
        ]

        assert len(transfers) < size
        assert all(move.cents > 0 for move in transfers)
        settled = balances(make_group(size, expenses, payments))
        assert all(balance.cents == 0 for balance in settled)
