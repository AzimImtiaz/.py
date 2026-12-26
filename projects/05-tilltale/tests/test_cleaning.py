from datetime import date

import pytest

from tilltale.errors import InputError


def dates_of(cleaned) -> list[date]:
    return [day.date() for day in cleaned.sales["date"]]


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        ("2026-02-31,Tea,1,2", "The date is not valid"),
        ("yesterday,Tea,1,2", "The date is not valid"),
        (",Tea,1,2", "The date is not valid"),
        ("2026-07-01,Tea,1,2", "The date is in the future"),
        ("2026-01-05, ,1,2", "The product is missing"),
        ("2026-01-05,Tea,two,2", "The quantity is not a number"),
        ("2026-01-05,Tea,$2,2", "The quantity is not a number"),
        ("2026-01-05,Tea,1,", "The price is not a number"),
        ('2026-01-05,Tea,1,"12,50"', "The price is not a number"),
        ("2026-01-05,Tea,1,1e3", "The price is not a number"),
        ("2026-01-05,Tea,1,nan", "The price is not a number"),
        ("2026-01-05,Tea,1,-2", "The price is below zero"),
        ("2026-01-05,Tea,999999999,999999999", "The amount is too large"),
        ("2026-01-05,Tea", "The quantity is not a number"),
    ],
)
def test_bad_row_is_set_aside_with_its_reason(clean_rows, row, reason):
    cleaned = clean_rows("2026-01-04,Tea,1,2", row)
    assert len(cleaned.sales) == 1
    assert cleaned.problems["reason"].to_dict() == {3: reason}


@pytest.mark.parametrize(
    ("quantity", "price", "cents"),
    [
        ("3", "0.10", 30),
        ("1", '"1,234.50"', 123450),
        ("2", "$4", 800),
        ("1", "Rs. 15", 1500),
        ("-1", "₹2.5", -250),
        ("0.5", "11.50", 575),
        ("1", "-$0.00", 0),
    ],
)
def test_numbers(clean_rows, quantity, price, cents):
    cleaned = clean_rows(f"2026-01-05,Tea,{quantity},{price}")
    assert cleaned.sales["cents"].tolist() == [cents]


def test_empty_rows_are_ignored(clean_rows):
    cleaned = clean_rows("2026-01-05,Tea,1,2", "", ",,,", "2026-01-06,Tea,1,2")
    assert len(cleaned.sales) == 2
    assert cleaned.problems.empty
    assert cleaned.repeats == 0


def test_one_clear_date_settles_the_order_for_the_whole_file(clean_rows):
    day_first = clean_rows("03/04/2026,Tea,1,2", "31/03/2026,Tea,1,2")
    assert dates_of(day_first) == [date(2026, 4, 3), date(2026, 3, 31)]
    month_first = clean_rows("3/4/26 08:46,Tea,1,2", "3/31/26 23:59,Tea,1,2")
    assert dates_of(month_first) == [date(2026, 3, 4), date(2026, 3, 31)]


def test_unclear_dates_need_an_answer(clean_rows):
    with pytest.raises(InputError, match="Nothing in the file settles it"):
        clean_rows("03/04/2026,Tea,1,2")
    with pytest.raises(InputError, match="mixes both orders"):
        clean_rows("31/03/2026,Tea,1,2", "03/31/2026,Tea,1,2")
    assert dates_of(clean_rows("03/04/2026,Tea,1,2", day_first=True)) == [date(2026, 4, 3)]
    assert dates_of(clean_rows("03/04/2026,Tea,1,2", day_first=False)) == [date(2026, 3, 4)]


def test_iso_dates_with_a_time_can_be_mixed_with_short_dates(clean_rows):
    cleaned = clean_rows("2026-03-01T09:30:00Z,Tea,1,2", "31.03.2026,Tea,1,2")
    assert dates_of(cleaned) == [date(2026, 3, 1), date(2026, 3, 31)]


def test_most_used_spelling_names_the_product(clean_rows):
    names = ["Iced  Tea", "iced tea", "Iced Tea ", "ICED TEA", "Cola"]
    cleaned = clean_rows(*(f"2026-01-05,{name},1,2" for name in names))
    assert cleaned.sales["product"].tolist() == ["Iced Tea"] * 4 + ["Cola"]


def test_repeated_rows_are_counted_unless_dropped(clean_rows):
    rows = ["2026-01-05,Tea,1,2"] * 3
    assert len(clean_rows(*rows).sales) == 3
    assert clean_rows(*rows).repeats == 2
    dropped = clean_rows(*rows, drop_repeats=True)
    assert len(dropped.sales) == 1
    assert dropped.repeats == 0
    assert dropped.problems.index.tolist() == [3, 4]


def test_currency_comes_from_the_prices(clean_rows):
    assert clean_rows("2026-01-05,Tea,1,2").currency == ""
    assert clean_rows("2026-01-05,Tea,1,£2", "2026-01-05,Tea,1,2").currency == "£"
    with pytest.raises(InputError, match=r"several currencies \(\$, €\)"):
        clean_rows("2026-01-05,Tea,1,$2", "2026-01-05,Tea,1,€2")


def test_file_without_usable_rows_is_explained(clean_rows):
    with pytest.raises(InputError, match="no sales"):
        clean_rows()
    with pytest.raises(InputError, match=r"row 2: The date is not valid .*'5 March'"):
        clean_rows("5 March,Tea,1,2")
