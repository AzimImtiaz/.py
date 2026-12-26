"""What the shop can do. Checks the rules, then asks the repository to save."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, datetime

from slicedesk.errors import NotFoundError, ValidationError
from slicedesk.models import (
    Bill,
    Category,
    Discount,
    DiscountKind,
    MenuItem,
    Order,
    OrderLine,
    OrderStatus,
    PaymentMethod,
    SalesReport,
    Settings,
)
from slicedesk.money import FULL_PERCENT, format_money
from slicedesk.pricing import calculate_bill
from slicedesk.repository import Repository

WALK_IN = "Walk-in"
MAX_ORDER_ID = 2**63 - 1  # the largest number SQLite can store


def _clean(text: str, label: str, max_length: int) -> str:
    """Trim text, collapse inner spaces, and check its length."""
    cleaned = " ".join(text.split())
    if not cleaned:
        raise ValidationError(f"{label} cannot be empty.")
    if len(cleaned) > max_length:
        raise ValidationError(f"{label} can be at most {max_length} characters.")
    if not cleaned.isprintable():
        raise ValidationError(f"{label} contains characters that cannot be printed.")
    return cleaned


class Shop:
    """The single entry point that the screens and commands talk to."""

    def __init__(self, repository: Repository, now: Callable[[], datetime] = datetime.now) -> None:
        self._repo = repository
        self._now = now

    @property
    def settings(self) -> Settings:
        return self._repo.load_settings()

    def update_settings(self, shop_name: str, currency_symbol: str, tax_rate_points: int) -> None:
        if not 0 <= tax_rate_points <= FULL_PERCENT:
            raise ValidationError("The tax rate must be between 0% and 100%.")
        if any(character.isdigit() for character in currency_symbol):
            raise ValidationError("The currency symbol cannot contain digits.")
        self._repo.save_settings(
            Settings(
                shop_name=_clean(shop_name, "The shop name", 40),
                currency_symbol=_clean(currency_symbol, "The currency symbol", 4),
                tax_rate_points=tax_rate_points,
            )
        )

    def today(self) -> date:
        return self._now().date()

    # --- Menu -------------------------------------------------------------

    def menu(self, *categories: Category, include_inactive: bool = False) -> list[MenuItem]:
        """List menu items, optionally limited to some categories."""
        return [
            item
            for item in self._repo.menu_items()
            if (include_inactive or item.active) and (not categories or item.category in categories)
        ]

    def add_menu_item(self, name: str, category: Category, price_cents: int) -> MenuItem:
        name = _clean(name, "The item name", 30)
        if price_cents < 0:
            raise ValidationError("A price cannot be negative.")
        if self._repo.menu_item_named(name):
            raise ValidationError(f"{name} is already on the menu.")
        return self._menu_item(self._repo.add_menu_item(name, category, price_cents))

    def change_price(self, item_id: int, price_cents: int) -> MenuItem:
        if price_cents < 0:
            raise ValidationError("A price cannot be negative.")
        item = replace(self._menu_item(item_id), price_cents=price_cents)
        self._repo.update_menu_item(item)
        return item

    def toggle_menu_item(self, item_id: int) -> MenuItem:
        """Take an item off sale, or put it back."""
        item = self._menu_item(item_id)
        item = replace(item, active=not item.active)
        self._repo.update_menu_item(item)
        return item

    def _menu_item(self, item_id: int) -> MenuItem:
        item = self._repo.menu_item(item_id)
        if item is None:
            raise NotFoundError(f"There is no menu item number {item_id}.")
        return item

    # --- Discounts --------------------------------------------------------

    def discounts(self) -> list[Discount]:
        return self._repo.discounts()

    def find_discount(self, code: str) -> Discount:
        discount = self._repo.discount(code.strip())
        if discount is None:
            raise NotFoundError(f"There is no discount code '{code.strip()}'.")
        return discount

    def add_discount(
        self, code: str, kind: DiscountKind, value: int, min_subtotal_cents: int = 0
    ) -> Discount:
        code = _clean(code, "The code", 20).upper()
        if not code.isalnum():
            raise ValidationError("A code can only contain letters and numbers.")
        if value <= 0:
            raise ValidationError("A discount must be more than zero.")
        if kind is DiscountKind.PERCENT and value > FULL_PERCENT:
            raise ValidationError("A discount cannot be more than 100%.")
        if min_subtotal_cents < 0:
            raise ValidationError("The minimum order cannot be negative.")
        if self._repo.discount(code):
            raise ValidationError(f"Discount code {code} already exists.")
        discount = Discount(code, kind, value, min_subtotal_cents)
        self._repo.add_discount(discount)
        return discount

    def toggle_discount(self, code: str) -> Discount:
        discount = self.find_discount(code)
        self._repo.set_discount_active(discount.code, not discount.active)
        return replace(discount, active=not discount.active)

    # --- Orders -----------------------------------------------------------

    def quote(self, lines: Sequence[OrderLine], discount: Discount | None = None) -> Bill:
        """Work out what an order would cost without saving anything."""
        settings = self.settings
        return calculate_bill(lines, settings.tax_rate_points, discount, settings.currency_symbol)

    def place_order(
        self,
        lines: Sequence[OrderLine],
        payment_method: PaymentMethod,
        tendered_cents: int | None = None,
        customer_name: str = "",
        discount: Discount | None = None,
    ) -> Order:
        """Take payment and save the order. ``tendered_cents`` is the cash handed over."""
        bill = self.quote(lines, discount)
        if payment_method is PaymentMethod.CARD:
            tendered_cents = bill.total_cents
        elif tendered_cents is None or tendered_cents < bill.total_cents:
            due = format_money(bill.total_cents, self.settings.currency_symbol)
            raise ValidationError(f"That is not enough cash. The total is {due}.")
        name = _clean(customer_name, "The customer name", 40) if customer_name.strip() else WALK_IN
        order_id = self._repo.add_order(
            self._now(), name, tuple(lines), bill, payment_method, tendered_cents
        )
        return self.order(order_id)

    def order(self, order_id: int) -> Order:
        order = self._repo.order(order_id) if 0 < order_id <= MAX_ORDER_ID else None
        if order is None:
            raise NotFoundError(f"There is no order number {order_id}.")
        return order

    def recent_orders(self, limit: int = 15) -> list[Order]:
        return self._repo.recent_orders(limit)

    def orders_between(self, start: date, end: date) -> list[Order]:
        _check_range(start, end)
        return self._repo.orders_between(start, end)

    def has_orders(self) -> bool:
        return self._repo.has_orders()

    def void_order(self, order_id: int, reason: str) -> Order:
        """Cancel a paid order. It stays on record but no longer counts as sales."""
        if self.order(order_id).status is OrderStatus.VOID:
            raise ValidationError(f"Order {order_id} has already been voided.")
        self._repo.void_order(order_id, _clean(reason, "The reason", 100))
        return self.order(order_id)

    # --- Reports ----------------------------------------------------------

    def sales_report(self, start: date, end: date, top: int = 5) -> SalesReport:
        _check_range(start, end)
        return self._repo.sales_report(start, end, top)


def _check_range(start: date, end: date) -> None:
    if start > end:
        raise ValidationError("The start date must not be after the end date.")
