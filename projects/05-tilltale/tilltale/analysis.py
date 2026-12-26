"""Answers questions about clean sales. Knows nothing about files, charts or web pages.

Money is in whole cents, and "revenue" always means sales minus returns.
"""

from dataclasses import dataclass

import pandas as pd

RECENT_DAYS = 28  # four full weeks, so both periods have the same number of weekends
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class Orders:
    count: int
    average_cents: int  # before returns


@dataclass(frozen=True)
class Recent:
    """The last 28 days compared with the 28 days before."""

    cents: int
    before_cents: int
    products: pd.DataFrame  # index: product, columns: before, now, change

    @property
    def growth(self) -> float | None:
        if self.before_cents <= 0:
            return None
        return self.cents / self.before_cents - 1


@dataclass(frozen=True)
class Analysis:
    first_day: pd.Timestamp
    last_day: pd.Timestamp
    rows: int
    revenue_cents: int
    returned_cents: int
    orders: Orders | None  # None when the file has no order numbers
    recent: Recent | None  # None when the file covers less than 56 days
    period: str  # "week", "month" or "year"
    trend: pd.DataFrame  # index: period, columns: cents, complete
    products: pd.DataFrame  # index: product, columns: cents, quantity, share; best first
    products_for_80_percent: int
    weekdays: pd.Series | None  # average cents per day; None for less than two weeks


def analyse(sales: pd.DataFrame) -> Analysis:
    period, trend = revenue_over_time(sales)
    products = revenue_by_product(sales)
    return Analysis(
        first_day=sales["date"].min(),
        last_day=sales["date"].max(),
        rows=len(sales),
        revenue_cents=int(sales["cents"].sum()),
        returned_cents=-int(sales.loc[sales["cents"] < 0, "cents"].sum()),
        orders=summarise_orders(sales),
        recent=compare_recent(sales),
        period=period,
        trend=trend,
        products=products,
        products_for_80_percent=count_for_share(products["cents"], 0.8),
        weekdays=average_by_weekday(sales),
    )


def days_covered(sales: pd.DataFrame) -> int:
    return (sales["date"].max() - sales["date"].min()).days + 1


def revenue_over_time(sales: pd.DataFrame) -> tuple[str, pd.DataFrame]:
    days = days_covered(sales)
    if days <= 92:
        period, code = "week", "W"
    elif days <= 5 * 366:
        period, code = "month", "M"
    else:
        period, code = "year", "Y"
    cents = sales.groupby(sales["date"].dt.to_period(code))["cents"].sum()
    # Without this, a month without sales would be missing from the chart instead of zero.
    every_period = pd.period_range(cents.index.min(), cents.index.max(), freq=code)
    trend = cents.reindex(every_period, fill_value=0).to_frame()
    trend["complete"] = (every_period.start_time >= sales["date"].min()) & (
        every_period.end_time.normalize() <= sales["date"].max()
    )
    return period, trend


def revenue_by_product(sales: pd.DataFrame) -> pd.DataFrame:
    products = sales.groupby("product")[["cents", "quantity"]].sum()
    products = products.sort_values("cents", ascending=False, kind="stable")
    total = products["cents"].sum()
    products["share"] = products["cents"] / total if total > 0 else float("nan")
    return products


def count_for_share(cents: pd.Series, share: float) -> int:
    """How many of the best products are needed to reach this share of the revenue?"""
    total = cents.sum()
    if total <= 0:
        return 0
    return int((cents.cumsum() >= total * share).to_numpy().argmax()) + 1


def summarise_orders(sales: pd.DataFrame) -> Orders | None:
    if "order" not in sales:
        return None
    sold = sales[(sales["order"] != "") & (sales["quantity"] > 0)]
    if sold.empty:
        return None
    count = sold["order"].nunique()
    return Orders(count, round(sold["cents"].sum() / count))


def compare_recent(sales: pd.DataFrame) -> Recent | None:
    if days_covered(sales) < 2 * RECENT_DAYS:
        return None
    age = (sales["date"].max() - sales["date"]).dt.days  # 0 is the last day in the file
    products = pd.DataFrame(
        {
            "before": _by_product(sales[(age >= RECENT_DAYS) & (age < 2 * RECENT_DAYS)]),
            "now": _by_product(sales[age < RECENT_DAYS]),
        }
    )
    products = products.fillna(0).astype("int64")  # empty: sold in only one of the two periods
    products["change"] = products["now"] - products["before"]
    products = products.sort_values("change", ascending=False, kind="stable")
    return Recent(int(products["now"].sum()), int(products["before"].sum()), products)


def _by_product(sales: pd.DataFrame) -> pd.Series:
    return sales.groupby("product")["cents"].sum()


def average_by_weekday(sales: pd.DataFrame) -> pd.Series | None:
    """Average revenue per calendar day, so a Monday without sales lowers Monday's average."""
    if days_covered(sales) < 14:
        return None
    calendar = pd.date_range(sales["date"].min(), sales["date"].max())
    days = calendar.day_of_week.value_counts().sort_index()
    cents = sales.groupby(sales["date"].dt.day_of_week)["cents"].sum()
    average = cents.reindex(range(7), fill_value=0) / days
    return average.set_axis(WEEKDAYS)
