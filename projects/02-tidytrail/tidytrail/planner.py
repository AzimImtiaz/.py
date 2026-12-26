"""Decides what should move where. Plans are only made here, never carried out."""

import os
import stat
from datetime import datetime
from pathlib import Path

from tidytrail.duplicates import DUPLICATES_FOLDER
from tidytrail.models import DuplicateGroup, Move, Plan, Problem, RuleBook
from tidytrail.platforms import is_shortcut
from tidytrail.rules import destination
from tidytrail.scanner import files_in


def plan_tidy(folder: Path, book: RuleBook, now: datetime) -> Plan:
    """Match every file in the folder with a rule."""
    files, skipped = files_in(folder, book.ignore)
    wanted: list[Move] = []
    for file in files:
        rule = book.rule_for(file, now)
        if rule is None:
            skipped.append(Problem(file.path, "fits no rule"))
        else:
            target = destination(rule, file) / file.path.name
            wanted.append(Move(file.path, target, file.size))
    return _settle(folder, "tidy", wanted, skipped)


def plan_set_aside(folder: Path, groups: list[DuplicateGroup], skipped: list[Problem]) -> Plan:
    """Move extra copies to one folder, keeping the subfolders they came from."""
    wanted = [
        Move(copy.path, Path(DUPLICATES_FOLDER) / copy.path, copy.size)
        for group in groups
        for copy in group.copies
    ]
    return _settle(folder, "duplicates", wanted, list(skipped))


def folder_obstacle(folder: Path, inside: Path) -> str | None:
    """Explain why files cannot go to a subfolder, or return None when they can.

    A shortcut in the way is refused because it could lead out of the folder.
    """
    current = folder
    for part in inside.parts:
        current /= part
        name = current.relative_to(folder).as_posix()
        try:
            info = current.lstat()
        except FileNotFoundError:
            return None
        except OSError:
            return f"{name} cannot be opened"
        if is_shortcut(info):
            return f"{name} is a shortcut, not a real folder"
        if not stat.S_ISDIR(info.st_mode):
            return f"a file called {name} is in the way"
    return None


def _settle(folder: Path, command: str, wanted: list[Move], skipped: list[Problem]) -> Plan:
    """Give every move a free name and drop the ones that cannot work."""
    moves: list[Move] = []
    taken: set[str] = set()
    for move in wanted:
        if obstacle := folder_obstacle(folder, move.target.parent):
            skipped.append(Problem(move.source, obstacle))
            continue
        target = _free_name(folder, move.target, taken)
        # Windows and macOS treat A.txt and a.txt as the same file.
        taken.add(target.as_posix().casefold())
        moves.append(Move(move.source, target, move.size))
    return Plan(command, tuple(moves), tuple(skipped))


def _free_name(folder: Path, target: Path, taken: set[str]) -> Path:
    """Add (2), (3) and so on to the name until nothing else uses it."""
    candidate, number = target, 1
    while os.path.lexists(folder / candidate) or candidate.as_posix().casefold() in taken:
        number += 1
        candidate = target.with_name(f"{target.stem} ({number}){target.suffix}")
    return candidate
