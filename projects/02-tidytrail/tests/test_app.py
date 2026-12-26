"""Drives the real program from start to finish with scripted keyboard input."""

from pathlib import Path

import pytest

from tidytrail.cli import main
from tidytrail.ui.views import format_size, readable

from .conftest import NOW, snapshot


@pytest.fixture
def run(folder, capsys, monkeypatch):
    """Run TidyTrail and return (exit code, output, error output)."""
    monkeypatch.setenv("COLUMNS", "160")

    def _run(*args, keys=()):
        answers = iter(keys)

        def read(prompt):
            print(prompt, end="")
            try:
                return next(answers)
            except StopIteration:
                raise EOFError from None

        code = main([str(arg) for arg in args], read=read, now=lambda: NOW)
        captured = capsys.readouterr()
        assert not list(answers), "the program stopped before using all the answers"
        return code, captured.out, captured.err

    return _run


def test_commands(run, folder):
    assert "Created 16 practice files" in run("demo", folder)[1]
    before = snapshot(folder)
    out = run("preview", folder)[1]
    assert "12 files to move" in out
    assert "notes.txt, saved as notes (2).txt" in out
    assert "mystery.xyz: fits no rule" in out
    assert "2 extra files" in run("duplicates", folder)[1]
    assert "Nothing has been moved here yet." in run("history", folder)[1]
    assert snapshot(folder) == before

    assert "Moved 2 of 2 files" in run("duplicates", folder, "--set-aside", "--yes")[1]
    assert (folder / "Duplicates/Old stuff/beach copy.jpg").exists()
    assert "There are no duplicate files." in run("duplicates", folder, "--set-aside")[1]
    assert "Moved 11 of 11 files" in run("tidy", folder, keys=["maybe", "y"])[1]
    assert "can be undone" in run("history", folder)[1]
    assert "Put back 11 files" in run("undo", folder, keys=["y"])[1]
    assert "Put back 2 files" in run("undo", folder, "--run", 1, "--yes")[1]
    assert snapshot(folder) == before


def test_saying_no_changes_nothing(run, folder, add):
    add("a.pdf")
    for answer in ("n", "cancel"):
        code, out, _ = run("tidy", folder, keys=[answer])
        assert code == 0
        assert "Nothing was moved." in out
    code, out, _ = run("tidy", folder)  # the keyboard input ends
    assert code == 1
    assert "Stopped." in out
    assert snapshot(folder) == {"a.pdf": "content"}
    run("tidy", folder, "--yes")
    run("undo", folder, keys=["n"])
    assert "Documents/a.pdf" in snapshot(folder)


def test_rules_commands(run, folder, tmp_path):
    assert "default_rules.toml" in run("rules", folder)[1]
    assert "Created" in run("init", folder)[1]
    assert run("init", folder)[0] == 1
    own = tmp_path / "own.toml"
    own.write_text(
        '[[rules]]\nname = "Big [old]"\nlarger_than_mb = 1.5\nolder_than_days = 90\nmove_to = "B"',
        encoding="utf-8",
    )
    out = run("rules", folder, "--rules", own)[1]
    assert "Big [old]" in out
    assert "larger than 1.5 MB; older than 90 days" in out


def test_errors_are_short_and_set_the_exit_code(run, folder, add):
    code, _, err = run("preview", folder / "missing")
    assert code == 1
    assert err.startswith("Error: There is no folder at")
    assert "nothing to undo" in run("undo", folder)[2]
    add("a.pdf")
    assert "is not empty" in run("demo", folder)[2]
    run("tidy", folder, "--yes")
    add("a.pdf", "another")
    code, out, _ = run("undo", folder, "--yes")
    assert code == 1
    assert "Not put back" in out


def test_undo_lists_files_that_are_gone(run, folder, add):
    add("a.pdf")
    run("tidy", folder, "--yes")
    (folder / "Documents/a.pdf").unlink()
    out = run("undo", folder, "--yes")[1]
    assert "moved or deleted since" in out
    assert "Documents/a.pdf" in out


def test_guided_menu(run, folder):
    run("demo", folder)
    before = snapshot(folder)
    keys = [
        *["nowhere", str(folder)],
        *["1", "0", "2", "y", "3", "4", "cancel", "5", "y", "5"],
        *["6", "7", "8", "9", "~/Downloads", "10"],
    ]
    code, out, _ = run(keys=keys)
    assert code == 0
    for text in (
        "There is no folder at",
        "only a preview",
        "from 1 to 10",
        "Moved 12 of 12 files",
        "Cancelled.",
        "Put back 12 files",
        "There is nothing to undo.",
        "undone",
        "Screenshots",
        "Goodbye!",
    ):
        assert text in out
    (folder / "tidytrail.toml").unlink()
    assert snapshot(folder) == before
    assert "Goodbye!" in run(keys=["cancel"])[1]


def test_long_lists_are_shortened(run, folder, add):
    for number in range(12):
        add(f"{number:02d}.pdf", "same content")
    assert "... and 2 more" in run("preview", folder)[1]
    out = run("preview", folder, "--all")[1]
    assert "11.pdf" in out
    assert "more" not in out


def test_many_duplicate_groups_are_shortened(run, folder, add):
    for number in range(12):
        add(f"{number}.txt", str(number) * 9)
        add(f"{number} copy.txt", str(number) * 9)
    assert "... and 2 more groups" in run("duplicates", folder)[1]


def test_sizes_are_readable():
    sizes = [format_size(size) for size in (1, 999, 1500, 999_960, 2_500_000_000, 3 * 10**12)]
    assert sizes == ["1 byte", "999 bytes", "1.5 KB", "1.0 MB", "2.5 GB", "3.0 TB"]


def test_invisible_characters_in_names_are_replaced():
    assert readable(Path("a\x1b[31m\u202eb.txt")) == "a?[31m?b.txt"
