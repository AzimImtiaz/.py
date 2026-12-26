"""The only module that moves files. It never overwrites and never deletes one."""

import contextlib
import os
from datetime import datetime
from pathlib import Path

from tidytrail.history import History
from tidytrail.models import Outcome, Plan, Problem, Run
from tidytrail.planner import folder_obstacle


class _Refused(Exception):
    """A move that must not happen, with the reason."""


def carry_out(folder: Path, plan: Plan, history: History, now: datetime) -> Outcome:
    """Do every move in the plan. One file that fails does not stop the others."""
    outcome = Outcome()
    if not plan.moves:
        return outcome
    with history.new_run(plan.command, now) as log:
        for move in plan.moves:
            try:
                for created in _make_folders(folder, move.target.parent):
                    log.folder_created(created)
                log.moving(move)
                try:
                    _move(folder / move.source, folder / move.target)
                except (OSError, _Refused):
                    log.failed(move)
                    raise
            except (OSError, _Refused) as error:
                outcome.failed.append(Problem(move.source, _explain(error)))
            else:
                outcome.moved += 1
    return outcome


def undo(folder: Path, run: Run, history: History) -> Outcome:
    """Put the files of a run back, last one first."""
    outcome = Outcome()
    with history.continue_run(run) as log:
        for move in reversed(run.pending):
            now_at, came_from = folder / move.target, folder / move.source
            if not os.path.lexists(now_at):
                # Without a file at either end, somebody else moved or deleted it.
                if not os.path.lexists(came_from):
                    outcome.missing.append(move.target)
                log.undone(move)
                continue
            try:
                if obstacle := folder_obstacle(folder, move.target.parent):
                    raise _Refused(obstacle)
                _make_folders(folder, move.source.parent)
                _move(now_at, came_from)
            except (OSError, _Refused) as error:
                outcome.failed.append(Problem(move.target, _explain(error)))
            else:
                log.undone(move)
                outcome.moved += 1
    if not outcome.failed:
        for created in reversed(run.folders):
            # rmdir only removes empty folders, so nothing can be lost here.
            if folder_obstacle(folder, created) is None:
                with contextlib.suppress(OSError):
                    (folder / created).rmdir()
    return outcome


def _make_folders(folder: Path, inside: Path) -> list[Path]:
    """Create the missing folders on the way to ``inside`` and return them."""
    if obstacle := folder_obstacle(folder, inside):
        raise _Refused(obstacle)
    created = []
    for path in [*reversed(inside.parents), inside]:
        if not (folder / path).is_dir():
            (folder / path).mkdir()
            created.append(path)
    return created


def _move(source: Path, target: Path) -> None:
    """Move a file, and fail with FileExistsError if the target already exists.

    ``os.rename`` alone would silently replace the target on Linux and macOS.
    Giving the file a second name with ``os.link`` cannot replace anything, and
    removing the first name afterwards completes the move.
    """
    if source.is_symlink() or (source.exists() and not source.is_file()):
        raise _Refused("is no longer an ordinary file")
    if os.name == "nt":
        os.rename(source, target)  # Windows refuses to replace files by itself
        return
    try:
        os.link(source, target)
    except FileExistsError:
        raise
    except OSError:
        # Some disks, such as many USB sticks, do not support links.
        if os.path.lexists(target):
            raise FileExistsError(target) from None
        os.rename(source, target)
        return
    try:
        os.unlink(source)
    except OSError:
        os.unlink(target)  # take back the second name: the file stays where it was
        raise


def _explain(error: Exception) -> str:
    if isinstance(error, FileExistsError):
        return "another file already has that name"
    if isinstance(error, FileNotFoundError):
        return "is no longer there"
    if isinstance(error, PermissionError):
        return "is in use, or you may not move it"
    if isinstance(error, OSError):
        return error.strerror or str(error)
    return str(error)
