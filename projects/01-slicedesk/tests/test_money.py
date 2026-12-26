import pytest

from slicedesk.errors import ValidationError
from slicedesk.money import format_money, format_percent, parse_money, parse_percent, percent_of


@pytest.mark.parametrize(
    ("text", "cents"),
    [("12", 1200), ("12.5", 1250), ("12.05", 1205), (" $3.99 ", 399), ("0", 0), ("0.07", 7)],
)
def test_parse_money(text, cents):
    assert parse_money(text) == cents


@pytest.mark.parametrize(
    "text", ["", "abc", "-5", "1.234", "1e3", "nan", "1,200", ".", "٣", "1000000.01", "9" * 40]
)
def test_parse_money_rejects_bad_input(text):
    with pytest.raises(ValidationError):
        parse_money(text)


@pytest.mark.parametrize(
    ("cents", "text"), [(0, "$0.00"), (5, "$0.05"), (123456, "$1,234.56"), (-250, "-$2.50")]
)
def test_format_money(cents, text):
    assert format_money(cents) == text


@pytest.mark.parametrize(
    ("text", "points", "shown"),
    [("8.25%", 825, "8.25%"), ("5", 500, "5%"), ("12.5", 1250, "12.5%"), ("100", 10000, "100%")],
)
def test_percent_round_trip(text, points, shown):
    assert parse_percent(text) == points
    assert format_percent(points) == shown


@pytest.mark.parametrize("text", ["100.01", "-1", "", "ten"])
def test_parse_percent_rejects_bad_input(text):
    with pytest.raises(ValidationError):
        parse_percent(text)


def test_percent_of_rounds_half_a_cent_up():
    assert percent_of(10, 500) == 1  # 0.5 cents
    assert percent_of(9, 500) == 0  # 0.45 cents
