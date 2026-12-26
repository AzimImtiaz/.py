"""Writes orders to a CSV file that Excel or Google Sheets can open."""

import csv
from collections.abc import Iterable
from pathlib import Path

from slicedesk.errors import StorageError
from slicedesk.models import Order, OrderLine
from slicedesk.money import format_money

HEADER = [
    "order_id",
    "created_at",
    "customer",
    "status",
    "items",
    "subtotal",
    "discount_code",
    "discount",
    "tax",
    "total",
    "payment_method",
]


def _safe(text: str) -> str:
    """Stop a spreadsheet from running typed text such as ``=1+1`` as a formula."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@")) else text


def _describe(line: OrderLine) -> str:
    extras = f" ({', '.join(t.name for t in line.toppings)})" if line.toppings else ""
    return f"{line.quantity} x {line.item_name}{extras}"


def _amount(cents: int) -> str:
    return format_money(cents, symbol="").replace(",", "")


def export_orders(orders: Iterable[Order], path: Path) -> int:
    """Write the orders to a new file at ``path`` and return how many were written."""
    count = 0
    try:
        # Mode "x" refuses to overwrite a file that already exists.
        # "utf-8-sig" helps Excel show accented names correctly.
        with path.open("x", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(HEADER)
            for order in orders:
                writer.writerow(
                    [
                        order.id,
                        order.created_at.isoformat(sep=" "),
                        _safe(order.customer_name),
                        order.status.value,
                        "; ".join(_describe(line) for line in order.lines),
                        _amount(order.bill.subtotal_cents),
                        order.bill.discount_code or "",
                        _amount(order.bill.discount_cents),
                        _amount(order.bill.tax_cents),
                        _amount(order.bill.total_cents),
                        order.payment_method.value,
                    ]
                )
                count += 1
    except FileExistsError as error:
        raise StorageError(f"{path} already exists. Choose another file name.") from error
    except OSError as error:
        raise StorageError(f"Cannot write {path}: {error.strerror}") from error
    return count
