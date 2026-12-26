"""Command line entry point: reads the arguments and starts the right feature."""

import argparse
import os
import sys
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from rich.console import Console

from slicedesk import __version__
from slicedesk.database import connect
from slicedesk.demo import load_demo_orders
from slicedesk.errors import SliceDeskError, ValidationError
from slicedesk.export import export_orders
from slicedesk.receipt import render_receipt
from slicedesk.repository import Repository
from slicedesk.shop import Shop
from slicedesk.ui import views
from slicedesk.ui.app import App
from slicedesk.ui.terminal import Terminal, parse_date


def default_database() -> Path:
    """Use $SLICEDESK_DB when set, otherwise a file in the user's home folder."""
    chosen = os.environ.get("SLICEDESK_DB")
    return Path(chosen) if chosen else Path.home() / ".slicedesk" / "slicedesk.db"


def _date_argument(text: str) -> date:
    try:
        return parse_date(text)
    except ValidationError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slicedesk",
        description="Order and billing system for a pizza shop. "
        "Run it without a command to open the interactive till.",
    )
    parser.add_argument("--version", action="version", version=f"SliceDesk {__version__}")
    parser.add_argument(
        "--db", type=Path, help="database file (default: ~/.slicedesk/slicedesk.db)"
    )
    commands = parser.add_subparsers(dest="command", metavar="command")

    commands.add_parser("menu", help="show the menu")
    commands.add_parser("demo", help="fill an empty database with sample orders")

    receipt = commands.add_parser("receipt", help="print the receipt of one order")
    receipt.add_argument("order_id", type=int)

    dates = argparse.ArgumentParser(add_help=False)
    dates.add_argument(
        "--from", dest="start", type=_date_argument, metavar="YYYY-MM-DD", help="first day"
    )
    dates.add_argument(
        "--to", dest="end", type=_date_argument, metavar="YYYY-MM-DD", help="last day"
    )
    commands.add_parser(
        "report", parents=[dates], help="show a sales report (default: the last 7 days)"
    )
    export = commands.add_parser(
        "export", parents=[dates], help="save orders to a CSV file (default: the last 7 days)"
    )
    export.add_argument("file", type=Path)
    return parser


def main(
    argv: Sequence[str] | None = None,
    read: Callable[[str], str] = input,
    now: Callable[[], datetime] = datetime.now,
) -> int:
    """Run SliceDesk and return its exit code: 0 for success, 1 for an error."""
    args = build_parser().parse_args(argv)
    terminal = Terminal(Console(), read)
    try:
        with closing(connect(args.db or default_database())) as connection:
            _run(args, Repository(connection), terminal, now)
    except SliceDeskError as error:
        Terminal(Console(stderr=True)).error(f"Error: {error}")
        return 1
    except (KeyboardInterrupt, EOFError):
        terminal.show("\nStopped. Saved orders are safe.")
    return 0


def _run(
    args: argparse.Namespace,
    repository: Repository,
    terminal: Terminal,
    now: Callable[[], datetime],
) -> None:
    shop = Shop(repository, now)
    symbol = shop.settings.currency_symbol
    if args.command is None:
        App(shop, terminal).run()
    elif args.command == "menu":
        terminal.show(views.menu_table(shop.menu(), symbol))
    elif args.command == "demo":
        terminal.success(f"Added {load_demo_orders(repository, now())} sample orders.")
    elif args.command == "receipt":
        # Plain print keeps the receipt clean when it is sent to a file or printer.
        print(render_receipt(shop.order(args.order_id), shop.settings))
    else:
        end = args.end or shop.today()
        start = args.start or end - timedelta(days=6)
        if args.command == "report":
            terminal.show(views.report_view(shop.sales_report(start, end), symbol))
        else:
            count = export_orders(shop.orders_between(start, end), args.file)
            terminal.success(f"Exported {count} orders to {args.file}.")


if __name__ == "__main__":
    sys.exit(main())
