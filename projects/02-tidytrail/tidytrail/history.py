"""Remembers every move, so that it can be undone.

Each run gets one file in the hidden ``.tidytrail`` folder. It holds one line of
JSON per event, and a move is written down *before* it happens. If the computer
stops half way, the history still knows about every file that was moved.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

from tidytrail.errors import HistoryError
from tidytrail.models import Move, Run
from tidytrail.platforms import is_shortcut, is_there, stays_inside

HISTORY_FOLDER = ".tidytrail"


class RunLog:
    """Adds events to the history file of one run."""

    def __init__(self, file: TextIO) -> None:
        self._file = file

    def started(self, command: str, moment: datetime) -> None:
        self._write("started", command=command, at=moment.isoformat(timespec="seconds"))

    def folder_created(self, path: Path) -> None:
        self._write("folder", path=path.as_posix())

    def moving(self, move: Move) -> None:
        self._write("move", source=move.source.as_posix(), target=move.target.as_posix())

    def failed(self, move: Move) -> None:
        self._write("failed", target=move.target.as_posix())

    def undone(self, move: Move) -> None:
        self._write("undone", target=move.target.as_posix())

    def _write(self, event: str, **details: str) -> None:
        try:
            self._file.write(json.dumps({"event": event, **details}) + "\n")
            self._file.flush()
        except OSError as error:
            raise HistoryError(f"Stopped, because the history cannot be saved: {error}") from error


class History:
    """The past runs of one folder."""

    def __init__(self, folder: Path) -> None:
        self._place = folder / HISTORY_FOLDER

    @contextmanager
    def new_run(self, command: str, moment: datetime) -> Iterator[RunLog]:
        try:
            self._refuse_shortcut(self._place)
            self._place.mkdir(exist_ok=True)
            number = max(self._numbers(), default=0) + 1
            # Mode "x" fails if another TidyTrail window has just used this number.
            file = self._path(number).open("x", encoding="utf-8")
        except OSError as error:
            raise HistoryError(f"Nothing was moved. Cannot save the history: {error}") from error
        with file:
            log = RunLog(file)
            log.started(command, moment)
            yield log

    @contextmanager
    def continue_run(self, run: Run) -> Iterator[RunLog]:
        """Add to the file of an earlier run, to record that it is being undone."""
        path = self._path(run.number)
        try:
            # A crash can leave half a line at the end. Start on a fresh one.
            ends_cleanly = path.read_bytes().endswith(b"\n")
            file = path.open("a", encoding="utf-8")
        except OSError as error:
            raise HistoryError(f"Nothing was moved. Cannot save the history: {error}") from error
        with file:
            if not ends_cleanly:
                file.write("\n")
            yield RunLog(file)

    def runs(self) -> list[Run]:
        """All runs, oldest first."""
        try:
            self._refuse_shortcut(self._place)
            loaded = [self._load(number) for number in sorted(self._numbers())]
        except OSError as error:
            raise HistoryError(f"Cannot read the history: {error}") from error
        return [run for run in loaded if run is not None]

    def run_to_undo(self, number: int | None = None) -> Run:
        """The run with this number, or the latest one that can still be undone."""
        runs = self.runs()
        if number is not None:
            runs = [run for run in runs if run.number == number]
            if not runs:
                raise HistoryError(f"There is no run number {number}.")
        for run in reversed(runs):
            if run.pending:
                return run
        raise HistoryError("There is nothing to undo.")

    def _path(self, number: int) -> Path:
        return self._place / f"{number:04d}.jsonl"

    def _numbers(self) -> list[int]:
        if not self._place.is_dir():
            return []
        return [
            int(path.stem)
            for path in self._place.glob("*.jsonl")
            if path.stem.isascii() and path.stem.isdigit() and path == self._path(int(path.stem))
        ]

    @staticmethod
    def _refuse_shortcut(path: Path) -> None:
        if is_there(path) and is_shortcut(path.lstat()):
            raise HistoryError(f"{path} is a shortcut. The history must be a real file or folder.")

    def _load(self, number: int) -> Run | None:
        path = self._path(number)
        self._refuse_shortcut(path)
        run: Run | None = None
        pending: dict[str, Move] = {}  # keyed by target, in the order of the moves
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue  # half a line from a crash: that move never started
            try:
                kind = event["event"]
                if kind == "started":
                    run = Run(number, str(event["command"]), datetime.fromisoformat(event["at"]))
                elif run is None:
                    raise ValueError("the first line is missing")
                elif kind == "folder":
                    run.folders.append(_inside(event["path"]))
                elif kind == "move":
                    move = Move(_inside(event["source"]), _inside(event["target"]))
                    pending[event["target"]] = move
                    run.total += 1
                elif kind == "failed":
                    del pending[event["target"]]
                    run.total -= 1
                elif kind == "undone":
                    del pending[event["target"]]
            except (KeyError, TypeError, ValueError) as error:
                raise HistoryError(f"The history file {path} is damaged: {error!r}") from error
        if run is not None:
            run.pending = list(pending.values())
        return run


def _inside(text: Any) -> Path:
    """Accept only paths that stay inside the folder, in case the file was edited."""
    path = Path(text)
    if not stays_inside(path):
        raise ValueError(f"'{text}' is not a path inside the folder")
    return path
