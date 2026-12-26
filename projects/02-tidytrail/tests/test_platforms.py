"""Windows rules that can be checked on every system."""

import stat
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace

import pytest

from tidytrail import duplicates, scanner
from tidytrail.duplicates import find_duplicates
from tidytrail.errors import FolderError, RulesError
from tidytrail.platforms import (
    is_device_name,
    is_hidden,
    is_online_only,
    is_shortcut,
    stays_inside,
)
from tidytrail.rules import destination, parse_rules
from tidytrail.scanner import open_folder

from .conftest import found


@pytest.mark.parametrize(
    "text",
    ["C:notes.txt", "C:/notes.txt", "/notes.txt", "\\notes.txt", "..\\notes.txt", "a\\..\\..\\b",
     "//server/share/x", "notes.txt:hidden", ""],
)  # fmt: skip
def test_windows_paths_that_leave_the_folder(text):
    assert not stays_inside(PureWindowsPath(text))


def test_paths_that_stay_inside():
    assert stays_inside(PureWindowsPath("Pictures/2026/a.png"))
    # These are strange but ordinary file names on Linux and macOS.
    assert stays_inside(PurePosixPath("Documents/at 10:30 \\ draft.txt"))


def test_file_attributes():
    folder = stat.S_IFDIR
    assert is_hidden("a.txt", SimpleNamespace(st_file_attributes=0x2))
    assert is_hidden(".a.txt", SimpleNamespace())
    assert not is_hidden("a.txt", SimpleNamespace(st_file_attributes=0x20))
    assert is_online_only(SimpleNamespace(st_file_attributes=0x400000))
    assert not is_online_only(SimpleNamespace(st_file_attributes=0x20))
    assert is_shortcut(SimpleNamespace(st_mode=folder, st_reparse_tag=0xA0000003))
    assert not is_shortcut(SimpleNamespace(st_mode=folder, st_reparse_tag=0))


def test_device_names():
    assert all(map(is_device_name, ("CON", "nul", "Aux.txt", "com1", "LPT9")))
    assert not any(map(is_device_name, ("Contracts", "auxiliary", "com", "com10")))
    with pytest.raises(RulesError, match="Windows does not allow"):
        parse_rules('[[rules]]\nname = "x"\nmatch = ["*"]\nmove_to = "Work/con"')
    rule = parse_rules('[[rules]]\nname = "x"\nmatch = ["*"]\nmove_to = "{extension}"').rules[0]
    assert destination(rule, found("thesis.aux")) == Path("aux files")


def test_online_only_files_are_not_downloaded(folder, add, monkeypatch):
    add("a.txt")
    add("b.txt")
    monkeypatch.setattr(duplicates, "is_online_only", lambda info: True)
    monkeypatch.setattr(duplicates, "fingerprint", lambda path: pytest.fail("opened a file"))
    groups, skipped = find_duplicates(folder, ())
    assert not groups
    assert "only online" in skipped[0].reason


def test_program_folders_and_whole_drives_are_refused(folder, tmp_path, monkeypatch):
    programs = tmp_path / "Program Files"
    (programs / "App").mkdir(parents=True)
    monkeypatch.setenv("ProgramFiles", str(programs))
    for place in (programs, programs / "App"):
        with pytest.raises(FolderError, match="belongs to Windows"):
            open_folder(str(place))
    settings = folder.parent / "AppData" / "LocalLow"
    settings.mkdir(parents=True)
    with pytest.raises(FolderError, match="belongs to Windows"):
        open_folder(str(settings))
    with pytest.raises(FolderError, match="too important"):
        open_folder(folder.anchor)


def test_quote_left_behind_by_powershell(folder, monkeypatch):
    monkeypatch.setattr(scanner, "ON_WINDOWS", True)
    assert open_folder(f'{folder}"') == folder.resolve()
