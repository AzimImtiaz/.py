"""Turns an order into a plain-text receipt."""

import textwrap

from slicedesk.models import Order, OrderStatus, PaymentMethod, Settings
from slicedesk.money import format_money, format_percent

WIDTH = 42


def _row(left: str, right: str, indent: int = 0) -> list[str]:
    """Put text on the left and an amount on the right, wrapping long text."""
    room = WIDTH - len(right) - 1
    pad = " " * indent
    wrapped = textwrap.wrap(left, room, initial_indent=pad, subsequent_indent=pad + "  ")
    last = wrapped.pop()
    return [*wrapped, f"{last:<{room}} {right}"]


def render_receipt(order: Order, settings: Settings) -> str:
    """Return the receipt as text that fits a narrow till printer."""

    def money(cents: int) -> str:
        return format_money(cents, settings.currency_symbol)

    bill = order.bill
    output = [
        settings.shop_name.center(WIDTH).rstrip(),
        "=" * WIDTH,
        *_row(f"Order #{order.id}", f"{order.created_at:%Y-%m-%d %H:%M}"),
        *textwrap.wrap(f"Customer: {order.customer_name}", WIDTH, subsequent_indent="  "),
        "-" * WIDTH,
    ]
    for line in order.lines:
        output += _row(
            f"{line.quantity} x {line.item_name}", money(line.quantity * line.unit_price_cents)
        )
        for topping in line.toppings:
            output += _row(f"+ {topping.name}", money(line.quantity * topping.price_cents), 4)
    output += ["-" * WIDTH, *_row("Subtotal", money(bill.subtotal_cents))]
    if bill.discount_code:
        output += _row(f"Discount ({bill.discount_code})", money(-bill.discount_cents))
    output += _row(f"Tax ({format_percent(bill.tax_rate_points)})", money(bill.tax_cents))
    output += _row("TOTAL", money(bill.total_cents))
    output.append("-" * WIDTH)
    output += _row(f"Paid by {order.payment_method.value}", money(order.tendered_cents))
    if order.payment_method is PaymentMethod.CASH:
        output += _row("Change", money(order.change_cents))
    output.append("=" * WIDTH)
    if order.status is OrderStatus.VOID:
        output.append("*** VOID ***".center(WIDTH).rstrip())
        output += textwrap.wrap(f"Reason: {order.void_reason}", WIDTH)
    else:
        output.append("Thank you, enjoy your pizza!".center(WIDTH).rstrip())
    return "\n".join(output)
