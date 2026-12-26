"""Finding files with equal content."""

from tidytrail import duplicates
from tidytrail.duplicates import find_duplicates

from .conftest import make_link


def names(folder):
    groups, _ = find_duplicates(folder, ("*.part",))
    return [(g.keep.path.as_posix(), [c.path.as_posix() for c in g.copies]) for g in groups]


def test_the_oldest_file_is_kept(folder, add):
    add("copy.txt", "same", "2026-02-01")
    add("sub/original.txt", "same", "2025-01-01")
    add("other.txt", "diff")  # same size, different content
    assert names(folder) == [("sub/original.txt", ["copy.txt"])]


def test_the_shorter_name_is_kept_when_dates_are_equal(folder, add):
    add("a (1).txt")
    add("a.txt")
    assert names(folder) == [("a.txt", ["a (1).txt"])]


def test_the_biggest_waste_comes_first(folder, add):
    for name, content in (("a", "12"), ("b", "12"), ("c", "123456"), ("d", "123456")):
        add(name, content)
    assert [keep for keep, _ in names(folder)] == ["c", "a"]


def test_files_that_are_not_compared(folder, add):
    add("keep.txt")
    for name in ("x.part", ".secret", ".cache/x", "Duplicates/x", "app/x.txt", "app/package.json"):
        add(name)
    add("empty1", "")
    add("empty2", "")
    make_link(folder / "link.txt", folder / "keep.txt")
    assert names(folder) == []
    skipped = {p.path.as_posix(): p.reason for p in find_duplicates(folder, ("*.part",))[1]}
    assert "program's folder" in skipped["app"]
    assert "shortcut" in skipped["link.txt"]


def test_unreadable_files_are_reported(folder, add, monkeypatch):
    add("a")
    add("b")

    def refuse(path):
        raise PermissionError

    monkeypatch.setattr(duplicates, "fingerprint", refuse)
    groups, skipped = find_duplicates(folder, ())
    assert not groups
    assert [problem.reason for problem in skipped] == ["cannot be read"] * 2
