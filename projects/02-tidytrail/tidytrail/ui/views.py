"""Turns plans, duplicates, history and rules into something nice to look at."""

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from tidytrail.models import DuplicateGroup, Move, Plan, Problem, Rule, RuleBook, Run

SHORT_LIST = 10


def readable(path: Path) -> str:
    """Show a path with / and without invisible characters that could fool the reader."""
    return "".join(char if char.isprintable() else "?" for char in path.as_posix())


def count(number: int, thing: str) -> str:
    """``count(1, "file")`` is "1 file" and ``count(2, "file")`` is "2 files"."""
    return f"{number:,} {thing}{'' if number == 1 else 's'}"


def format_size(size: float) -> str:
    """Show a number of bytes in a readable unit, for example ``1500`` as "1.5 KB"."""
    if size < 1000:
        return count(int(size), "byte")
    for unit in ("KB", "MB", "GB"):
        size /= 1000
        if size < 999.95:
            return f"{size:.1f} {unit}"
    return f"{size / 1000:,.1f} TB"


def plan_view(plan: Plan, show_all: bool = False) -> RenderableType:
    """Show the planned moves as a tree with one branch per destination."""
    by_folder: dict[Path, list[Move]] = defaultdict(list)
    for move in plan.moves:
        by_folder[move.target.parent].append(move)

    parts: list[RenderableType] = []
    if by_folder:
        tree = Tree(Text(f"{count(len(plan.moves), 'file')} to move", style="bold"))
        for folder in sorted(by_folder):
            moves = by_folder[folder]
            size = format_size(sum(move.size for move in moves))
            label = Text(f"{readable(folder)}/", style="cyan")
            label.append(f"  {count(len(moves), 'file')}, {size}", style="dim")
            branch = tree.add(label)
            _add_short_list(branch, [_describe(move) for move in moves], show_all)
        parts.append(tree)
    else:
        parts.append(Text("Nothing to move."))
    if plan.skipped:
        parts.append(problems_view("Left alone", plan.skipped, show_all))
    return Group(*parts)


def problems_view(
    title: str, problems: Sequence[Problem], show_all: bool = False
) -> RenderableType:
    tree = Tree(Text(title, style="bold yellow"))
    lines = [f"{readable(problem.path)}: {problem.reason}" for problem in problems]
    _add_short_list(tree, lines, show_all)
    return tree


def duplicates_view(groups: Sequence[DuplicateGroup], show_all: bool = False) -> RenderableType:
    copies = sum(len(group.copies) for group in groups)
    wasted = sum(group.keep.size * len(group.copies) for group in groups)
    title = f"{count(copies, 'extra file')} using {format_size(wasted)}"
    tree = Tree(Text(title, style="bold"))
    shown = groups if show_all else groups[:SHORT_LIST]
    for group in shown:
        branch = tree.add(Text(f"keep  {readable(group.keep.path)}", style="green"))
        _add_short_list(branch, [f"extra {readable(copy.path)}" for copy in group.copies], show_all)
    if len(shown) < len(groups):
        tree.add(Text(f"... and {len(groups) - len(shown)} more groups", style="dim"))
    return tree


def history_table(runs: Sequence[Run]) -> Table:
    table = Table("Run", "When", "Command", "Files", "Status")
    table.columns[3].justify = "right"
    for run in runs:
        table.add_row(
            str(run.number),
            f"{run.started:%Y-%m-%d %H:%M}",
            Text(run.command),
            f"{run.total:,}",
            run.status,
        )
    return table


def rules_table(book: RuleBook) -> Table:
    table = Table("", "Rule", "Which files", "Go to")
    for number, rule in enumerate(book.rules, start=1):
        table.add_row(str(number), Text(rule.name), Text(_conditions(rule)), Text(rule.move_to))
    return table


def _conditions(rule: Rule) -> str:
    parts = []
    if rule.match:
        parts.append(f"named {' or '.join(rule.match)}")
    if rule.extensions:
        parts.append(f"type {', '.join(rule.extensions)}")
    if rule.larger_than_mb is not None:
        parts.append(f"larger than {rule.larger_than_mb:g} MB")
    if rule.older_than_days is not None:
        parts.append(f"older than {rule.older_than_days:g} days")
    return "; ".join(parts)


def _describe(move: Move) -> str:
    name = readable(Path(move.source.name))
    if move.target.name == move.source.name:
        return name
    return f"{name}, saved as {readable(Path(move.target.name))}"


def _add_short_list(tree: Tree, lines: list[str], show_all: bool) -> None:
    shown = lines if show_all else lines[:SHORT_LIST]
    for line in shown:
        tree.add(Text(line))
    if len(shown) < len(lines):
        tree.add(Text(f"... and {len(lines) - len(shown)} more", style="dim"))
