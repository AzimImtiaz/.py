"""Command line entry point: reads the options and runs the steps in order."""

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from tilltale import __version__
from tilltale.analysis import Analysis, analyse
from tilltale.cleaning import Cleaned, clean
from tilltale.errors import TillTaleError
from tilltale.reading import HEADINGS, find_columns, read_file
from tilltale.report import build_report, check_target, save
from tilltale.wording import count_rows, format_money


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tilltale", description="Turns a CSV file of sales into a report with charts."
    )
    parser.add_argument("--version", action="version", version=f"TillTale {__version__}")
    parser.add_argument("file", type=Path, help="CSV file with one row for each product sold")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        metavar="FILE",
        help="where to save the report (default: NAME-report.html in the current folder)",
    )
    parser.add_argument(
        "--dates",
        choices=["day-first", "month-first"],
        help="how to read dates like 03/04/2026, if the file does not make it clear",
    )
    parser.add_argument(
        "--column",
        type=_column,
        action="append",
        default=[],
        metavar="NAME=HEADING",
        help=f'which column to use, for example date="Sold on". NAME is {", ".join(HEADINGS)}',
    )
    parser.add_argument(
        "--currency", metavar="SIGN", help="sign to show (default: the one in the prices, if any)"
    )
    parser.add_argument(
        "--drop-repeats",
        action="store_true",
        help="leave out rows that are exact copies of an earlier row",
    )
    return parser


def _column(text: str) -> tuple[str, str]:
    name, _, heading = text.partition("=")
    if name not in HEADINGS or not heading:
        raise argparse.ArgumentTypeError(
            f"{text!r} should look like NAME=HEADING, where NAME is one of {', '.join(HEADINGS)}"
        )
    return name, heading


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # Show "?" for letters the screen does not know, instead of crashing.
            stream.reconfigure(errors="replace")
    try:
        _run(args)
    except TillTaleError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def _run(args: argparse.Namespace) -> None:
    target = args.output or Path(f"{args.file.stem}-report.html")
    check_target(target)
    table = read_file(args.file)
    columns = find_columns(table, dict(args.column))
    day_first = None if args.dates is None else args.dates == "day-first"
    cleaned = clean(table, columns, date.today(), day_first, args.drop_repeats)
    analysis = analyse(cleaned.sales)
    currency = cleaned.currency if args.currency is None else args.currency
    save(build_report(args.file.name, analysis, cleaned, columns, currency), target)
    _print_summary(analysis, cleaned, currency)
    print(f"Saved the report as {target}. Open it in your browser.")


def _print_summary(analysis: Analysis, cleaned: Cleaned, currency: str) -> None:
    revenue = format_money(analysis.revenue_cents, currency)
    print(
        f"{revenue} revenue from {count_rows(analysis.rows)}, "
        f"{analysis.first_day:%Y-%m-%d} to {analysis.last_day:%Y-%m-%d}."
    )
    if len(cleaned.problems):
        print(f"Left out: {count_rows(len(cleaned.problems))}. The report lists the reasons.")
    if cleaned.repeats:
        print(f"Exact copies of earlier rows: {cleaned.repeats:,}. The report explains them.")
