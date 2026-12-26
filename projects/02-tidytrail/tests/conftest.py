"""Shared helpers. Every test works in its own temporary folder."""

import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

from tidytrail.models import FoundFile

NOW = datetime(2026, 3, 10, 18, 30)


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder to tidy, inside a pretend home folder."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    # Temporary folders on Windows are inside the real one, which must not be tidied.
    for name in ("APPDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(home / "AppData" / "Local"))
    place = home / "Downloads"
    place.mkdir(parents=True)
    return place


@pytest.fixture
def add(folder: Path) -> Callable[..., Path]:
    """Create a file and return its full path."""

    def _add(name: str, content: str = "content", day: str = "2026-01-15") -> Path:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        moment = datetime.fromisoformat(f"{day}T12:00:00").timestamp()
        os.utime(path, (moment, moment))
        return path

    return _add


def make_link(link: Path, target: Path) -> None:
    """Create a symbolic link. Windows only allows it in developer mode or as administrator."""
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this account may not create symbolic links")


def snapshot(folder: Path) -> dict[str, str]:
    """Every visible file with its content, to prove that nothing was lost or changed."""
    return {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for path in folder.rglob("*")
        if path.is_file() and ".tidytrail" not in path.parts
    }


def found(name: str, size: int = 10, day: str = "2026-01-15") -> FoundFile:
    return FoundFile(Path(name), size, datetime.fromisoformat(f"{day}T12:00:00"))
