"""Moving files, undoing it, and surviving everything that can go wrong."""

import errno
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tidytrail import mover
from tidytrail.demo import create_demo
from tidytrail.errors import HistoryError
from tidytrail.history import History
from tidytrail.models import Move, Plan
from tidytrail.mover import carry_out, undo
from tidytrail.planner import plan_tidy
from tidytrail.platforms import ON_WINDOWS
from tidytrail.rules import load_rules

from .conftest import NOW, make_link, snapshot

PROJECT = Path(__file__).parents[1]


@pytest.fixture
def history(folder):
    return History(folder)


@pytest.fixture
def tidy(folder, history):
    def _tidy():
        plan = plan_tidy(folder, load_rules(folder)[0], NOW)
        return carry_out(folder, plan, history, NOW)

    return _tidy


def only_move(source: str, target: str) -> Plan:
    return Plan("tidy", (Move(Path(source), Path(target)),))


def undo_latest(folder, history):
    return undo(folder, history.run_to_undo(), history)


def test_tidy_then_undo_restores_everything(folder, history, tidy):
    create_demo(folder)
    before = snapshot(folder)
    folders_before = {path for path in folder.rglob("*") if path.is_dir()}
    outcome = tidy()
    after = snapshot(folder)
    assert outcome.moved == 12
    assert not outcome.failed
    assert sorted(after.values()) == sorted(before.values())
    assert after["Documents/notes.txt"] == before["Documents/notes.txt"]
    assert after["Documents/notes (2).txt"] == before["notes.txt"]
    assert not tidy().moved  # a second run finds nothing to do

    assert undo_latest(folder, history).moved == 12
    assert snapshot(folder) == before
    folders_after = {path for path in folder.rglob("*") if path.is_dir()}
    assert folders_after - folders_before == {folder / ".tidytrail"}
    with pytest.raises(HistoryError, match="nothing to undo"):
        history.run_to_undo()


def test_modification_time_is_kept(folder, add, tidy):
    before = add("a.pdf").stat().st_mtime_ns
    tidy()
    assert (folder / "Documents/a.pdf").stat().st_mtime_ns == before


def test_a_file_that_appears_after_planning_is_not_overwritten(folder, add, history):
    add("a.pdf", "new")
    add("Documents/a.pdf", "old")
    before = snapshot(folder)
    outcome = carry_out(folder, only_move("a.pdf", "Documents/a.pdf"), history, NOW)
    assert "already has that name" in outcome.failed[0].reason
    assert snapshot(folder) == before
    assert history.runs()[0].status == "nothing moved"


def test_one_failure_does_not_stop_the_rest(folder, add, history):
    add("b.pdf")
    plan = Plan("tidy", tuple(Move(Path(n), Path("D") / n) for n in ("gone.pdf", "b.pdf")))
    outcome = carry_out(folder, plan, history, NOW)
    assert outcome.moved == 1
    assert outcome.failed[0].reason == "is no longer there"
    assert undo_latest(folder, history).moved == 1


def test_disks_without_links(folder, add, history, tidy, monkeypatch):
    def no_links(source, target):
        raise OSError(errno.EPERM, "Operation not permitted")

    monkeypatch.setattr(mover.os, "link", no_links)
    add("a.pdf", "new")
    assert tidy().moved == 1
    add("a.pdf", "newer")
    outcome = carry_out(folder, only_move("a.pdf", "Documents/a.pdf"), history, NOW)
    assert outcome.failed
    assert snapshot(folder) == {"a.pdf": "newer", "Documents/a.pdf": "new"}


@pytest.mark.skipif(os.name == "nt", reason="Windows does not use links to move files")
def test_a_file_that_cannot_leave_stays_complete(folder, add, tidy, monkeypatch):
    path = add("a.pdf")
    real_unlink = os.unlink

    def locked(target):
        if Path(target) == path:
            raise PermissionError(errno.EACCES, "Permission denied")
        real_unlink(target)

    monkeypatch.setattr(mover.os, "unlink", locked)
    assert "is in use" in tidy().failed[0].reason
    assert snapshot(folder) == {"a.pdf": "content"}


def test_shortcut_placed_after_planning_is_refused(folder, add, history, tmp_path):
    add("a.pdf")
    outside = tmp_path / "outside"
    outside.mkdir()
    make_link(folder / "Documents", outside)
    outcome = carry_out(folder, only_move("a.pdf", "Documents/a.pdf"), history, NOW)
    assert "shortcut" in outcome.failed[0].reason
    assert not list(outside.iterdir())


def test_undo_waits_when_the_old_name_is_in_use(folder, add, history, tidy):
    add("a.pdf", "first")
    add("b.pdf")
    tidy()
    add("a.pdf", "second")
    outcome = undo_latest(folder, history)
    assert outcome.moved == 1
    assert "already has that name" in outcome.failed[0].reason
    assert history.runs()[0].status == "partly undone"
    (folder / "a.pdf").unlink()
    assert undo_latest(folder, history).moved == 1
    assert snapshot(folder) == {"a.pdf": "first", "b.pdf": "content"}
    assert history.runs()[0].status == "undone"


def test_undo_reports_files_deleted_since(folder, add, history, tidy):
    add("a.pdf")
    tidy()
    (folder / "Documents/a.pdf").unlink()
    outcome = undo_latest(folder, history)
    assert outcome.missing == [Path("Documents/a.pdf")]
    assert history.runs()[0].status == "undone"


def test_undo_does_not_give_up_on_files_it_cannot_reach(folder, add, history, tidy, monkeypatch):
    """A drive that is briefly unavailable must not make undo forget the file."""
    add("a.pdf")
    tidy()

    def unavailable(path):
        raise PermissionError(errno.EACCES, "Permission denied")

    with monkeypatch.context() as patch:
        patch.setattr(mover, "is_there", unavailable)
        assert undo_latest(folder, history).failed
    assert undo_latest(folder, history).moved == 1


def test_undo_keeps_folders_with_new_files(folder, add, history, tidy):
    add("a.pdf")
    tidy()
    add("Documents/mine.txt")
    undo_latest(folder, history)
    assert snapshot(folder) == {"a.pdf": "content", "Documents/mine.txt": "content"}


def test_runs_can_be_undone_by_number(folder, add, history, tidy):
    for name in ("a.pdf", "b.mp3"):
        add(name)
        tidy()
    assert undo(folder, history.run_to_undo(1), history).moved == 1
    assert set(snapshot(folder)) == {"a.pdf", "Music/b.mp3"}
    assert history.run_to_undo().number == 2
    with pytest.raises(HistoryError, match="no run number 9"):
        history.run_to_undo(9)


def test_undo_after_a_crash(folder, add, history, tidy, monkeypatch):
    """The computer stops during the second move, and half a line is written."""
    add("a.pdf")
    add("b.pdf")
    step = "rename" if ON_WINDOWS else "link"
    really_move = getattr(os, step)

    def crash_on_b(source, target):
        if Path(source).name == "b.pdf":
            raise KeyboardInterrupt
        really_move(source, target)

    monkeypatch.setattr(mover.os, step, crash_on_b)
    with pytest.raises(KeyboardInterrupt):
        tidy()
    monkeypatch.undo()
    log = folder / ".tidytrail/0001.jsonl"
    with log.open("a", encoding="utf-8") as file:
        file.write('{"event": "mo')

    outcome = undo_latest(folder, history)
    assert (outcome.moved, outcome.missing, outcome.failed) == (1, [], [])
    assert snapshot(folder) == {"a.pdf": "content", "b.pdf": "content"}
    assert history.runs()[0].status == "undone"


@pytest.mark.skipif(ON_WINDOWS, reason="Windows moves a file in one step")
def test_undo_after_a_stop_between_the_two_steps_of_a_move(folder, add, history, tidy, monkeypatch):
    """The file has its new name already, and the old name is not removed yet."""
    add("a.pdf")

    def stop(path):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(mover.os, "unlink", stop)
        with pytest.raises(KeyboardInterrupt):
            tidy()
    assert snapshot(folder) == {"a.pdf": "content", "Documents/a.pdf": "content"}
    assert undo_latest(folder, history).moved == 1
    assert snapshot(folder) == {"a.pdf": "content"}
    assert history.runs()[0].status == "undone"


def test_undo_after_the_program_is_killed(folder, add, history):
    for number in range(1500):
        add(f"{number}.pdf", str(number))
    before = snapshot(folder)
    command = [sys.executable, "-m", "tidytrail", "tidy", str(folder), "--yes"]
    process = subprocess.Popen(command, cwd=PROJECT, stdout=subprocess.DEVNULL)
    documents = folder / "Documents"
    while process.poll() is None:
        if documents.is_dir() and len(os.listdir(documents)) > 100:
            process.kill()
            break
    process.wait()
    assert undo_latest(folder, history).moved > 100
    assert snapshot(folder) == before


@pytest.mark.parametrize("path", ["../escaped.txt", "/tmp/escaped.txt", "", 5])
def test_history_cannot_lead_out_of_the_folder(folder, history, path):
    place = folder / ".tidytrail"
    place.mkdir()
    events = [
        {"event": "started", "command": "tidy", "at": "2026-01-01T00:00:00"},
        {"event": "move", "source": path, "target": "a.txt"},
    ]
    (place / "0001.jsonl").write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
    with pytest.raises(HistoryError, match="damaged"):
        history.runs()


def test_nothing_moves_without_a_history(folder, add, tidy):
    add("a.pdf")
    add(".tidytrail", "a file where the history folder should be")
    with pytest.raises(HistoryError, match="Nothing was moved"):
        tidy()
    assert (folder / "a.pdf").exists()


@pytest.mark.skipif(os.name == "nt", reason="Windows does not allow these names")
def test_strange_file_names(folder, history, tidy):
    names = [b"line\nbreak.pdf", b"not-utf8-\xff.pdf", "emoji 🍕.pdf".encode()]
    try:
        for name in names:
            Path(os.fsdecode(os.fsencode(folder) + b"/" + name)).write_text("x")
    except OSError:
        pytest.skip("this disk does not allow these names")
    assert tidy().moved == 3
    assert undo_latest(folder, history).moved == 3
    assert set(names) <= set(os.listdir(os.fsencode(folder)))
