"""Reads the CSV file and finds the columns that TillTale needs. Every value stays text."""

import re
import warnings
from collections.abc import Mapping
from pathlib import Path

import pandas as pd

from tilltale.errors import InputError

# Accepted headings for each column, compared without spaces, punctuation and capitals.
# When a file has several of them, the first one in the list wins.
HEADINGS = {
    "date": ("date", "orderdate", "saledate", "salesdate", "invoicedate", "transactiondate"),
    "product": ("product", "productname", "item", "itemname", "description"),
    "quantity": ("quantity", "qty", "quantityordered", "units", "unitssold"),
    "price": ("unitprice", "price", "priceeach", "itemprice"),
    "order": (
        "order",
        "orderid",
        "orderno",
        "ordernumber",
        "invoice",
        "invoiceid",
        "invoiceno",
        "invoicenumber",
        "transactionid",
    ),
}
REQUIRED = ("date", "product", "quantity", "price")


def read_file(path: Path) -> pd.DataFrame:
    """Load the file. The index of the result is the row number in a spreadsheet."""
    try:
        table = _parse(path, "utf-8-sig")
    except UnicodeDecodeError:
        # Excel on Windows saves "CSV" in this older encoding.
        try:
            table = _parse(path, "cp1252")
        except UnicodeDecodeError as error:
            raise InputError(f"{path} is not a text file. Save it as CSV first.") from error
    except OSError as error:
        raise InputError(f"Cannot read {path}: {error.strerror}.") from error
    table.index = table.index + 2  # row 1 holds the headings
    return table


def _parse(path: Path, encoding: str) -> pd.DataFrame:
    try:
        with warnings.catch_warnings():
            # Pandas only warns when it cuts off values that have no heading.
            warnings.simplefilter("error", pd.errors.ParserWarning)
            return pd.read_csv(
                path,
                encoding=encoding,
                dtype=str,
                keep_default_na=False,  # a product may really be called "NA" or "None"
                skip_blank_lines=False,  # keeps the row numbers correct
                index_col=False,
            ).fillna("")
    except pd.errors.EmptyDataError as error:
        raise InputError(f"{path} is empty.") from error
    except pd.errors.ParserError as error:
        raise InputError(f"{path} is not a valid CSV file: {str(error).strip()}.") from error
    except pd.errors.ParserWarning as error:
        raise InputError(
            f"The rows of {path} have more values than there are headings. "
            'A number like 1,250 needs quotes in a CSV file: "1,250".'
        ) from error


def find_columns(table: pd.DataFrame, chosen: Mapping[str, str]) -> dict[str, str]:
    """Return which heading holds what, such as ``{"date": "Order Date", ...}``.

    ``chosen`` has the headings that the user named, and they win over the known ones.
    """
    headings = {_simplify(heading): heading for heading in reversed(table.columns)}
    found = {}
    for field, known in HEADINGS.items():
        if field in chosen:
            if chosen[field] not in table.columns:
                raise InputError(f'There is no column "{chosen[field]}". {_list_headings(table)}')
            found[field] = chosen[field]
        else:
            matches = [headings[name] for name in known if name in headings]
            if matches:
                found[field] = matches[0]
    missing = [field for field in REQUIRED if field not in found]
    if missing:
        raise InputError(
            f"Cannot find a column for: {', '.join(missing)}. {_list_headings(table)} "
            f'Name it yourself, for example --column {missing[0]}="My heading".'
        )
    return found


def _simplify(heading: str) -> str:
    return re.sub(r"[\W_]", "", heading.casefold())


def _list_headings(table: pd.DataFrame) -> str:
    return f"The file has: {', '.join(table.columns)}."
