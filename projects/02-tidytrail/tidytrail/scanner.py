"""Looks at folders and lists the files in them. Nothing in here changes a file."""

import os
import stat
from datetime import datetime
from pathlib import Path

from tidytrail.errors import FolderError
from tidytrail.models import FoundFile, Problem, matches_any
from tidytrail.platforms import (
    ON_WINDOWS,
    is_hidden,
    is_shortcut,
    system_folder_around,
)
from tidytrail.rules import RULES_FILE

# Moving files out of a program's folder would break the program.
PROJECT_MARKERS = (".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod", "pyvenv.cfg")


def open_folder(text: str) -> Path:
    """Turn typed text into a folder that is safe to work in."""
    typed = text.strip()
    if len(typed) > 1 and typed[0] == typed[-1] and typed[0] in "\"'":
        typed = typed[1:-1]  # "Copy as path" on Windows adds quotes
    if ON_WINDOWS:
        typed = typed.rstrip('"')  # PowerShell adds one when a quoted path ends with a backslash
    if not typed:
        raise FolderError("Please type the path of a folder.")
    try:
        folder = Path(typed).expanduser().resolve()
        is_folder = folder.is_dir()
        home = Path.home().resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise FolderError(f"Cannot open '{typed}': {error}") from error
    if not is_folder:
        raise FolderError(f"There is no folder at {folder}.")
    if folder in (home, *home.parents, Path(folder.anchor)):
        raise FolderError(
            f"{folder} is too important to tidy as a whole. "
            "Choose a folder inside it, such as Downloads."
        )
    if system := system_folder_around(folder):
        raise FolderError(f"{folder} belongs to Windows or its programs ({system}).")
    if marker := project_marker(folder):
        raise FolderError(
            f"{folder} looks like a program's folder, because it contains {marker}. "
            "Moving its files could break it."
        )
    return folder


def project_marker(folder: Path) -> str | None:
    return next((name for name in PROJECT_MARKERS if (folder / name).exists()), None)


def files_in(folder: Path, ignore: tuple[str, ...]) -> tuple[list[FoundFile], list[Problem]]:
    """List the files directly in the folder. Subfolders are left out."""
    try:
        names = [entry.name for entry in os.scandir(folder)]
    except OSError as error:
        raise FolderError(f"Cannot read {folder}: {error.strerror}") from error
    return _inspect(folder, [Path(name) for name in names], ignore)


def files_below(
    folder: Path, ignore: tuple[str, ...], leave_out: str
) -> tuple[list[FoundFile], list[Problem]]:
    """List the files in the folder and all its subfolders, except ``leave_out``."""
    files: list[FoundFile] = []
    skipped: list[Problem] = []

    def unreadable(error: OSError) -> None:
        skipped.append(Problem(Path(error.filename).relative_to(folder), "cannot be opened"))

    for current, subfolders, names in os.walk(folder, onerror=unreadable):
        here = Path(current).relative_to(folder)
        # Changing this list in place tells os.walk which subfolders to visit.
        candidates, subfolders[:] = sorted(subfolders), []
        for name in candidates:
            try:
                info = (folder / here / name).lstat()
            except OSError:
                skipped.append(Problem(here / name, "cannot be opened"))
                continue
            if is_hidden(name, info) or here / name == Path(leave_out):
                continue
            if is_shortcut(info):
                skipped.append(Problem(here / name, "is a shortcut to something else"))
            elif marker := project_marker(folder / here / name):
                skipped.append(Problem(here / name, f"looks like a program's folder ({marker})"))
            else:
                subfolders.append(name)
        found, problems = _inspect(folder, [here / name for name in names], ignore)
        files += found
        skipped += problems
    return files, skipped


def _inspect(
    folder: Path, paths: list[Path], ignore: tuple[str, ...]
) -> tuple[list[FoundFile], list[Problem]]:
    files: list[FoundFile] = []
    skipped: list[Problem] = []
    for path in sorted(paths, key=lambda path: (path.name.lower(), path.name)):
        if path.name.startswith(".") or path == Path(RULES_FILE):
            continue
        try:
            # lstat describes a shortcut itself instead of the file it points to.
            info = (folder / path).lstat()
            modified = datetime.fromtimestamp(info.st_mtime)
        except (OSError, OverflowError, ValueError):
            skipped.append(Problem(path, "cannot be read"))
            continue
        if is_hidden(path.name, info):
            continue
        if is_shortcut(info):
            skipped.append(Problem(path, "is a shortcut to something else"))
        elif stat.S_ISREG(info.st_mode):
            if matches_any(path.name, ignore):
                skipped.append(Problem(path, "is on the ignore list"))
            else:
                files.append(FoundFile(path, info.st_size, modified))
    return files, skipped
