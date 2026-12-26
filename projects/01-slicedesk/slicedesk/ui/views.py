"""Builds the tables shown on screen. Nothing here asks questions or saves data."""

from collections.abc import Sequence

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from slicedesk.models import (
    Bill,
    Discount,
    DiscountKind,
    MenuItem,
    Order,
    OrderLine,
    OrderStatus,
    SalesReport,
)
from slicedesk.money import format_money, format_percent


def _table(title: str, *columns: str, numeric: tuple[str, ...] = ()) -> Table:
    table = Table(title=Text(title, style="bold"), title_justify="left")
    for column in columns:
        table.add_column(column, justify="right" if column in numeric else "left")
    return table


def _add(table: Table, *cells: object, style: str | None = None) -> None:
    """Add a row as plain text, so typed names are never read as formatting."""
    table.add_row(*(Text(str(cell)) for cell in cells), style=style)


def menu_table(items: Sequence[MenuItem], symbol: str, title: str = "Menu") -> Table:
    table = _table(title, "No.", "Item", "Type", "Price", "On sale", numeric=("No.", "Price"))
    for number, item in enumerate(items, start=1):
        _add(
            table,
            number,
            item.name,
            item.category.value,
            format_money(item.price_cents, symbol),
            "yes" if item.active else "no",
            style=None if item.active else "dim",
        )
    return table


def discount_table(discounts: Sequence[Discount], symbol: str) -> Table:
    table = _table(
        "Discount codes", "No.", "Code", "Takes off", "Minimum order", "Active", numeric=("No.",)
    )
    for number, discount in enumerate(discounts, start=1):
        _add(
            table,
            number,
            discount.code,
            format_percent(discount.value)
            if discount.kind is DiscountKind.PERCENT
            else format_money(discount.value, symbol),
            format_money(discount.min_subtotal_cents, symbol),
            "yes" if discount.active else "no",
            style=None if discount.active else "dim",
        )
    return table


def cart_table(lines: Sequence[OrderLine], bill: Bill, symbol: str) -> Table:
    table = _table(
        "Current order", "No.", "Item", "Qty", "Amount", numeric=("No.", "Qty", "Amount")
    )
    for number, line in enumerate(lines, start=1):
        extras = "".join(f"\n  + {topping.name}" for topping in line.toppings)
        _add(
            table,
            number,
            line.item_name + extras,
            line.quantity,
            format_money(line.total_cents, symbol),
        )
    table.add_section()
    _add(table, "", "Subtotal", "", format_money(bill.subtotal_cents, symbol))
    if bill.discount_code:
        _add(
            table,
            "",
            f"Discount {bill.discount_code}",
            "",
            format_money(-bill.discount_cents, symbol),
        )
    tax_label = f"Tax {format_percent(bill.tax_rate_points)}"
    _add(table, "", tax_label, "", format_money(bill.tax_cents, symbol))
    _add(table, "", "Total", "", format_money(bill.total_cents, symbol), style="bold")
    return table


def orders_table(orders: Sequence[Order], symbol: str) -> Table:
    table = _table(
        "Recent orders",
        "Order",
        "Time",
        "Customer",
        "Payment",
        "Total",
        "Status",
        numeric=("Order", "Total"),
    )
    for order in orders:
        _add(
            table,
            order.id,
            f"{order.created_at:%Y-%m-%d %H:%M}",
            order.customer_name,
            order.payment_method.value,
            format_money(order.bill.total_cents, symbol),
            order.status.value,
            style="dim" if order.status is OrderStatus.VOID else None,
        )
    return table


def report_view(report: SalesReport, symbol: str) -> RenderableType:
    """Combine all parts of the sales report into one block."""

    def money(cents: int) -> str:
        return format_money(cents, symbol)

    summary = _table(
        f"Sales from {report.start} to {report.end}", "Summary", "Value", numeric=("Value",)
    )
    _add(summary, "Paid orders", report.order_count)
    _add(summary, "Voided orders", report.void_count)
    _add(summary, "Sales before discounts", money(report.subtotal_cents))
    _add(summary, "Discounts given", money(-report.discount_cents))
    _add(summary, "Tax collected", money(report.tax_cents))
    _add(summary, "Total taken", money(report.total_cents), style="bold")
    _add(summary, "Average order", money(report.average_cents))
    for method, cents in report.by_payment.items():
        _add(summary, f"Taken by {method.value}", money(cents))
    if report.order_count == 0:
        return summary

    parts: list[RenderableType] = [summary]
    for title, sales in (
        ("Best sellers", report.top_items),
        ("Favourite toppings", report.top_toppings),
    ):
        if sales:
            table = _table(title, "Item", "Sold", "Sales", numeric=("Sold", "Sales"))
            for sale in sales:
                _add(table, sale.name, sale.quantity, money(sale.revenue_cents))
            parts += ["", table]

    days = _table("Day by day", "Day", "Orders", "Total", "", numeric=("Orders", "Total"))
    busiest = max(day.total_cents for day in report.by_day)
    for day in report.by_day:
        bar = "#" * round(20 * day.total_cents / busiest) if busiest else ""
        _add(days, f"{day.day:%a %Y-%m-%d}", day.order_count, money(day.total_cents), bar)
    parts += ["", days]
    return Group(*parts)
