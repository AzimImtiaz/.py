"""Fills an empty database with made-up orders so the reports have data to show."""

import random
from datetime import datetime, time, timedelta

from slicedesk.errors import ValidationError
from slicedesk.models import Category, OrderLine, PaymentMethod
from slicedesk.repository import Repository
from slicedesk.shop import Shop

DAYS = 14
NOTE_CENTS = 1000  # cash customers pay with 10.00 notes
_CUSTOMERS = ["Amina", "Ben", "Chloe", "Dev", "Elena", "Farid", "Grace", ""]


def load_demo_orders(repository: Repository, today: datetime, seed: int = 1) -> int:
    """Create two weeks of sample orders ending yesterday. Returns how many."""
    if repository.has_orders():
        raise ValidationError("Demo data can only be added to a database without orders.")
    rng = random.Random(seed)
    moment = today
    shop = Shop(repository, now=lambda: moment)
    pizzas = shop.menu(Category.PIZZA)
    toppings = shop.menu(Category.TOPPING)
    extras = shop.menu(Category.SIDE, Category.DRINK)
    if not pizzas:
        raise ValidationError("Demo data needs at least one pizza on the menu.")
    welcome = next((d for d in shop.discounts() if d.code == "WELCOME10" and d.active), None)

    count = 0
    for days_ago in range(DAYS, 0, -1):
        day = today.date() - timedelta(days=days_ago)
        minutes = sorted(rng.sample(range(11 * 60, 22 * 60), rng.randint(4, 10)))
        for minute in minutes:
            moment = datetime.combine(day, time(minute // 60, minute % 60))
            chosen = rng.sample(toppings, rng.randint(0, min(3, len(toppings))))
            lines = [OrderLine.from_menu(rng.choice(pizzas), rng.randint(1, 2), tuple(chosen))]
            if extras and rng.random() < 0.6:
                lines.append(OrderLine.from_menu(rng.choice(extras), rng.randint(1, 3)))
            discount = welcome if rng.random() < 0.2 else None
            total = shop.quote(lines, discount).total_cents
            order = shop.place_order(
                lines,
                PaymentMethod.CARD if rng.random() < 0.6 else PaymentMethod.CASH,
                tendered_cents=-(-total // NOTE_CENTS) * NOTE_CENTS,
                customer_name=rng.choice(_CUSTOMERS),
                discount=discount,
            )
            count += 1
            if rng.random() < 0.04:
                shop.void_order(order.id, "Customer changed their mind")
    return count
