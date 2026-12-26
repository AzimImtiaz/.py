"""Reading the rules file, and choosing a rule for a file."""

from pathlib import Path

import pytest

from tidytrail.errors import RulesError
from tidytrail.rules import DEFAULT_RULES, destination, load_rules, parse_rules, save_starter_rules

from .conftest import NOW, found


def book(*lines: str):
    return parse_rules("\n".join(["[[rules]]", 'name = "Test"', *lines]))


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Screenshot 1.png", "Pictures/Screenshots"),
        ("PHOTO.JPG", "Pictures/2026"),
        ("song.mp3", "Music"),
        ("My Invoice 7.pdf", "Documents/Invoices/2026"),
        ("letter.pdf", "Documents"),
        ("data.csv", "Documents/Spreadsheets"),
        ("backup.tar.gz", "Archives"),
        ("unknown.xyz", None),
        ("no_extension", None),
    ],
)
def test_built_in_rules(name, expected):
    rules = parse_rules(DEFAULT_RULES.read_text(encoding="utf-8"))
    rule = rules.rule_for(found(name), NOW)
    assert (rule and destination(rule, found(name)).as_posix()) == expected


def test_every_condition_must_fit():
    rules = book(
        'move_to = "Big"',
        'extensions = [".MP4"]',
        'match = ["trip*"]',
        "larger_than_mb = 1",
        "older_than_days = 30",
    )
    good = {"name": "Trip.mp4", "size": 1_000_001, "day": "2026-01-15"}
    assert rules.rule_for(found(**good), NOW)
    changes = [{"name": "Trip.mov"}, {"name": "a.mp4"}, {"size": 1_000_000}, {"day": "2026-03-01"}]
    for change in changes:
        assert rules.rule_for(found(**(good | change)), NOW) is None


def test_placeholders():
    rule = book('move_to = "{extension}/{year}-{month}/{day}"', 'match = ["*"]').rules[0]
    assert destination(rule, found("a.PDF")) == Path("pdf/2026-01/15")
    assert destination(rule, found("README")) == Path("no extension/2026-01/15")


@pytest.mark.parametrize(
    "move_to",
    ["../secret", "/etc", "a//b", "a/../b", "", " ", ".hidden", "C:\\\\x", "C:/x", "a./b", "a /b",
     "{yaer}", "{year", "{year.real}", "a\\u0000b"],
)  # fmt: skip
def test_destinations_that_are_refused(move_to):
    with pytest.raises(RulesError):
        book(f'move_to = "{move_to}"', 'match = ["*"]')


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("", "no conditions"),
        ('extension = ["pdf"]', "unknown setting 'extension'"),
        ('extensions = "pdf"', "must be a list"),
        ("extensions = []", "must be a list"),
        ("match = [1]", "text in quotes"),
        ("larger_than_mb = true", "must be a number"),
        ("larger_than_mb = -1", "must be a number"),
        ("older_than_days = nan", "must be a number"),
        ("older_than_days = inf", "must be a number"),
        ("match = [", "not valid TOML"),
    ],
)
def test_mistakes_are_explained(line, message):
    with pytest.raises(RulesError, match=message):
        book('move_to = "A"', line)


@pytest.mark.parametrize("text", ["", "rules = []", "rules = 3", "[[rules]]\nname = 5", "x = 1"])
def test_files_without_usable_rules(text):
    with pytest.raises(RulesError):
        parse_rules(text)


def test_which_rules_file_is_used(folder, tmp_path):
    assert load_rules(folder)[1] == DEFAULT_RULES
    own = save_starter_rules(folder)
    assert load_rules(folder)[1] == own
    chosen = tmp_path / "other.toml"
    # Windows Notepad can put an invisible mark (BOM) at the start.
    chosen.write_text(DEFAULT_RULES.read_text(encoding="utf-8"), encoding="utf-8-sig")
    assert load_rules(folder, chosen)[1] == chosen
    with pytest.raises(RulesError, match="already exists"):
        save_starter_rules(folder)
    with pytest.raises(RulesError, match="Cannot read"):
        load_rules(folder, tmp_path / "missing.toml")
    own.write_text("oops", encoding="utf-8")
    with pytest.raises(RulesError, match=r"tidytrail\.toml: this is not valid TOML"):
        load_rules(folder)
