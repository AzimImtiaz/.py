import random
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd
import pytest

from tests.conftest import make_sales
from tilltale.analysis import analyse, count_for_share


def test_months_without_sales_are_zero_and_partial_months_are_marked():
    result = analyse(
        make_sales(
            ("2026-01-10", "Tea", 1, 100),
            ("2026-02-01", "Tea", 1, 200),
            ("2026-04-30", "Tea", 1, 400),
        )
    )
    assert result.period == "month"
    assert result.trend["cents"].tolist() == [100, 200, 0, 400]
    assert result.trend["complete"].tolist() == [False, True, True, True]


@pytest.mark.parametrize(
    ("last_day", "period"),
    [
        ("2020-01-01", "week"),
        ("2020-04-01", "week"),
        ("2020-04-02", "month"),
        ("2024-12-31", "month"),
        ("2026-01-01", "year"),
    ],
)
def test_period_follows_the_length_of_the_file(last_day, period):
    sales = make_sales(("2020-01-01", "Tea", 1, 100), (last_day, "Tea", 1, 100))
    assert analyse(sales).period == period


def test_last_28_days_are_compared_with_the_28_before():
    result = analyse(
        make_sales(
            ("2026-01-01", "Tea", 1, 9999),  # 59 days before the end, in neither period
            ("2026-01-05", "Tea", 1, 100),
            ("2026-02-01", "Mug", 1, 300),
            ("2026-02-02", "Tea", 1, 150),
            ("2026-03-01", "Cake", 1, 450),
        )
    )
    assert (result.recent.before_cents, result.recent.cents) == (400, 600)
    assert result.recent.growth == pytest.approx(0.5)
    assert result.recent.products["change"].to_dict() == {"Cake": 450, "Tea": 50, "Mug": -300}


def test_no_growth_without_earlier_revenue():
    sales = make_sales(("2026-01-01", "Tea", 1, 100), ("2026-06-01", "Tea", 1, 100))
    assert analyse(sales).recent.growth is None


def test_short_files_leave_out_comparisons():
    result = analyse(make_sales(("2026-01-01", "Tea", 1, 100)))
    assert result.recent is None
    assert result.weekdays is None
    assert result.orders is None


def test_weekday_average_counts_days_without_sales():
    # Monday 5 January to Sunday 18 January: two of each weekday.
    result = analyse(make_sales(("2026-01-05", "Tea", 1, 100), ("2026-01-18", "Tea", 1, 300)))
    assert result.weekdays.tolist() == [50, 0, 0, 0, 0, 0, 150]


def test_orders_ignore_returns_and_rows_without_a_number():
    sales = make_sales(
        ("2026-01-05", "Tea", 1, 100),
        ("2026-01-05", "Mug", 1, 500),
        ("2026-01-06", "Tea", 2, 200),
        ("2026-01-06", "Mug", -1, -500),
        ("2026-01-07", "Tea", 1, 100),
    )
    sales["order"] = ["A", "A", "B", "C", ""]
    result = analyse(sales)
    assert (result.orders.count, result.orders.average_cents) == (2, 400)
    assert (result.revenue_cents, result.returned_cents) == (400, 500)


@pytest.mark.parametrize(
    ("cents", "expected"), [([80, 10, 10], 1), ([50, 29, 21], 3), ([100, 20, -20], 1), ([-5], 0)]
)
def test_products_needed_for_80_percent(cents, expected):
    assert count_for_share(pd.Series(cents), 0.8) == expected


def test_only_returns_do_not_break_the_analysis():
    result = analyse(make_sales(("2026-01-05", "Tea", -1, -100)))
    assert result.revenue_cents == -100
    assert result.products_for_80_percent == 0


def test_random_sales_match_plain_python():
    """Calculate the same results with loops and dictionaries, and compare."""
    chance = random.Random(5)
    rows = [
        (
            (date(2025, 1, 1) + timedelta(days=chance.randrange(400))).isoformat(),
            chance.choice(["Tea", "Mug", "Cake", "Cola"]),
            quantity := chance.choice([-1, 1, 1, 2, 3]),
            quantity * chance.randrange(50, 2000),
        )
        for _ in range(2000)
    ]
    months, products, weekdays = defaultdict(int), defaultdict(int), defaultdict(int)
    for day, product, _, cents in rows:
        months[day[:7]] += cents
        products[product] += cents
        weekdays[date.fromisoformat(day).weekday()] += cents
    first, last = (date.fromisoformat(pick(rows)[0]) for pick in (min, max))
    calendar = [first + timedelta(days=n) for n in range((last - first).days + 1)]

    result = analyse(make_sales(*rows))
    assert {str(month): cents for month, cents in result.trend["cents"].items()} == months
    assert result.products["cents"].to_dict() == products
    assert result.weekdays.tolist() == pytest.approx(
        [weekdays[n] / sum(day.weekday() == n for day in calendar) for n in range(7)]
    )
