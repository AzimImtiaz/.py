"""The things SliceDesk works with, described as small immutable data classes."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from slicedesk.errors import ValidationError

MAX_QUANTITY = 100


class Category(StrEnum):
    """What kind of product a menu item is."""

    PIZZA = "pizza"
    TOPPING = "topping"
    SIDE = "side"
    DRINK = "drink"


class DiscountKind(StrEnum):
    PERCENT = "percent"
    FIXED = "fixed"


class PaymentMethod(StrEnum):
    CASH = "cash"
    CARD = "card"


class OrderStatus(StrEnum):
    PAID = "paid"
    VOID = "void"


@dataclass(frozen=True)
class MenuItem:
    id: int
    name: str
    category: Category
    price_cents: int
    active: bool = True


@dataclass(frozen=True)
class Topping:
    """A topping as it was sold, with the price at that moment."""

    name: str
    price_cents: int


@dataclass(frozen=True)
class OrderLine:
    """One row of an order.

    Names and prices are copied from the menu instead of linked to it, so a
    later price change never alters an old receipt.
    """

    item_name: str
    category: Category
    unit_price_cents: int
    quantity: int = 1
    toppings: tuple[Topping, ...] = ()

    def __post_init__(self) -> None:
        if not 1 <= self.quantity <= MAX_QUANTITY:
            raise ValidationError(f"Quantity must be between 1 and {MAX_QUANTITY}.")
        if self.category is Category.TOPPING:
            raise ValidationError("A topping cannot be sold without a pizza.")
        if self.toppings and self.category is not Category.PIZZA:
            raise ValidationError("Toppings can only be added to a pizza.")
        if len({topping.name for topping in self.toppings}) != len(self.toppings):
            raise ValidationError("The same topping was chosen twice.")

    @classmethod
    def from_menu(
        cls, item: MenuItem, quantity: int = 1, toppings: tuple[MenuItem, ...] = ()
    ) -> "OrderLine":
        """Build a line from menu items, checking that all of them are on sale."""
        for choice in (item, *toppings):
            if not choice.active:
                raise ValidationError(f"{choice.name} is not on sale at the moment.")
        for topping in toppings:
            if topping.category is not Category.TOPPING:
                raise ValidationError(f"{topping.name} is not a topping.")
        return cls(
            item_name=item.name,
            category=item.category,
            unit_price_cents=item.price_cents,
            quantity=quantity,
            toppings=tuple(Topping(t.name, t.price_cents) for t in toppings),
        )

    @property
    def total_cents(self) -> int:
        each = self.unit_price_cents + sum(topping.price_cents for topping in self.toppings)
        return each * self.quantity


@dataclass(frozen=True)
class Discount:
    """A discount code. ``value`` is basis points (percent) or cents (fixed)."""

    code: str
    kind: DiscountKind
    value: int
    min_subtotal_cents: int = 0
    active: bool = True


@dataclass(frozen=True)
class Bill:
    """The full breakdown of what a customer owes."""

    subtotal_cents: int
    discount_code: str | None
    discount_cents: int
    tax_rate_points: int
    tax_cents: int
    total_cents: int


@dataclass(frozen=True)
class Order:
    id: int
    created_at: datetime
    customer_name: str
    lines: tuple[OrderLine, ...]
    bill: Bill
    payment_method: PaymentMethod
    tendered_cents: int
    status: OrderStatus = OrderStatus.PAID
    void_reason: str | None = None

    @property
    def change_cents(self) -> int:
        return self.tendered_cents - self.bill.total_cents


@dataclass(frozen=True)
class Settings:
    shop_name: str = "SliceDesk Pizza"
    currency_symbol: str = "$"
    tax_rate_points: int = 500


@dataclass(frozen=True)
class ItemSales:
    name: str
    quantity: int
    revenue_cents: int


@dataclass(frozen=True)
class DaySales:
    day: date
    order_count: int
    total_cents: int


@dataclass(frozen=True)
class SalesReport:
    """Totals for a range of days. Voided orders are counted but earn nothing."""

    start: date
    end: date
    order_count: int
    void_count: int
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    total_cents: int
    by_payment: dict[PaymentMethod, int]
    top_items: tuple[ItemSales, ...]
    top_toppings: tuple[ItemSales, ...]
    by_day: tuple[DaySales, ...]

    @property
    def average_cents(self) -> int:
        """Average order value, rounded half up."""
        if self.order_count == 0:
            return 0
        return (2 * self.total_cents + self.order_count) // (2 * self.order_count)
