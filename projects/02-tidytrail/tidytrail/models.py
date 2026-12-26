"""The data that the rest of the program passes around.

All paths in here are relative to the folder being tidied.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from fnmatch import fnmatchcase
from pathlib import Path


def matches_any(name: str, patterns: tuple[str, ...]) -> bool:
    """Compare a file name with patterns such as ``*.tmp``, ignoring upper and lower case."""
    return any(fnmatchcase(name.lower(), pattern.lower()) for pattern in patterns)


@dataclass(frozen=True)
class FoundFile:
    path: Path
    size: int
    modified: datetime

    @property
    def extension(self) -> str:
        """The part after the last dot, in lower case: ``"jpg"`` for ``Photo.JPG``."""
        return self.path.suffix.removeprefix(".").strip().lower()


@dataclass(frozen=True)
class Rule:
    """Says where some files belong. A file must meet every condition that is set."""

    name: str
    move_to: str
    extensions: tuple[str, ...] = ()
    match: tuple[str, ...] = ()
    larger_than_mb: float | None = None
    older_than_days: float | None = None

    def accepts(self, file: FoundFile, now: datetime) -> bool:
        if self.extensions and file.extension not in self.extensions:
            return False
        if self.match and not matches_any(file.path.name, self.match):
            return False
        if self.larger_than_mb is not None and file.size <= self.larger_than_mb * 1_000_000:
            return False
        return self.older_than_days is None or now - file.modified > timedelta(
            days=self.older_than_days
        )


@dataclass(frozen=True)
class RuleBook:
    rules: tuple[Rule, ...]
    ignore: tuple[str, ...] = ()

    def rule_for(self, file: FoundFile, now: datetime) -> Rule | None:
        """The first rule that accepts the file wins."""
        return next((rule for rule in self.rules if rule.accepts(file, now)), None)


@dataclass(frozen=True)
class Move:
    source: Path
    target: Path
    size: int = 0


@dataclass(frozen=True)
class Problem:
    """A file or folder that was left alone, and why."""

    path: Path
    reason: str


@dataclass(frozen=True)
class Plan:
    """Everything a run would do. Making a plan never changes anything on disk."""

    command: str
    moves: tuple[Move, ...] = ()
    skipped: tuple[Problem, ...] = ()


@dataclass(frozen=True)
class DuplicateGroup:
    """Files with exactly the same content: one to keep and its extra copies."""

    keep: FoundFile
    copies: tuple[FoundFile, ...]


@dataclass
class Outcome:
    """What really happened when a plan was carried out or undone."""

    moved: int = 0
    missing: list[Path] = field(default_factory=list)
    failed: list[Problem] = field(default_factory=list)


@dataclass
class Run:
    """One past run, as read back from its history file."""

    number: int
    command: str
    started: datetime
    total: int = 0
    pending: list[Move] = field(default_factory=list)  # moves that can still be undone
    folders: list[Path] = field(default_factory=list)  # folders the run created

    @property
    def status(self) -> str:
        if not self.pending:
            return "undone" if self.total else "nothing moved"
        return "can be undone" if len(self.pending) == self.total else "partly undone"
