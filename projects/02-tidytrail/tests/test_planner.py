"""Scanning folders and planning moves. None of this may change the disk."""

from pathlib import Path

import pytest

from tidytrail.errors import FolderError
from tidytrail.planner import plan_tidy
from tidytrail.rules import load_rules, save_starter_rules
from tidytrail.scanner import open_folder

from .conftest import NOW, make_link, snapshot


def plan(folder: Path):
    result = plan_tidy(folder, load_rules(folder)[0], NOW)
    moves = {move.source.as_posix(): move.target.as_posix() for move in result.moves}
    return moves, {problem.path.as_posix(): problem.reason for problem in result.skipped}


def test_plan_covers_every_visible_file_and_changes_nothing(folder, add):
    for name in ("a.pdf", "b.xyz", "c.mkv.part", ".hidden.pdf", "sub/d.pdf"):
        add(name)
    save_starter_rules(folder)
    before = snapshot(folder)
    moves, skipped = plan(folder)
    assert moves == {"a.pdf": "Documents/a.pdf"}
    assert skipped == {
        "b.xyz": "fits no rule",
        "c.mkv.part": "is on the ignore list",
    }
    assert snapshot(folder) == before
    assert not (folder / "Documents").exists()


def test_taken_names_get_a_number(folder, add):
    add("a.pdf")
    add("Documents/a.pdf")
    add("Documents/a (2).pdf")
    assert plan(folder)[0] == {"a.pdf": "Documents/a (3).pdf"}


def test_two_files_never_share_a_target(folder, add):
    """A.txt and a.txt are the same file name on Windows and macOS."""
    (folder / "tidytrail.toml").write_text(
        '[[rules]]\nname = "All"\nmatch = ["*"]\nmove_to = "All"', encoding="utf-8"
    )
    add("A.txt")
    add("a.txt")
    targets = [target.casefold() for target in plan(folder)[0].values()]
    assert len(set(targets)) == len(targets)


def test_something_in_the_way_of_a_destination(folder, add, tmp_path):
    add("a.pdf")
    add("Documents")
    assert "in the way" in plan(folder)[1]["a.pdf"]
    (folder / "Documents").unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    make_link(folder / "Documents", outside)
    moves, skipped = plan(folder)
    assert not moves
    assert "shortcut" in skipped["a.pdf"]


def test_shortcuts_to_files_are_left_alone(folder, add):
    make_link(folder / "link.pdf", add("sub/real.pdf"))
    assert "shortcut" in plan(folder)[1]["link.pdf"]


def test_folders_that_must_not_be_tidied(folder, add, tmp_path):
    assert open_folder(f'"{folder}"') == folder.resolve()
    assert open_folder("~/Downloads") == folder.resolve()
    for text in ("", "~", "/", str(tmp_path), str(folder / "missing"), str(add("file.txt"))):
        with pytest.raises(FolderError):
            open_folder(text)
    add("package.json")
    with pytest.raises(FolderError, match="program's folder"):
        open_folder(str(folder))
