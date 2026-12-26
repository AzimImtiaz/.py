"""The billing rules. Pure calculations: no input, output or database."""

from collections.abc import Sequence

from slicedesk.errors import ValidationError
from slicedesk.models import Bill, Discount, DiscountKind, OrderLine
from slicedesk.money import format_money, percent_of


def discount_amount(subtotal_cents: int, discount: Discount, symbol: str = "$") -> int:
    """Return how much a discount takes off, or raise if it does not apply."""
    if not discount.active:
        raise ValidationError(f"Discount code {discount.code} is no longer active.")
    if subtotal_cents < discount.min_subtotal_cents:
        minimum = format_money(discount.min_subtotal_cents, symbol)
        raise ValidationError(
            f"Discount code {discount.code} needs an order of at least {minimum}."
        )
    if discount.kind is DiscountKind.PERCENT:
        return percent_of(subtotal_cents, discount.value)
    return min(discount.value, subtotal_cents)


def calculate_bill(
    lines: Sequence[OrderLine],
    tax_rate_points: int,
    discount: Discount | None = None,
    symbol: str = "$",
) -> Bill:
    """Work out the bill: add up lines, take off the discount, then add tax."""
    if not lines:
        raise ValidationError("The order is empty.")
    subtotal = sum(line.total_cents for line in lines)
    saved = discount_amount(subtotal, discount, symbol) if discount else 0
    tax = percent_of(subtotal - saved, tax_rate_points)
    return Bill(
        subtotal_cents=subtotal,
        discount_code=discount.code if discount else None,
        discount_cents=saved,
        tax_rate_points=tax_rate_points,
        tax_cents=tax,
        total_cents=subtotal - saved + tax,
    )
