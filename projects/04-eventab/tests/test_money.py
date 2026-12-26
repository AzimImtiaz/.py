import pytest

from eventab.money import format_money, parse_money, plain_money


@pytest.mark.parametrize(
    ("text", "cents"),
    [("12.50", 1250), ("12.5", 1250), (" 7 ", 700), ("0.01", 1), ("1000000", 100_000_000)],
)
def test_amounts_are_read_as_cents(text, cents):
    assert parse_money(text) == cents


@pytest.mark.parametrize(
    "text",
    ["", "0", "0.00", "-5", "1,50", "1.234", "1e3", "abc", "nan", "1000000.01", "٣", "12.50\n1"],
)
def test_anything_else_is_refused(text):
    assert parse_money(text) is None


def test_amounts_are_shown_with_the_currency():
    assert format_money(123456789, "$") == "$1,234,567.89"
    assert format_money(5, "€") == "€0.05"
    assert format_money(1250, "kr") == "kr 12.50"


def test_plain_money_can_be_read_again():
    assert plain_money(123405) == "1234.05"
    assert parse_money(plain_money(123405)) == 123405
