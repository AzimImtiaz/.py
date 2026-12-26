"""Helpers that write a small sales file and run parts of TillTale on it."""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from tilltale.cleaning import Cleaned, clean
from tilltale.reading import find_columns, read_file

TODAY = date(2026, 6, 30)


@pytest.fixture
def write(tmp_path: Path):
    """Return a function that saves rows as a CSV file."""

    def write_rows(*rows: str, heading: str = "date,product,quantity,price") -> Path:
        path = tmp_path / "sales.csv"
        path.write_text("\n".join([heading, *rows]) + "\n", encoding="utf-8")
        return path

    return write_rows


@pytest.fixture
def clean_rows(write):
    """Return a function that takes rows through reading and cleaning."""

    def run(*rows: str, heading: str = "date,product,quantity,price", **options) -> Cleaned:
        table = read_file(write(*rows, heading=heading))
        return clean(table, find_columns(table, {}), TODAY, **options)

    return run


def make_sales(*rows: tuple[str, str, int, int]) -> pd.DataFrame:
    """Clean sales from (day, product, quantity, cents)."""
    sales = pd.DataFrame(rows, columns=["date", "product", "quantity", "cents"])
    sales["date"] = pd.to_datetime(sales["date"])
    return sales
