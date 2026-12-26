from datetime import date, datetime

import pytest

from slicedesk.demo import load_demo_orders
from slicedesk.errors import NotFoundError, ValidationError
from slicedesk.models import Category, DiscountKind, OrderStatus, PaymentMethod

from .conftest import NOW


def test_saved_order_is_loaded_back_unchanged(shop, sell):
    order = sell("Large Pizza", "Pepperoni", "Olives", quantity=2, cash=10000, customer=" Zoë  B ")
    assert shop.order(order.id) == order
    assert order.created_at == NOW
    assert order.customer_name == "Zoë B"
    assert [t.name for t in order.lines[0].toppings] == ["Pepperoni", "Olives"]
    assert order.bill.total_cents == 5880  # (25 + 2 + 1) * 2 = 56.00, plus 5% tax
    assert order.change_cents == 4120


def test_card_payment_is_exact_and_name_is_optional(sell):
    order = sell()
    assert order.tendered_cents == order.bill.total_cents
    assert order.customer_name == "Walk-in"


@pytest.mark.parametrize("cash", [0, 1574])
def test_too_little_cash_saves_nothing(shop, sell, cash):
    with pytest.raises(ValidationError, match=r"total is \$15\.75"):
        sell(cash=cash)
    assert not shop.has_orders()


def test_price_and_tax_changes_do_not_alter_old_orders(shop, sell, item):
    before = sell()
    shop.change_price(item("Small Pizza").id, 9900)
    shop.update_settings("New Name", "€", 2000)
    assert shop.order(before.id) == before
    assert sell().bill.total_cents == 11880


def test_void_order(shop, sell):
    order = shop.void_order(sell().id, "Wrong size")
    assert order.status is OrderStatus.VOID
    assert order.void_reason == "Wrong size"
    with pytest.raises(ValidationError, match="already been voided"):
        shop.void_order(order.id, "Again")


def test_void_needs_a_reason(shop, sell):
    order = sell()
    with pytest.raises(ValidationError, match="reason"):
        shop.void_order(order.id, "  ")
    assert shop.order(order.id).status is OrderStatus.PAID


@pytest.mark.parametrize("order_id", [-1, 0, 1, 10**30])
def test_unknown_order(shop, order_id):
    with pytest.raises(NotFoundError):
        shop.order(order_id)


def test_menu_changes(shop):
    added = shop.add_menu_item("  Pesto ", Category.TOPPING, 175)
    assert added in shop.menu(Category.TOPPING)
    assert shop.toggle_menu_item(added.id).active is False
    assert added.id not in [i.id for i in shop.menu()]
    assert added.id in [i.id for i in shop.menu(include_inactive=True)]
    assert shop.toggle_menu_item(added.id).active is True


def test_menu_rules(shop):
    with pytest.raises(ValidationError, match="already on the menu"):
        shop.add_menu_item("small pizza", Category.PIZZA, 100)
    with pytest.raises(ValidationError, match="empty"):
        shop.add_menu_item(" ", Category.PIZZA, 100)
    with pytest.raises(ValidationError, match="at most 30"):
        shop.add_menu_item("x" * 31, Category.PIZZA, 100)
    with pytest.raises(ValidationError, match="negative"):
        shop.add_menu_item("Free money", Category.PIZZA, -1)
    with pytest.raises(NotFoundError):
        shop.change_price(999, 100)


def test_discount_codes_ignore_case(shop, sell):
    shop.add_discount("half", DiscountKind.PERCENT, 5000)
    order = sell(discount=shop.find_discount(" Half "))
    assert order.bill.discount_code == "HALF"
    assert order.bill.discount_cents == 750


def test_discount_rules(shop):
    for code, kind, value, message in [
        ("WELCOME10", DiscountKind.FIXED, 100, "already exists"),
        ("A B", DiscountKind.FIXED, 100, "letters and numbers"),
        ("ZERO", DiscountKind.FIXED, 0, "more than zero"),
        ("OVER", DiscountKind.PERCENT, 10001, "more than 100%"),
    ]:
        with pytest.raises(ValidationError, match=message):
            shop.add_discount(code, kind, value)
    with pytest.raises(NotFoundError):
        shop.find_discount("NOPE")


def test_switching_a_discount_off(shop, sell):
    assert shop.toggle_discount("welcome10").active is False
    with pytest.raises(ValidationError, match="no longer active"):
        sell(discount=shop.find_discount("WELCOME10"))


def test_settings_rules(shop):
    for name, symbol, tax in [
        ("", "$", 0),
        ("Shop", "", 0),
        ("Shop", "1", 0),
        ("Shop", "$", 10001),
    ]:
        with pytest.raises(ValidationError):
            shop.update_settings(name, symbol, tax)
    assert shop.settings.shop_name == "SliceDesk Pizza"


def test_report_adds_up(shop, sell, clock):
    clock.moment = datetime(2026, 3, 8, 23, 59, 59)
    sell("Small Pizza", "Olives", quantity=2)  # 32.00 + 1.60 tax
    clock.moment = datetime(2026, 3, 9, 0, 0, 0)
    sell("Cola", quantity=4, cash=5000)  # 10.00 + 0.50 tax
    sell("Large Pizza", discount=shop.find_discount("WELCOME10"))  # 25 - 2.50 + 1.13
    shop.void_order(sell("Large Pizza").id, "Mistake")

    report = shop.sales_report(date(2026, 3, 8), date(2026, 3, 9))
    assert (report.order_count, report.void_count) == (3, 1)
    assert report.subtotal_cents == 6700
    assert report.discount_cents == 250
    assert report.tax_cents == 323
    assert report.total_cents == 3360 + 1050 + 2363 == 6773
    assert report.average_cents == 2258
    assert report.by_payment == {PaymentMethod.CASH: 1050, PaymentMethod.CARD: 5723}
    assert [(i.name, i.quantity, i.revenue_cents) for i in report.top_items] == [
        ("Cola", 4, 1000),
        ("Small Pizza", 2, 3200),
        ("Large Pizza", 1, 2500),
    ]
    assert [(t.name, t.quantity, t.revenue_cents) for t in report.top_toppings] == [
        ("Olives", 2, 200)
    ]
    assert [(d.day.day, d.order_count, d.total_cents) for d in report.by_day] == [
        (8, 1, 3360),
        (9, 2, 3413),
    ]

    # Midnight belongs to the new day only.
    assert shop.sales_report(date(2026, 3, 8), date(2026, 3, 8)).order_count == 1
    assert len(shop.orders_between(date(2026, 3, 9), date(2026, 3, 9))) == 3


def test_empty_report(shop):
    report = shop.sales_report(date(2026, 1, 1), date(2026, 1, 2))
    assert report.order_count == report.total_cents == report.average_cents == 0
    with pytest.raises(ValidationError, match="start date"):
        shop.sales_report(date(2026, 1, 2), date(2026, 1, 1))


def test_demo_data_totals_agree_with_the_orders(shop, repository):
    count = load_demo_orders(repository, NOW)
    orders = shop.orders_between(date(2026, 1, 1), NOW.date())
    paid = [order for order in orders if order.status is OrderStatus.PAID]
    report = shop.sales_report(date(2026, 1, 1), NOW.date())
    assert len(orders) == count
    assert report.total_cents == sum(order.bill.total_cents for order in paid)
    assert max(order.created_at for order in orders) < NOW
    with pytest.raises(ValidationError, match="without orders"):
        load_demo_orders(repository, NOW)
