"""Drives the real program from start to finish with scripted keyboard input."""

import pytest

from slicedesk.cli import main
from slicedesk.models import Category
from slicedesk.receipt import WIDTH, render_receipt

from .conftest import NOW


@pytest.fixture
def run(tmp_path, capsys, monkeypatch):
    """Run SliceDesk and return (exit code, output, error output)."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("SLICEDESK_DB", str(tmp_path / "shop.db"))

    def _run(*args, keys=()):
        answers = iter(keys)

        def read(prompt):
            print(prompt, end="")
            try:
                return next(answers)
            except StopIteration:
                raise EOFError from None

        code = main(args, read=read, now=lambda: NOW)
        captured = capsys.readouterr()
        assert not list(answers), "the program stopped before using all the answers"
        return code, captured.out, captured.err

    return _run


# Main menu: 1 new order, 2 past orders, 3 report, 4 menu, 5 discounts, 6 settings, 7 quit
CARD_ORDER = ["1", "1", "1", "", "", "5", "Sam", "2", "y"]  # one small pizza


def test_cash_order_with_mistakes_and_a_discount(run):
    keys = [
        *["1", "9", "abc", "1"],  # two invalid choices, then "add a pizza"
        *["3", "1,7", "1 2", "2"],  # large, an unknown topping, then two valid ones
        *["4", "nope", "4", "welcome10"],  # wrong code, then a real one
        *["5", "[bold]Ann", "1", "10", "60"],  # too little cash, then enough
        "7",
    ]
    code, out, _ = run(keys=keys)
    assert code == 0
    assert "Please enter a whole number from 1 to 3." in out
    assert "There is no discount code 'nope'." in out
    assert "That is $42.92 short." in out
    assert "Customer: [bold]Ann" in out
    assert "Goodbye!" in out
    receipt = run("receipt", "1")[1]
    assert "Change                               $7.08" in receipt


def test_cancel_returns_to_the_order_and_keeps_it(run):
    out = run(keys=["1", "2", "3", "", "1", "cancel", "5", "", "2", "n", "6", "y", "7"])[1]
    assert "Went back. The order is unchanged." in out
    assert "Payment not taken." in out
    assert "There is no order number 1." in run("receipt", "1")[2]


def test_discount_is_dropped_when_the_order_becomes_too_small(run):
    keys = ["1", "1", "3", "", "", "1", "3", "", "", "4", "family5", "3", "2", "6", "y", "7"]
    out = run(keys=keys)[1]
    assert "Discount FAMILY5 applied." in out
    assert "The discount was removed." in out


def test_past_orders_screen(run, tmp_path):
    export = tmp_path / "out.csv"
    keys = [
        *CARD_ORDER,
        "2",
        *["1", "x", "#1"],  # receipt, after an invalid order number
        *["2", "1", "Burnt", "y"],
        *["2", "1", "Again", "y"],
        *["3", "bad", "", "", str(export)],
        *["4", "7"],
    ]
    code, out, _ = run(keys=keys)
    assert code == 0
    assert "Order 1 voided." in out
    assert "already been voided" in out
    assert "is not a valid date" in out
    assert "Burnt" in run("receipt", "1")[1]
    assert ",void," in export.read_text(encoding="utf-8-sig")


def test_management_screens(run):
    keys = [
        *["4", "1", "Hawaiian [new]", "1", "18.50"],
        *["2", "1", "16"],
        *["3", "2", "4"],
        *["5", "1", "lunch", "1", "15", "", "1", "night", "2", "3", "20", "2", "1", "3"],
        *["6", "Luigi's", "€", "abc", "7.5"],
        *["3", "", "", "7"],
    ]
    code, out, _ = run(keys=keys)
    assert code == 0
    assert "Small Pizza now costs $16.00." in out
    assert "Medium Pizza is off sale." in out
    assert "Added code LUNCH." in out
    assert "FAMILY5 is off." in out
    assert "Settings saved." in out
    assert "Luigi's" in out
    menu = run("menu")[1]
    assert "Hawaiian [new]" in menu
    assert "€18.50" in menu
    assert "Medium Pizza" not in menu


def test_commands(run, tmp_path):
    assert "sample orders" in run("demo")[1]
    code, _, err = run("demo")
    assert code == 1
    assert "without orders" in err
    out = run("report")[1]
    assert "Sales from 2026-03-04 to 2026-03-10" in out
    assert "Best sellers" in out
    assert "Exported" in run("export", str(tmp_path / "a.csv"), "--from", "2026-03-01")[1]
    assert "start date" in run("report", "--from", "2026-04-01")[2]


def test_closing_the_keyboard_input_exits_cleanly(run):
    code, out, _ = run(keys=[*CARD_ORDER, "1"])
    assert code == 0
    assert "Saved orders are safe." in out
    assert run("receipt", "1")[0] == 0


def test_bad_arguments(run, capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["report", "--from", "yesterday"])
    assert stopped.value.code == 2
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_receipt_never_exceeds_the_paper_width(shop, sell):
    shop.update_settings("S" * 40, "CHF", 825)
    shop.add_menu_item("W" * 30, Category.PIZZA, 99_999_999)
    order = sell("W" * 30, "Extra Cheese", quantity=100, cash=99_999_999_999, customer="N" * 40)
    for order_state in (order, shop.void_order(order.id, "R" * 100)):
        text = render_receipt(order_state, shop.settings)
        assert max(map(len, text.splitlines())) <= WIDTH
