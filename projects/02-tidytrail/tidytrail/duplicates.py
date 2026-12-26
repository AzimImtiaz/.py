"""Finds files with exactly the same content, whatever they are called."""

import hashlib
from collections import defaultdict
from pathlib import Path

from tidytrail.models import DuplicateGroup, FoundFile, Problem
from tidytrail.platforms import is_online_only
from tidytrail.scanner import files_below

DUPLICATES_FOLDER = "Duplicates"


def find_duplicates(
    folder: Path, ignore: tuple[str, ...]
) -> tuple[list[DuplicateGroup], list[Problem]]:
    """Group identical files, with the groups that waste the most space first."""
    files, skipped = files_below(folder, ignore, leave_out=DUPLICATES_FOLDER)

    # Files of different sizes cannot be equal, so most files are never opened.
    by_size: dict[int, list[FoundFile]] = defaultdict(list)
    for file in files:
        if file.size > 0:
            by_size[file.size].append(file)

    by_content: dict[tuple[int, str], list[FoundFile]] = defaultdict(list)
    for size, same_size in by_size.items():
        if len(same_size) < 2:
            continue
        for file in same_size:
            try:
                if is_online_only((folder / file.path).lstat()):
                    skipped.append(Problem(file.path, "is only online, not on this computer"))
                    continue
                by_content[size, fingerprint(folder / file.path)].append(file)
            except OSError:
                skipped.append(Problem(file.path, "cannot be read"))

    groups = []
    for same_content in by_content.values():
        if len(same_content) > 1:
            keep, *copies = sorted(same_content, key=_original_first)
            groups.append(DuplicateGroup(keep, tuple(copies)))
    groups.sort(key=lambda group: group.keep.size * len(group.copies), reverse=True)
    return groups, skipped


def fingerprint(path: Path) -> str:
    """Return the SHA-256 of a file. Equal content always gives an equal result."""
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _original_first(file: FoundFile) -> tuple:
    """The oldest file is probably the original. A shorter name breaks a tie."""
    return file.modified, len(file.path.name), file.path.as_posix()
