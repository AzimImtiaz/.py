"""Shared helpers. Every test gets a fresh database that lives only in memory."""

from collections.abc import Callable, Iterator
from datetime import datetime

import pytest

from slicedesk.database import connect
from slicedesk.models import MenuItem, Order, OrderLine, PaymentMethod
from slicedesk.repository import Repository
from slicedesk.shop import Shop

NOW = datetime(2026, 3, 10, 18, 30)


class Clock:
    """A clock that tests can set to any moment."""

    def __init__(self) -> None:
        self.moment = NOW

    def __call__(self) -> datetime:
        return self.moment


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def repository() -> Iterator[Repository]:
    connection = connect(":memory:")
    yield Repository(connection)
    connection.close()


@pytest.fixture
def shop(repository: Repository, clock: Clock) -> Shop:
    return Shop(repository, clock)


@pytest.fixture
def item(shop: Shop) -> Callable[[str], MenuItem]:
    """Look up a menu item by name."""
    return lambda name: next(i for i in shop.menu(include_inactive=True) if i.name == name)


@pytest.fixture
def sell(shop: Shop, item: Callable[[str], MenuItem]) -> Callable[..., Order]:
    """Sell one product by card (or cash, when ``cash`` is given)."""

    def _sell(name="Small Pizza", *toppings, quantity=1, cash=None, discount=None, customer=""):
        line = OrderLine.from_menu(item(name), quantity, tuple(item(t) for t in toppings))
        method = PaymentMethod.CARD if cash is None else PaymentMethod.CASH
        return shop.place_order([line], method, cash, customer, discount)

    return _sell
