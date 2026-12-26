import pytest

from slicedesk.errors import ValidationError
from slicedesk.models import Category, Discount, DiscountKind, MenuItem, OrderLine, Topping
from slicedesk.pricing import calculate_bill


def pizza(price=2000, quantity=1, *toppings):
    return OrderLine("Pizza", Category.PIZZA, price, quantity, toppings)


@pytest.mark.parametrize(("size", "base"), [("Small", 15), ("Medium", 20), ("Large", 25)])
@pytest.mark.parametrize("pepperoni", [True, False])
@pytest.mark.parametrize("cheese", [True, False])
def test_matches_the_original_pizza_order_script(item, size, base, pepperoni, cheese):
    toppings = [item("Pepperoni")] * pepperoni + [item("Extra Cheese")] * cheese
    line = OrderLine.from_menu(item(f"{size} Pizza"), toppings=tuple(toppings))
    expected_dollars = base + 2 * pepperoni + 1 * cheese
    assert calculate_bill([line], 0).total_cents == expected_dollars * 100


def test_toppings_are_charged_for_every_pizza():
    assert pizza(1000, 3, Topping("Olives", 100)).total_cents == 3300


def test_tax_is_added_after_the_discount():
    discount = Discount("TEN", DiscountKind.PERCENT, 1000)
    bill = calculate_bill([pizza()], 500, discount)
    assert (bill.subtotal_cents, bill.discount_cents, bill.tax_cents) == (2000, 200, 90)
    assert bill.total_cents == 1890


def test_fixed_discount_never_makes_the_total_negative():
    bill = calculate_bill([pizza()], 500, Discount("BIG", DiscountKind.FIXED, 9999))
    assert bill.discount_cents == 2000
    assert bill.total_cents == 0


def test_discount_minimum_is_inclusive():
    discount = Discount("MIN", DiscountKind.FIXED, 500, min_subtotal_cents=2000)
    assert calculate_bill([pizza(2000)], 0, discount).total_cents == 1500
    with pytest.raises(ValidationError, match=r"at least \$20\.00"):
        calculate_bill([pizza(1999)], 0, discount)


def test_inactive_discount_is_refused():
    with pytest.raises(ValidationError, match="no longer active"):
        calculate_bill([pizza()], 0, Discount("OLD", DiscountKind.FIXED, 100, active=False))


def test_empty_order_is_refused():
    with pytest.raises(ValidationError, match="empty"):
        calculate_bill([], 0)


@pytest.mark.parametrize("quantity", [0, -1, 101])
def test_quantity_limits(quantity):
    with pytest.raises(ValidationError, match="Quantity"):
        pizza(1000, quantity)


def test_impossible_lines_are_refused():
    olives = Topping("Olives", 100)
    with pytest.raises(ValidationError, match="only be added to a pizza"):
        OrderLine("Cola", Category.DRINK, 200, toppings=(olives,))
    with pytest.raises(ValidationError, match="twice"):
        pizza(1000, 1, olives, olives)
    with pytest.raises(ValidationError, match="without a pizza"):
        OrderLine("Olives", Category.TOPPING, 100)


def test_only_items_on_sale_and_real_toppings_can_be_ordered():
    margherita = MenuItem(1, "Margherita", Category.PIZZA, 1000)
    with pytest.raises(ValidationError, match="not on sale"):
        OrderLine.from_menu(MenuItem(2, "Calzone", Category.PIZZA, 1000, active=False))
    with pytest.raises(ValidationError, match="not a topping"):
        OrderLine.from_menu(margherita, toppings=(MenuItem(3, "Cola", Category.DRINK, 200),))
