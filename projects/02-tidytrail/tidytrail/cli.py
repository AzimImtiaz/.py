"""Command line entry point: reads the arguments and starts the right action."""

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from rich.console import Console

from tidytrail import __version__
from tidytrail.demo import create_demo
from tidytrail.errors import TidyTrailError
from tidytrail.scanner import open_folder
from tidytrail.ui.actions import Actions
from tidytrail.ui.menu import run_menu
from tidytrail.ui.terminal import Cancelled, Terminal


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tidytrail",
        description="Tidies messy folders by your rules, and can always undo it. "
        "Run it without a command for a guided menu.",
    )
    parser.add_argument("--version", action="version", version=f"TidyTrail {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="command")

    # Options that several commands share.
    folder = argparse.ArgumentParser(add_help=False)
    folder.add_argument("folder", help="the folder to work on")
    rules = argparse.ArgumentParser(add_help=False)
    rules.add_argument("--rules", type=Path, metavar="FILE", help="use this rules file")
    show_all = argparse.ArgumentParser(add_help=False)
    show_all.add_argument("--all", action="store_true", help="show every file in long lists")
    yes = argparse.ArgumentParser(add_help=False)
    yes.add_argument("--yes", action="store_true", help="do not ask for confirmation")

    commands.add_parser(
        "preview", parents=[folder, rules, show_all], help="show what tidying would do"
    )
    commands.add_parser(
        "tidy", parents=[folder, rules, show_all, yes], help="move files where the rules say"
    )
    duplicates = commands.add_parser(
        "duplicates", parents=[folder, rules, show_all, yes], help="find files with equal content"
    )
    duplicates.add_argument(
        "--set-aside", action="store_true", help="move the extra copies to a Duplicates folder"
    )
    undo = commands.add_parser(
        "undo", parents=[folder, show_all, yes], help="put the files of a run back"
    )
    undo.add_argument("--run", type=int, metavar="NUMBER", help="which run (default: the latest)")
    commands.add_parser("history", parents=[folder], help="list past runs")
    commands.add_parser("rules", parents=[folder, rules], help="show the rules for a folder")
    commands.add_parser("init", parents=[folder], help="create a rules file you can edit")
    demo = commands.add_parser("demo", help="create a messy folder to practise on")
    demo.add_argument("folder", type=Path, help="a new or empty folder")
    return parser


def main(
    argv: Sequence[str] | None = None,
    read: Callable[[str], str] = input,
    now: Callable[[], datetime] = datetime.now,
) -> int:
    """Run TidyTrail and return its exit code: 0 for success, 1 for a problem."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # Show "?" for letters the screen does not know, instead of crashing.
            stream.reconfigure(errors="replace")
    ui = Terminal(Console(), read)
    try:
        return 0 if _run(args, ui, now) else 1
    except TidyTrailError as error:
        Terminal(Console(stderr=True)).error(f"Error: {error}")
        return 1
    except Cancelled:
        ui.show("Cancelled. Nothing was moved.")
        return 0
    except (KeyboardInterrupt, EOFError):
        ui.show("\nStopped. Files that were already moved can be put back with undo.")
        return 1


def _run(args: argparse.Namespace, ui: Terminal, now: Callable[[], datetime]) -> bool:
    if args.command is None:
        run_menu(ui, now)
        return True
    if args.command == "demo":
        ui.success(f"Created {create_demo(args.folder)} practice files in {args.folder}.")
        return True
    actions = Actions(
        open_folder(args.folder),
        ui,
        now,
        rules_file=getattr(args, "rules", None),
        show_all=getattr(args, "all", False),
        assume_yes=getattr(args, "yes", False),
    )
    if args.command == "undo":
        return actions.undo(args.run)
    if args.command == "duplicates" and args.set_aside:
        return actions.set_duplicates_aside()
    simple_commands = {
        "preview": actions.preview,
        "tidy": actions.tidy,
        "duplicates": actions.show_duplicates,
        "history": actions.show_history,
        "rules": actions.show_rules,
        "init": actions.save_rules,
    }
    return simple_commands[args.command]()
