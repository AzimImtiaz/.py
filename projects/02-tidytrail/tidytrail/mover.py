"""The only module that moves files. It never overwrites and never deletes one."""

import contextlib
import os
import stat
from datetime import datetime
from pathlib import Path

from tidytrail.history import History
from tidytrail.models import Outcome, Plan, Problem, Run
from tidytrail.planner import folder_obstacle
from tidytrail.platforms import ON_WINDOWS, is_shortcut, is_there

_TOO_LONG = "cannot be moved, because its new path is probably too long"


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
            try:
                if not is_there(now_at):
                    # Without a file at either end, somebody else moved or deleted it.
                    if not is_there(came_from):
                        outcome.missing.append(move.target)
                    log.undone(move)
                    continue
                if obstacle := folder_obstacle(folder, move.target.parent):
                    raise _Refused(obstacle)
                _make_folders(folder, move.source.parent)
                if _is_half_moved(now_at, came_from):
                    os.unlink(now_at)  # only the extra name goes, the file itself stays
                else:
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
            try:
                (folder / path).mkdir()
            except FileNotFoundError:
                # The folder above exists, so on Windows this means the path is too long.
                raise _Refused(_TOO_LONG) from None
            created.append(path)
    return created


def _move(source: Path, target: Path) -> None:
    """Move a file, and fail with FileExistsError if the target already exists.

    ``os.rename`` alone would silently replace the target on Linux and macOS.
    Giving the file a second name with ``os.link`` cannot replace anything, and
    removing the first name afterwards completes the move.
    """
    info = source.lstat()
    if is_shortcut(info) or not stat.S_ISREG(info.st_mode):
        raise _Refused("is no longer an ordinary file")
    if ON_WINDOWS:
        try:
            os.rename(source, target)  # Windows refuses to replace files by itself
        except FileNotFoundError:
            if is_there(source):
                raise _Refused(_TOO_LONG) from None
            raise
        return
    try:
        os.link(source, target)
    except FileExistsError:
        raise
    except OSError:
        # Some disks, such as many USB sticks, do not support links.
        if is_there(target):
            raise FileExistsError(target) from None
        os.rename(source, target)
        return
    try:
        os.unlink(source)
    except OSError:
        os.unlink(target)  # take back the second name: the file stays where it was
        raise


def _is_half_moved(now_at: Path, came_from: Path) -> bool:
    """True when ``_move`` was stopped after its first step.

    One file then has both names. It is not a copy: the two names share one content.
    """
    if ON_WINDOWS or not is_there(came_from):
        return False
    return os.path.samestat(now_at.lstat(), came_from.lstat())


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
