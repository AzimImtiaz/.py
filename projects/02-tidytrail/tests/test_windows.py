"""Checks against the real Windows file system. Skipped everywhere else."""

import os
import stat
import subprocess
from pathlib import Path

import pytest

from tidytrail.duplicates import find_duplicates
from tidytrail.history import History
from tidytrail.models import Move, Plan
from tidytrail.mover import carry_out, undo
from tidytrail.planner import plan_tidy
from tidytrail.rules import load_rules

from .conftest import NOW, snapshot

pytestmark = pytest.mark.skipif(os.name != "nt", reason="needs Windows")


def tidy(folder: Path):
    return carry_out(folder, plan_tidy(folder, load_rules(folder)[0], NOW), History(folder), NOW)


def undo_latest(folder: Path):
    history = History(folder)
    return undo(folder, history.run_to_undo(), history)


def make_junction(link: Path, target: Path) -> None:
    subprocess.run(["cmd", "/c", "mklink", "/J", link, target], check=True, capture_output=True)


def test_rename_never_replaces_a_file(folder, add):
    add("a.pdf", "new")
    add("Documents/A.PDF", "old")  # the same name for Windows
    plan = Plan("tidy", (Move(Path("a.pdf"), Path("Documents/a.pdf")),))
    outcome = carry_out(folder, plan, History(folder), NOW)
    assert "already has that name" in outcome.failed[0].reason
    assert snapshot(folder) == {"a.pdf": "new", "Documents/A.PDF": "old"}


def test_names_that_differ_only_in_case_get_a_number(folder, add):
    add("REPORT.pdf", "new")
    add("Documents/report.pdf", "old")
    assert tidy(folder).moved == 1
    assert snapshot(folder)["Documents/REPORT (2).pdf"] == "new"


def test_a_file_that_is_open_is_left_alone(folder, add):
    add("a.pdf")
    add("b.pdf")
    with (folder / "a.pdf").open(encoding="utf-8"):
        outcome = tidy(folder)
    assert outcome.moved == 1
    assert "is in use" in outcome.failed[0].reason
    assert (folder / "a.pdf").exists()


def test_undo_waits_for_a_file_that_is_open(folder, add):
    add("a.pdf")
    tidy(folder)
    with (folder / "Documents/a.pdf").open(encoding="utf-8"):
        assert "is in use" in undo_latest(folder).failed[0].reason
    assert undo_latest(folder).moved == 1
    assert snapshot(folder) == {"a.pdf": "content"}


def test_read_only_files_stay_read_only(folder, add):
    add("a.pdf").chmod(stat.S_IREAD)
    try:
        assert tidy(folder).moved == 1
        assert not (folder / "Documents/a.pdf").stat().st_mode & stat.S_IWRITE
        assert undo_latest(folder).moved == 1
        assert not (folder / "a.pdf").stat().st_mode & stat.S_IWRITE
    finally:
        for path in folder.rglob("*.pdf"):
            path.chmod(stat.S_IWRITE)


def test_permissions_are_kept(folder, add):
    def permissions(path: Path) -> str:
        shown = subprocess.run(["icacls", path], check=True, capture_output=True, text=True)
        return shown.stdout.replace(str(path), "")

    path = add("a.pdf")
    subprocess.run(
        ["icacls", path, "/inheritance:d", "/grant", "*S-1-1-0:(R)"],
        check=True,
        capture_output=True,
    )
    before = permissions(path).split()
    tidy(folder)
    assert permissions(folder / "Documents/a.pdf").split() == before
    undo_latest(folder)
    assert permissions(path).split() == before


def test_hidden_files_and_folders_are_left_alone(folder, add):
    for path in (add("a.pdf"), add("secret/b.pdf").parent):
        subprocess.run(["attrib", "+h", path], check=True)
    add("c.pdf")
    assert find_duplicates(folder, ()) == ([], [])
    assert tidy(folder).moved == 1
    assert (folder / "a.pdf").exists()


def test_junctions_are_not_followed(folder, add, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "a.pdf").write_text("content", encoding="utf-8")
    make_junction(folder / "Documents", outside)
    add("a.pdf")
    groups, skipped = find_duplicates(folder, ())
    assert not groups
    assert "shortcut" in skipped[0].reason

    plan = Plan("tidy", (Move(Path("a.pdf"), Path("Documents/b.pdf")),))
    assert "shortcut" in carry_out(folder, plan, History(folder), NOW).failed[0].reason
    assert tidy(folder).moved == 0
    assert [path.name for path in outside.iterdir()] == ["a.pdf"]


def test_undo_does_not_remove_a_junction(folder, add, tmp_path):
    add("a.pdf")
    tidy(folder)
    outside = tmp_path / "outside"
    (folder / "Documents").rename(outside)
    make_junction(folder / "Documents", outside)
    assert "shortcut" in undo_latest(folder).failed[0].reason
    assert (outside / "a.pdf").exists()
    assert (folder / "Documents").exists()


def test_paths_that_are_too_long_keep_the_file(folder, add):
    name = "n" * 200 + ".pdf"
    try:
        add(name)
    except OSError:
        pytest.skip("the temporary folder itself is too deep")
    deep = "/".join(["d" * 60] * 4)
    plan = Plan("tidy", (Move(Path(name), Path(deep) / name),))
    outcome = carry_out(folder, plan, History(folder), NOW)
    # Windows can be set up to allow long paths, and then the move simply works.
    if outcome.failed:
        assert (folder / name).exists()
    else:
        assert undo_latest(folder).moved == 1
    assert snapshot(folder) == {name: "content"}


def test_emoji_and_accents_in_names(folder, add):
    names = ["Crème brûlée.pdf", "emoji 🍕.pdf", "বাংলা.pdf"]
    for name in names:
        add(name)
    assert tidy(folder).moved == 3
    assert undo_latest(folder).moved == 3
    assert sorted(snapshot(folder)) == sorted(names)
