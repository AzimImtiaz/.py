"""All SQL queries live here. The rest of the app never sees a database row."""

import sqlite3
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime

from slicedesk.database import storage_errors
from slicedesk.models import (
    Bill,
    Category,
    DaySales,
    Discount,
    DiscountKind,
    ItemSales,
    MenuItem,
    Order,
    OrderLine,
    OrderStatus,
    PaymentMethod,
    SalesReport,
    Settings,
    Topping,
)


class Repository:
    """Loads and saves SliceDesk data."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with storage_errors():
            return self._db.execute(sql, params).fetchall()

    def _one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with storage_errors():
            return self._db.execute(sql, params).fetchone()

    def _write(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with storage_errors(), self._db:
            return self._db.execute(sql, params)

    # --- Settings ---------------------------------------------------------

    def load_settings(self) -> Settings:
        stored = {row["key"]: row["value"] for row in self._all("SELECT key, value FROM settings")}
        defaults = Settings()
        return Settings(
            shop_name=stored.get("shop_name", defaults.shop_name),
            currency_symbol=stored.get("currency_symbol", defaults.currency_symbol),
            tax_rate_points=int(stored.get("tax_rate_points", defaults.tax_rate_points)),
        )

    def save_settings(self, settings: Settings) -> None:
        with storage_errors(), self._db:
            self._db.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                [(key, str(value)) for key, value in asdict(settings).items()],
            )

    # --- Menu -------------------------------------------------------------

    def menu_items(self) -> list[MenuItem]:
        rows = self._all(
            "SELECT * FROM menu_items ORDER BY CASE category WHEN 'pizza' THEN 1 "
            "WHEN 'topping' THEN 2 WHEN 'side' THEN 3 ELSE 4 END, id"
        )
        return [_to_menu_item(row) for row in rows]

    def menu_item(self, item_id: int) -> MenuItem | None:
        row = self._one("SELECT * FROM menu_items WHERE id = ?", (item_id,))
        return _to_menu_item(row) if row else None

    def menu_item_named(self, name: str) -> MenuItem | None:
        row = self._one("SELECT * FROM menu_items WHERE name = ?", (name,))
        return _to_menu_item(row) if row else None

    def add_menu_item(self, name: str, category: Category, price_cents: int) -> int:
        cursor = self._write(
            "INSERT INTO menu_items (name, category, price_cents) VALUES (?, ?, ?)",
            (name, category.value, price_cents),
        )
        return cursor.lastrowid

    def update_menu_item(self, item: MenuItem) -> None:
        self._write(
            "UPDATE menu_items SET price_cents = ?, active = ? WHERE id = ?",
            (item.price_cents, item.active, item.id),
        )

    # --- Discounts --------------------------------------------------------

    def discounts(self) -> list[Discount]:
        return [_to_discount(row) for row in self._all("SELECT * FROM discounts ORDER BY code")]

    def discount(self, code: str) -> Discount | None:
        row = self._one("SELECT * FROM discounts WHERE code = ?", (code,))
        return _to_discount(row) if row else None

    def add_discount(self, discount: Discount) -> None:
        self._write(
            "INSERT INTO discounts (code, kind, value, min_subtotal_cents, active) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                discount.code,
                discount.kind.value,
                discount.value,
                discount.min_subtotal_cents,
                discount.active,
            ),
        )

    def set_discount_active(self, code: str, active: bool) -> None:
        self._write("UPDATE discounts SET active = ? WHERE code = ?", (active, code))

    # --- Orders -----------------------------------------------------------

    def add_order(
        self,
        created_at: datetime,
        customer_name: str,
        lines: tuple[OrderLine, ...],
        bill: Bill,
        payment_method: PaymentMethod,
        tendered_cents: int,
    ) -> int:
        """Save an order with its lines and toppings: either all of it or none."""
        with storage_errors(), self._db:
            order_id = self._db.execute(
                "INSERT INTO orders (created_at, customer_name, subtotal_cents, discount_code, "
                "discount_cents, tax_rate_points, tax_cents, total_cents, payment_method, "
                "tendered_cents) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    created_at.isoformat(timespec="seconds"),
                    customer_name,
                    bill.subtotal_cents,
                    bill.discount_code,
                    bill.discount_cents,
                    bill.tax_rate_points,
                    bill.tax_cents,
                    bill.total_cents,
                    payment_method.value,
                    tendered_cents,
                ),
            ).lastrowid
            for line in lines:
                line_id = self._db.execute(
                    "INSERT INTO order_lines (order_id, item_name, category, unit_price_cents, "
                    "quantity) VALUES (?, ?, ?, ?, ?)",
                    (
                        order_id,
                        line.item_name,
                        line.category.value,
                        line.unit_price_cents,
                        line.quantity,
                    ),
                ).lastrowid
                self._db.executemany(
                    "INSERT INTO line_toppings (line_id, name, price_cents) VALUES (?, ?, ?)",
                    [(line_id, topping.name, topping.price_cents) for topping in line.toppings],
                )
        return order_id

    def order(self, order_id: int) -> Order | None:
        found = self._load_orders("WHERE id = ?", (order_id,))
        return found[0] if found else None

    def recent_orders(self, limit: int) -> list[Order]:
        return self._load_orders("ORDER BY id DESC LIMIT ?", (limit,))

    def orders_between(self, start: date, end: date) -> list[Order]:
        return self._load_orders(
            "WHERE created_at BETWEEN ? AND ? ORDER BY id", _day_bounds(start, end)
        )

    def has_orders(self) -> bool:
        return self._one("SELECT 1 FROM orders LIMIT 1") is not None

    def void_order(self, order_id: int, reason: str) -> None:
        self._write(
            "UPDATE orders SET status = 'void', void_reason = ? WHERE id = ?", (reason, order_id)
        )

    def _load_orders(self, clause: str, params: tuple) -> list[Order]:
        """Load whole orders in three queries, however many orders there are."""
        wanted = f"SELECT id FROM orders {clause}"
        toppings: dict[int, list[Topping]] = defaultdict(list)
        for row in self._all(
            "SELECT t.* FROM line_toppings t JOIN order_lines l ON l.id = t.line_id "
            f"WHERE l.order_id IN ({wanted}) ORDER BY t.rowid",
            params,
        ):
            toppings[row["line_id"]].append(Topping(row["name"], row["price_cents"]))
        lines: dict[int, list[OrderLine]] = defaultdict(list)
        for row in self._all(
            f"SELECT * FROM order_lines WHERE order_id IN ({wanted}) ORDER BY id", params
        ):
            lines[row["order_id"]].append(
                OrderLine(
                    item_name=row["item_name"],
                    category=Category(row["category"]),
                    unit_price_cents=row["unit_price_cents"],
                    quantity=row["quantity"],
                    toppings=tuple(toppings[row["id"]]),
                )
            )
        rows = self._all(f"SELECT * FROM orders {clause}", params)
        return [_to_order(row, tuple(lines[row["id"]])) for row in rows]

    # --- Reports ----------------------------------------------------------

    def sales_report(self, start: date, end: date, top: int) -> SalesReport:
        days = _day_bounds(start, end)
        in_range = "o.created_at BETWEEN ? AND ?"
        paid = f"o.status = 'paid' AND {in_range}"

        totals = self._one(
            "SELECT COUNT(*) AS orders, COALESCE(SUM(subtotal_cents), 0) AS subtotal, "
            "COALESCE(SUM(discount_cents), 0) AS discount, COALESCE(SUM(tax_cents), 0) AS tax, "
            f"COALESCE(SUM(total_cents), 0) AS total FROM orders o WHERE {paid}",
            days,
        )
        voids = self._one(
            f"SELECT COUNT(*) AS n FROM orders o WHERE o.status = 'void' AND {in_range}", days
        )
        payments = self._all(
            "SELECT payment_method, SUM(total_cents) AS total FROM orders o "
            f"WHERE {paid} GROUP BY payment_method",
            days,
        )
        items = self._all(
            "SELECT l.item_name AS name, SUM(l.quantity) AS quantity, "
            "SUM(l.quantity * (l.unit_price_cents + COALESCE((SELECT SUM(t.price_cents) "
            "FROM line_toppings t WHERE t.line_id = l.id), 0))) AS revenue "
            f"FROM order_lines l JOIN orders o ON o.id = l.order_id WHERE {paid} "
            "GROUP BY l.item_name ORDER BY quantity DESC, revenue DESC, name LIMIT ?",
            (*days, top),
        )
        toppings = self._all(
            "SELECT t.name AS name, SUM(l.quantity) AS quantity, "
            "SUM(l.quantity * t.price_cents) AS revenue FROM line_toppings t "
            "JOIN order_lines l ON l.id = t.line_id JOIN orders o ON o.id = l.order_id "
            f"WHERE {paid} GROUP BY t.name ORDER BY quantity DESC, revenue DESC, name LIMIT ?",
            (*days, top),
        )
        by_day = self._all(
            "SELECT date(o.created_at) AS day, COUNT(*) AS orders, SUM(total_cents) AS total "
            f"FROM orders o WHERE {paid} GROUP BY day ORDER BY day",
            days,
        )
        taken = {PaymentMethod(row["payment_method"]): row["total"] for row in payments}
        return SalesReport(
            start=start,
            end=end,
            order_count=totals["orders"],
            void_count=voids["n"],
            subtotal_cents=totals["subtotal"],
            discount_cents=totals["discount"],
            tax_cents=totals["tax"],
            total_cents=totals["total"],
            by_payment={method: taken.get(method, 0) for method in PaymentMethod},
            top_items=tuple(ItemSales(r["name"], r["quantity"], r["revenue"]) for r in items),
            top_toppings=tuple(ItemSales(r["name"], r["quantity"], r["revenue"]) for r in toppings),
            by_day=tuple(
                DaySales(date.fromisoformat(r["day"]), r["orders"], r["total"]) for r in by_day
            ),
        )


def _day_bounds(start: date, end: date) -> tuple[str, str]:
    """First and last second of a range of days, in the format orders are stored in."""
    return f"{start.isoformat()}T00:00:00", f"{end.isoformat()}T23:59:59"


def _to_menu_item(row: sqlite3.Row) -> MenuItem:
    return MenuItem(
        id=row["id"],
        name=row["name"],
        category=Category(row["category"]),
        price_cents=row["price_cents"],
        active=bool(row["active"]),
    )


def _to_discount(row: sqlite3.Row) -> Discount:
    return Discount(
        code=row["code"],
        kind=DiscountKind(row["kind"]),
        value=row["value"],
        min_subtotal_cents=row["min_subtotal_cents"],
        active=bool(row["active"]),
    )


def _to_order(row: sqlite3.Row, lines: tuple[OrderLine, ...]) -> Order:
    return Order(
        id=row["id"],
        created_at=datetime.fromisoformat(row["created_at"]),
        customer_name=row["customer_name"],
        lines=lines,
        bill=Bill(
            subtotal_cents=row["subtotal_cents"],
            discount_code=row["discount_code"],
            discount_cents=row["discount_cents"],
            tax_rate_points=row["tax_rate_points"],
            tax_cents=row["tax_cents"],
            total_cents=row["total_cents"],
        ),
        payment_method=PaymentMethod(row["payment_method"]),
        tendered_cents=row["tendered_cents"],
        status=OrderStatus(row["status"]),
        void_reason=row["void_reason"],
    )
