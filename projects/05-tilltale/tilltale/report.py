"""Builds the report: one HTML file that contains everything, including the charts."""

import base64
from collections.abc import Mapping
from pathlib import Path

import pandas as pd
from jinja2 import Environment, PackageLoader, StrictUndefined

from tilltale import charts
from tilltale.analysis import Analysis
from tilltale.cleaning import Cleaned
from tilltale.errors import ReportError
from tilltale.wording import count_rows, format_money

MARKER = "<!-- Made by TillTale -->"
TOP_PRODUCTS = 10
MOVERS = 3
PROBLEM_ROWS = 50


def check_target(path: Path) -> None:
    """Refuse to replace anything except an older report, before any work is done."""
    if not path.parent.is_dir():
        raise ReportError(f"There is no folder {path.parent}.")
    if not path.exists():
        return
    try:
        with path.open("rb") as file:
            is_report = file.read(len(MARKER)) == MARKER.encode()
    except OSError as error:
        raise ReportError(f"Cannot write {path}: {error.strerror}.") from error
    if not is_report:
        raise ReportError(f"{path} exists and is not a TillTale report. Choose another name.")


def save(html: str, path: Path) -> None:
    try:
        path.write_text(html, encoding="utf-8")
    except OSError as error:
        raise ReportError(f"Cannot write {path}: {error.strerror}.") from error


def build_report(
    title: str, analysis: Analysis, cleaned: Cleaned, columns: Mapping[str, str], currency: str
) -> str:
    environment = Environment(
        loader=PackageLoader("tilltale"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters["money"] = lambda cents: format_money(cents, currency)
    environment.filters["rows"] = count_rows
    environment.filters["percent"] = lambda share: f"{share:.1%}"
    environment.filters["quantity"] = lambda number: f"{number:,.2f}".rstrip("0").rstrip(".")

    top = analysis.products.head(TOP_PRODUCTS)
    weekdays = analysis.weekdays
    return environment.get_template("report.html").render(
        marker=MARKER,
        title=title,
        analysis=analysis,
        cleaned=cleaned,
        columns=columns,
        top=top,
        movers=pick_movers(analysis.recent.products) if analysis.recent else None,
        reasons=cleaned.problems["reason"].value_counts(),
        problem_rows=cleaned.problems.head(PROBLEM_ROWS),
        trend_chart=_as_image(charts.trend_chart(analysis.trend, analysis.period, currency)),
        product_chart=_as_image(charts.product_chart(top, currency)),
        weekday_chart=(
            None if weekdays is None else _as_image(charts.weekday_chart(weekdays, currency))
        ),
    )


def pick_movers(products: pd.DataFrame) -> pd.DataFrame:
    """The products that gained most and those that lost most, from best to worst."""
    gained = products[products["change"] > 0].head(MOVERS)
    lost = products[products["change"] < 0].tail(MOVERS)
    return pd.concat([gained, lost])


def _as_image(svg: str) -> str:
    """Put the SVG inside an address, so the report needs no other files."""
    return f"data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}"
