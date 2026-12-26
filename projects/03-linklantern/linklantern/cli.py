"""Command line entry point: reads the arguments, runs the check and shows the result."""

import argparse
import asyncio
import sys
import time
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.text import Text

from linklantern import __version__
from linklantern.addresses import parse_start
from linklantern.crawler import Settings, crawl_site
from linklantern.demo_site import running_demo
from linklantern.errors import LinkLanternError
from linklantern.export import check_target, save
from linklantern.findings import build_report
from linklantern.models import Crawl, Report, Verdict
from linklantern.screen import progress_text, show_report

ALL_GOOD, FOUND_BROKEN, NOT_CHECKED = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="linklantern",
        description="Walks through a website and finds the links that do not work.",
        epilog="Exit code: 0 when no link is broken, 1 when some are, "
        "2 when the check could not be completed.",
    )
    parser.add_argument("--version", action="version", version=f"LinkLantern {__version__}")

    options = argparse.ArgumentParser(add_help=False)
    options.add_argument(
        "--report", type=Path, metavar="FILE", help="save the result as .html or .json"
    )
    options.add_argument("--all", action="store_true", help="show every place that uses an address")
    options.add_argument(
        "--internal-only", action="store_true", help="do not check links to other websites"
    )
    options.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="PATTERN",
        help="leave out addresses like '*/archive/*' (can be repeated)",
    )
    options.add_argument(
        "--max-pages",
        type=_positive(int),
        default=Settings.max_pages,
        metavar="N",
        help="search at most N pages for links (default: %(default)s)",
    )
    options.add_argument(
        "--at-once",
        type=_positive(int),
        default=Settings.at_once,
        metavar="N",
        help="send at most N requests at the same time (default: %(default)s)",
    )
    options.add_argument(
        "--timeout",
        type=_positive(float),
        default=Settings.timeout,
        metavar="SECONDS",
        help="how long to wait for one address (default: %(default)s)",
    )

    commands = parser.add_subparsers(dest="command", metavar="command")
    check = commands.add_parser("check", parents=[options], help="check a website")
    check.add_argument("address", help="where to start, for example https://example.com")
    commands.add_parser(
        "demo", parents=[options], help="check a small practice site on this computer"
    )
    return parser


def _positive(kind: type[int] | type[float]):
    def convert(text: str) -> int | float:
        number = kind(text)
        if not 0 < number < 1_000_000:
            raise ValueError
        return number

    convert.__name__ = "positive number"  # argparse shows this name in its error message
    return convert


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # Show "?" for letters the screen does not know, instead of crashing.
            stream.reconfigure(errors="replace")
    if args.command is None:
        parser.print_help()
        return ALL_GOOD
    try:
        if args.command == "demo":
            with running_demo() as address:
                return _check(address, args)
        return _check(parse_start(args.address), args)
    except LinkLanternError as error:
        Console(stderr=True).print(Text(f"Error: {error}", style="bold red"))
        return NOT_CHECKED


def _check(address: str, args: argparse.Namespace) -> int:
    if args.report:
        check_target(args.report)
    settings = Settings(
        max_pages=args.max_pages,
        at_once=args.at_once,
        timeout=args.timeout,
        internal_only=args.internal_only,
        ignore=tuple(args.ignore),
    )
    console = Console()
    report = _run(address, settings, console)
    show_report(console, report, args.all)
    if args.report:
        save(report, args.report)
        console.print(Text(f"Saved the report as {args.report}."))
    if not report.finished:
        return NOT_CHECKED
    return FOUND_BROKEN if report.with_verdict(Verdict.BROKEN) else ALL_GOOD


def _run(address: str, settings: Settings, console: Console) -> Report:
    crawl = Crawl(address)
    started, clock, finished = datetime.now(), time.perf_counter(), True
    with console.status(Text(f"Opening {address}")) as status:

        def show_progress(crawl: Crawl) -> None:
            status.update(Text(progress_text(crawl)))

        try:
            asyncio.run(crawl_site(crawl, settings, show_progress))
        except KeyboardInterrupt:  # Ctrl+C: show what was found so far
            finished = False
    return build_report(crawl, started, time.perf_counter() - clock, finished)
