"""Creates a messy practice folder, so that TidyTrail can be tried safely."""

import os
from datetime import datetime
from pathlib import Path

from tidytrail.errors import FolderError

# Name, date, content. Files with the same content are duplicates.
_FILES = [
    ("Screenshot 2026-03-02.png", "2026-03-02", "screenshot of a train ticket"),
    ("beach.jpg", "2025-07-14", "a sunny beach"),
    ("beach (1).jpg", "2025-07-20", "a sunny beach"),
    ("IMG_2041.HEIC", "2026-01-05", "a cat on a sofa"),
    ("birthday.mp4", "2025-11-08", "a birthday party"),
    ("lofi mix.mp3", "2025-09-01", "calm music"),
    ("invoice-0042.pdf", "2026-02-11", "invoice for a keyboard"),
    ("Rental contract.pdf", "2025-05-30", "rental contract"),
    ("notes.txt", "2026-03-01", "buy milk"),
    ("budget.xlsx", "2026-02-27", "monthly budget"),
    ("python-installer.exe", "2025-10-10", "an installer"),
    ("holiday-photos.zip", "2025-08-02", "many photos"),
    ("film.mkv.part", "2026-03-09", "half a film"),
    ("mystery.xyz", "2024-12-24", "nobody knows"),
    ("Documents/notes.txt", "2025-04-04", "older notes that must not be overwritten"),
    ("Old stuff/beach copy.jpg", "2025-12-01", "a sunny beach"),
]


def create_demo(folder: Path) -> int:
    """Fill a new or empty folder with practice files and return how many."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if any(folder.iterdir()):
            raise FolderError(f"{folder} is not empty. Choose a new folder for the demo.")
        for name, day, content in _FILES:
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8")
            moment = datetime.fromisoformat(f"{day}T12:00:00").timestamp()
            os.utime(path, (moment, moment))
    except OSError as error:
        raise FolderError(f"Cannot create the demo in {folder}: {error}") from error
    return len(_FILES)
