"""The main menu and the management screens."""

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from slicedesk.errors import SliceDeskError, ValidationError
from slicedesk.export import export_orders
from slicedesk.models import Category, Discount, DiscountKind, MenuItem
from slicedesk.money import format_money, format_percent, parse_money, parse_percent
from slicedesk.receipt import render_receipt
from slicedesk.shop import MAX_ORDER_ID, Shop
from slicedesk.ui import views
from slicedesk.ui.order_screen import OrderScreen
from slicedesk.ui.terminal import Cancelled, Terminal

Action = Callable[[], None]


class App:
    """Shows menus and runs whatever the user picks until they quit."""

    def __init__(self, shop: Shop, terminal: Terminal) -> None:
        self._shop = shop
        self._ui = terminal

    @property
    def _symbol(self) -> str:
        return self._shop.settings.currency_symbol

    def run(self) -> None:
        self._menu_loop(
            lambda: self._shop.settings.shop_name,
            [
                ("New order", lambda: OrderScreen(self._shop, self._ui).run()),
                ("Past orders", self._orders_menu),
                ("Sales report", self._sales_report),
                ("Edit menu", self._items_menu),
                ("Discount codes", self._discounts_menu),
                ("Shop settings", self._edit_settings),
            ],
            leave="Quit",
        )
        self._ui.show("Goodbye!")

    def _menu_loop(
        self,
        title: Callable[[], str],
        options: list[tuple[str, Action]],
        leave: str = "Back",
        before: Action | None = None,
    ) -> None:
        """Show a menu again and again until the user chooses to leave."""
        choices: list[tuple[str, Action | None]] = [*options, (leave, None)]
        while True:
            self._ui.heading(title())
            if before:
                before()
            try:
                action = self._ui.choose("Choose", choices)
                if action is None:
                    return
                action()
            except Cancelled:
                self._ui.show("Cancelled.")
            except SliceDeskError as error:
                self._ui.error(str(error))

    # --- Past orders ------------------------------------------------------

    def _orders_menu(self) -> None:
        self._menu_loop(
            lambda: "Past orders",
            [
                ("Show a receipt", self._show_receipt),
                ("Void an order", self._void_order),
                ("Export orders to CSV", self._export),
            ],
            before=self._show_recent_orders,
        )

    def _show_recent_orders(self) -> None:
        orders = self._shop.recent_orders()
        self._ui.show(
            views.orders_table(orders, self._symbol) if orders else "There are no orders yet."
        )

    def _show_receipt(self) -> None:
        order = self._shop.order(self._ask_order_id())
        self._ui.show(render_receipt(order, self._shop.settings))

    def _void_order(self) -> None:
        order = self._shop.order(self._ask_order_id())
        total = format_money(order.bill.total_cents, self._symbol)
        reason = self._ui.ask_text("Reason")
        if self._ui.ask_yes_no(f"Void order {order.id} for {total}? This cannot be undone."):
            self._shop.void_order(order.id, reason)
            self._ui.success(f"Order {order.id} voided.")

    def _export(self) -> None:
        today = self._shop.today()
        start = self._ui.ask_date("From", today - timedelta(days=30))
        end = self._ui.ask_date("To", today)
        orders = self._shop.orders_between(start, end)
        path = Path(self._ui.ask("File name [orders.csv]") or "orders.csv").expanduser()
        count = export_orders(orders, path)
        self._ui.success(f"Exported {count} orders to {path.resolve()}.")

    def _ask_order_id(self) -> int:
        def convert(answer: str) -> int:
            digits = answer.removeprefix("#")
            if not (digits.isascii() and digits.isdigit() and len(digits) < len(str(MAX_ORDER_ID))):
                raise ValidationError("Please enter an order number, for example 12.")
            return int(digits)

        return self._ui.ask_until_valid("Order number", convert)

    # --- Reports ----------------------------------------------------------

    def _sales_report(self) -> None:
        today = self._shop.today()
        start = self._ui.ask_date("From", today - timedelta(days=6))
        end = self._ui.ask_date("To", today)
        self._ui.show(views.report_view(self._shop.sales_report(start, end), self._symbol))

    # --- Menu -------------------------------------------------------------

    def _items_menu(self) -> None:
        self._menu_loop(
            lambda: "Edit menu",
            [
                ("Add an item", self._add_item),
                ("Change a price", self._change_price),
                ("Take an item off sale, or put it back", self._toggle_item),
            ],
            before=lambda: self._ui.show(
                views.menu_table(self._shop.menu(include_inactive=True), self._symbol)
            ),
        )

    def _add_item(self) -> None:
        name = self._ui.ask_text("Item name")
        category = self._ui.choose(
            "Type", [(category.value.capitalize(), category) for category in Category]
        )
        item = self._shop.add_menu_item(name, category, self._ask_money("Price"))
        self._ui.success(f"Added {item.name}.")

    def _change_price(self) -> None:
        item = self._pick_item()
        item = self._shop.change_price(item.id, self._ask_money("New price"))
        self._ui.success(f"{item.name} now costs {format_money(item.price_cents, self._symbol)}.")

    def _toggle_item(self) -> None:
        item = self._shop.toggle_menu_item(self._pick_item().id)
        self._ui.success(f"{item.name} is {'on' if item.active else 'off'} sale.")

    def _pick_item(self) -> MenuItem:
        items = self._shop.menu(include_inactive=True)
        return items[self._ui.ask_number("Item number", 1, len(items)) - 1]

    # --- Discounts --------------------------------------------------------

    def _discounts_menu(self) -> None:
        self._menu_loop(
            lambda: "Discount codes",
            [
                ("Add a code", self._add_discount),
                ("Switch a code on or off", self._toggle_discount),
            ],
            before=lambda: self._ui.show(
                views.discount_table(self._shop.discounts(), self._symbol)
            ),
        )

    def _add_discount(self) -> None:
        code = self._ui.ask_text("New code, for example SUMMER20")
        kind = self._ui.choose(
            "Kind of discount",
            [
                ("Percentage off", DiscountKind.PERCENT),
                ("Fixed amount off", DiscountKind.FIXED),
            ],
        )
        if kind is DiscountKind.PERCENT:
            value = self._ui.ask_until_valid("Percentage", parse_percent)
        else:
            value = self._ask_money("Amount off")
        minimum = self._ask_money("Minimum order [0]", default=0)
        discount = self._shop.add_discount(code, kind, value, minimum)
        self._ui.success(f"Added code {discount.code}.")

    def _toggle_discount(self) -> None:
        discounts: list[Discount] = self._shop.discounts()
        number = self._ui.ask_number("Code number", 1, len(discounts))
        discount = self._shop.toggle_discount(discounts[number - 1].code)
        self._ui.success(f"{discount.code} is {'on' if discount.active else 'off'}.")

    # --- Settings ---------------------------------------------------------

    def _edit_settings(self) -> None:
        current = self._shop.settings
        self._ui.show("Press Enter to keep the current value.")
        name = self._ui.ask(f"Shop name [{current.shop_name}]") or current.shop_name
        symbol = (
            self._ui.ask(f"Currency symbol [{current.currency_symbol}]") or current.currency_symbol
        )
        tax = self._ui.ask_until_valid(
            f"Tax rate [{format_percent(current.tax_rate_points)}]",
            lambda answer: parse_percent(answer) if answer else current.tax_rate_points,
        )
        self._shop.update_settings(name, symbol, tax)
        self._ui.success("Settings saved.")

    def _ask_money(self, question: str, default: int | None = None) -> int:
        def convert(answer: str) -> int:
            if not answer and default is not None:
                return default
            return parse_money(answer, self._symbol)

        return self._ui.ask_until_valid(question, convert)
