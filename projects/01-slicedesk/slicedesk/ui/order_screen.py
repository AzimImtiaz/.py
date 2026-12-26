"""The screen for taking a new order, from first pizza to printed receipt."""

from slicedesk.errors import SliceDeskError, ValidationError
from slicedesk.models import (
    MAX_QUANTITY,
    Category,
    Discount,
    MenuItem,
    Order,
    OrderLine,
    PaymentMethod,
)
from slicedesk.money import format_money, parse_money
from slicedesk.receipt import render_receipt
from slicedesk.shop import Shop
from slicedesk.ui import views
from slicedesk.ui.terminal import Cancelled, Terminal


class OrderScreen:
    """Holds one order while it is being put together."""

    def __init__(self, shop: Shop, terminal: Terminal) -> None:
        self._shop = shop
        self._ui = terminal
        self._symbol = shop.settings.currency_symbol
        self._lines: list[OrderLine] = []
        self._discount: Discount | None = None

    def run(self) -> None:
        self._ui.heading("New order")
        self._ui.show("Type 'cancel' at any question to go back one step.")
        while True:
            self._show_cart()
            options = [("Add a pizza", self._add_pizza), ("Add a side or drink", self._add_extra)]
            if self._lines:
                options += [
                    ("Remove an item", self._remove_line),
                    ("Use a discount code", self._apply_discount),
                    ("Checkout", self._checkout),
                ]
            options.append(("Abandon this order", self._abandon))
            action = self._ui.choose("What next?", options)
            try:
                if action():
                    return
            except Cancelled:
                self._ui.show("Went back. The order is unchanged.")
            except SliceDeskError as error:
                self._ui.error(str(error))

    def _show_cart(self) -> None:
        self._ui.show()
        if not self._lines:
            self._ui.show("The order is empty.")
            return
        try:
            bill = self._shop.quote(self._lines, self._discount)
        except ValidationError as error:
            # Removing an item can drop the order below the code's minimum.
            self._ui.error(f"{error} The discount was removed.")
            self._discount = None
            bill = self._shop.quote(self._lines)
        self._ui.show(views.cart_table(self._lines, bill, self._symbol))

    # Each action returns True when the screen should close.

    def _add_pizza(self) -> bool:
        pizza = self._pick("Which pizza?", self._shop.menu(Category.PIZZA))
        toppings = self._shop.menu(Category.TOPPING)
        chosen: tuple[MenuItem, ...] = ()
        if toppings:
            self._ui.show("Toppings:")
            for number, topping in enumerate(toppings, start=1):
                self._ui.show(f"  {number}. {self._label(topping)}")
            numbers = self._ui.ask_numbers(
                "Toppings, for example 1,3 (Enter for none)", len(toppings)
            )
            chosen = tuple(toppings[number - 1] for number in numbers)
        self._lines.append(OrderLine.from_menu(pizza, self._ask_quantity(), chosen))
        return False

    def _add_extra(self) -> bool:
        item = self._pick("Which item?", self._shop.menu(Category.SIDE, Category.DRINK))
        self._lines.append(OrderLine.from_menu(item, self._ask_quantity()))
        return False

    def _remove_line(self) -> bool:
        number = self._ui.ask_number("Remove which number?", 1, len(self._lines))
        removed = self._lines.pop(number - 1)
        self._ui.success(f"Removed {removed.item_name}.")
        return False

    def _apply_discount(self) -> bool:
        discount = self._shop.find_discount(self._ui.ask_text("Discount code"))
        self._shop.quote(self._lines, discount)  # raises if the code does not apply
        self._discount = discount
        self._ui.success(f"Discount {discount.code} applied.")
        return False

    def _checkout(self) -> bool:
        total = self._shop.quote(self._lines, self._discount).total_cents
        name = self._ui.ask("Customer name (Enter to skip)")
        self._ui.show(f"Total to pay: {format_money(total, self._symbol)}")
        method = self._ui.choose(
            "How are they paying?",
            [("Cash", PaymentMethod.CASH), ("Card", PaymentMethod.CARD)],
        )
        tendered = None
        if method is PaymentMethod.CASH:
            tendered = self._ui.ask_until_valid(
                "Cash received", lambda answer: self._enough_cash(answer, total)
            )
        elif not self._ui.ask_yes_no("Has the card payment gone through?"):
            self._ui.show("Payment not taken. The order is unchanged.")
            return False
        order = self._shop.place_order(self._lines, method, tendered, name, self._discount)
        self._finish(order)
        return True

    def _abandon(self) -> bool:
        return not self._lines or self._ui.ask_yes_no("Throw this order away?")

    def _finish(self, order: Order) -> None:
        self._ui.show()
        self._ui.show(render_receipt(order, self._shop.settings))
        self._ui.show()
        self._ui.success(f"Order {order.id} saved.")

    # --- Helpers ----------------------------------------------------------

    def _enough_cash(self, answer: str, total: int) -> int:
        cents = parse_money(answer, self._symbol)
        if cents < total:
            short = format_money(total - cents, self._symbol)
            raise ValidationError(f"That is {short} short.")
        return cents

    def _ask_quantity(self) -> int:
        return self._ui.ask_number("How many? [1]", 1, MAX_QUANTITY, default=1)

    def _pick(self, question: str, items: list[MenuItem]) -> MenuItem:
        if not items:
            raise ValidationError("Nothing of that kind is on sale at the moment.")
        return self._ui.choose(question, [(self._label(item), item) for item in items])

    def _label(self, item: MenuItem) -> str:
        return f"{item.name} ({format_money(item.price_cents, self._symbol)})"
