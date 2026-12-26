"""Turns the text of the file into dates and numbers, and sets aside rows that make no sense.

No row disappears silently: each one ends up in ``Cleaned.sales`` or ``Cleaned.problems``.
Only completely empty rows are ignored.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

import pandas as pd

from tilltale.errors import InputError

_ISO_DATE = r"^(?P<year>[0-9]{4})-(?P<month>[0-9]{1,2})-(?P<day>[0-9]{1,2})(?:[ T].*)?$"
_SHORT_DATE = r"^([0-9]{1,2})[/.-]([0-9]{1,2})[/.-]([0-9]{4}|[0-9]{2})(?: .*)?$"
_CURRENCY = r"(US\$|Rs\.?|Tk\.?|[$€£¥₹৳])"
# 1250, 1,250 and 1250.00 are numbers. 12,50 is not, because it could mean 12.50.
_NUMBER = r"-?(?:[0-9]{1,9}|[0-9]{1,3}(?:,[0-9]{3}){1,2})(?:\.[0-9]+)?"
_MAX_AMOUNT = 1_000_000_000


@dataclass(frozen=True)
class Cleaned:
    sales: pd.DataFrame  # date, product, quantity, cents and, if the file has it, order
    problems: pd.DataFrame  # the original text of rows that are left out, and the reason
    repeats: int  # rows that are exact copies of an earlier row
    currency: str  # the sign found in the prices, or ""


def clean(
    table: pd.DataFrame,
    columns: Mapping[str, str],
    today: date,
    day_first: bool | None = None,
    drop_repeats: bool = False,
) -> Cleaned:
    table = table[(table != "").any(axis=1)]
    repeated = table.duplicated()
    text = pd.DataFrame({field: table[heading].str.strip() for field, heading in columns.items()})

    dates = _read_dates(text["date"], day_first)
    quantity = _read_numbers(text["quantity"])
    currency = _find_currency(text["price"])
    price = _read_numbers(text["price"].str.replace(_CURRENCY, "", regex=True).str.strip())
    amount = quantity * price

    reasons = pd.Series("", index=table.index)
    checks = [
        (dates.isna(), "The date is not valid"),
        (dates > pd.Timestamp(today), "The date is in the future"),
        (text["product"] == "", "The product is missing"),
        (quantity.isna(), "The quantity is not a number"),
        (price.isna(), "The price is not a number"),
        (price < 0, "The price is below zero"),
        (amount.abs() > _MAX_AMOUNT, "The amount is too large"),
    ]
    if drop_repeats:
        checks.append((repeated, "The row is a copy of an earlier row"))
    for wrong, reason in checks:
        reasons = reasons.mask(wrong & (reasons == ""), reason)  # the first reason counts

    good = reasons == ""
    if not good.any():
        raise InputError(_nothing_left(text, reasons))
    sales = pd.DataFrame(
        {
            "date": dates[good],
            "product": _unify_names(text.loc[good, "product"]),
            "quantity": quantity[good],
            "cents": (amount[good] * 100).round().astype("int64"),
        }
    )
    if "order" in text:
        sales["order"] = text.loc[good, "order"]
    return Cleaned(
        sales=sales,
        problems=text[~good].assign(reason=reasons[~good]),
        repeats=int(repeated[good].sum()),
        currency=currency,
    )


def _nothing_left(text: pd.DataFrame, reasons: pd.Series) -> str:
    if reasons.empty:
        return "The file has headings, but no sales."
    row = reasons.index[0]
    values = ", ".join(f"{field} '{value}'" for field, value in text.loc[row].items())
    return f"No row can be used. The first one is row {row}: {reasons[row]} ({values})."


def _read_dates(text: pd.Series, day_first: bool | None) -> pd.Series:
    """Read dates like 2026-03-31, 31/03/2026 and 3/31/26. A time after the date is ignored."""
    parts = text.str.extract(_ISO_DATE)
    short = text.str.extract(_SHORT_DATE).dropna()
    if not short.empty:
        if day_first is None:
            day_first = _detect_day_first(short)
        short.columns = ["day", "month", "year"] if day_first else ["month", "day", "year"]
        short["year"] = short["year"].where(short["year"].str.len() == 4, "20" + short["year"])
        parts = parts.fillna(short)
    # Impossible dates, such as 31 February, become empty instead of stopping the program.
    return pd.to_datetime(parts.astype("Float64").astype("float64"), errors="coerce")


def _detect_day_first(short: pd.DataFrame) -> bool:
    """Decide whether 03/04/2026 is 3 April or March 4, using dates like 31/03/2026."""
    first, second = short[0].astype(int), short[1].astype(int)
    day_first = ((first > 12) & (second <= 12)).any()
    month_first = ((second > 12) & (first <= 12)).any()
    if day_first == month_first:
        example = "/".join(short.iloc[0])
        problem = "The file mixes both orders" if day_first else "Nothing in the file settles it"
        raise InputError(
            f"Dates like {example} can be read in two ways. {problem}. "
            "Add --dates day-first or --dates month-first."
        )
    return bool(day_first)


def _read_numbers(text: pd.Series) -> pd.Series:
    valid = text.str.fullmatch(_NUMBER)
    return pd.to_numeric(text.where(valid).str.replace(",", "")).astype("float64")


def _find_currency(prices: pd.Series) -> str:
    signs = sorted(prices.str.extract(_CURRENCY, expand=False).dropna().unique())
    if len(signs) > 1:
        raise InputError(
            f"The prices use several currencies ({', '.join(signs)}), which cannot be added up. "
            "Make one file for each currency."
        )
    return signs[0] if signs else ""


def _unify_names(names: pd.Series) -> pd.Series:
    """Give "cola", "Cola " and "COLA" one name: the spelling that is used most."""
    names = names.str.replace(r"\s+", " ", regex=True)
    counts = (
        names.value_counts().sort_index(kind="stable").sort_values(ascending=False, kind="stable")
    )
    spellings = pd.Series(counts.index, index=counts.index.str.casefold())
    spellings = spellings[~spellings.index.duplicated()]  # keeps the most used one
    return names.str.casefold().map(spellings)
