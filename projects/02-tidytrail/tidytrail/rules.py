"""Reads the rules file and checks it before any file is touched."""

import re
import tomllib
from pathlib import Path
from typing import Any

from tidytrail.errors import RulesError
from tidytrail.models import FoundFile, Rule, RuleBook
from tidytrail.platforms import is_device_name

RULES_FILE = "tidytrail.toml"
DEFAULT_RULES = Path(__file__).with_name("default_rules.toml")

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_PLACEHOLDERS = ("year", "month", "day", "extension")
_LIST_KEYS = ("extensions", "match")
_NUMBER_KEYS = ("larger_than_mb", "older_than_days")
_MAX_NUMBER = 1_000_000
_FORBIDDEN = set('<>:"|?*\\{}')  # not allowed in Windows file names, or left over from a typo


def load_rules(folder: Path, chosen: Path | None = None) -> tuple[RuleBook, Path]:
    """Return the rules to use, and the file they came from.

    A file chosen by the user comes first, then ``tidytrail.toml`` in the folder,
    then the rules that come with the program.
    """
    own = folder / RULES_FILE
    path = chosen or (own if own.exists() else DEFAULT_RULES)
    try:
        # "utf-8-sig" also accepts files saved by Windows Notepad.
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise RulesError(f"Cannot read the rules file {path}: {error}") from error
    try:
        return parse_rules(text), path
    except RulesError as error:
        raise RulesError(f"Problem in {path}: {error}") from error


def save_starter_rules(folder: Path) -> Path:
    """Copy the built-in rules into the folder so that they can be edited."""
    path = folder / RULES_FILE
    try:
        # Mode "x" refuses to replace a file that is already there.
        with path.open("x", encoding="utf-8") as file:
            file.write(DEFAULT_RULES.read_text(encoding="utf-8"))
    except FileExistsError as error:
        raise RulesError(f"{path} already exists. It was not changed.") from error
    except OSError as error:
        raise RulesError(f"Cannot write {path}: {error}") from error
    return path


def parse_rules(text: str) -> RuleBook:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise RulesError(f"this is not valid TOML: {error}") from error
    _reject_unknown(data, ("ignore", "rules"), "the file")
    tables = data.get("rules")
    if not isinstance(tables, list) or not tables or not all(isinstance(t, dict) for t in tables):
        raise RulesError("there must be at least one [[rules]] section.")
    return RuleBook(
        rules=tuple(_parse_rule(table, number) for number, table in enumerate(tables, start=1)),
        ignore=_text_list(data, "ignore", "the file"),
    )


def destination(rule: Rule, file: FoundFile) -> Path:
    """Fill in the placeholders: ``Pictures/{year}`` becomes ``Pictures/2026``."""
    extension = file.extension or "no extension"
    if is_device_name(extension):
        extension += " files"  # Windows cannot have a folder called "aux"
    values = {
        "year": f"{file.modified:%Y}",
        "month": f"{file.modified:%m}",
        "day": f"{file.modified:%d}",
        "extension": extension,
    }
    return Path(_PLACEHOLDER.sub(lambda found: values[found[1]], rule.move_to))


def _parse_rule(table: dict[str, Any], number: int) -> Rule:
    where = f"rule {number}"
    name = _text(table, "name", where)
    where = f"rule {number} ({name})"
    _reject_unknown(table, ("name", "move_to", *_LIST_KEYS, *_NUMBER_KEYS), where)
    if not any(key in table for key in (*_LIST_KEYS, *_NUMBER_KEYS)):
        raise RulesError(f'{where} has no conditions. To accept every file, use match = ["*"].')
    extensions = _text_list(table, "extensions", where)
    return Rule(
        name=name,
        move_to=_parse_move_to(_text(table, "move_to", where), where),
        extensions=tuple(extension.lower().removeprefix(".") for extension in extensions),
        match=_text_list(table, "match", where),
        larger_than_mb=_number(table, "larger_than_mb", where),
        older_than_days=_number(table, "older_than_days", where),
    )


def _parse_move_to(text: str, where: str) -> str:
    """Accept only paths that stay inside the folder and work on every system."""
    for name in _PLACEHOLDER.findall(text):
        if name not in _PLACEHOLDERS:
            allowed = ", ".join(f"{{{known}}}" for known in _PLACEHOLDERS)
            raise RulesError(f"{where}: {{{name}}} is unknown. You can use {allowed}.")
    for part in _PLACEHOLDER.sub("x", text).split("/"):
        # This also rejects "..", hidden folders, and paths that start with "/".
        if not part or part != part.strip() or part.startswith(".") or part.endswith("."):
            raise RulesError(
                f"{where}: move_to must be a folder inside the tidied folder, "
                f"such as Pictures/2026, not '{text}'."
            )
        if _FORBIDDEN.intersection(part) or not part.isprintable():
            raise RulesError(
                f"{where}: move_to contains a character that folder names cannot have. "
                "Separate folders with /."
            )
        if is_device_name(part):
            raise RulesError(f"{where}: Windows does not allow a folder called '{part}'.")
    return text


def _reject_unknown(table: dict[str, Any], known: tuple[str, ...], where: str) -> None:
    for key in table:
        if key not in known:
            raise RulesError(f"{where} has an unknown setting '{key}'. Known: {', '.join(known)}.")


def _text(table: dict[str, Any], key: str, where: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RulesError(f"{where} needs a {key} in quotes.")
    return value.strip()


def _text_list(table: dict[str, Any], key: str, where: str) -> tuple[str, ...]:
    if key not in table:
        return ()
    value = table[key]
    if not isinstance(value, list) or (not value and key != "ignore"):
        raise RulesError(f'{where}: {key} must be a list, such as ["one", "two"].')
    if not all(isinstance(item, str) and item.strip() for item in value):
        raise RulesError(f"{where}: everything in {key} must be text in quotes.")
    return tuple(value)


def _number(table: dict[str, Any], key: str, where: str) -> float | None:
    if key not in table:
        return None
    value = table[key]
    # In Python True counts as the number 1, so it has to be ruled out by hand.
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if not is_number or not 0 <= value <= _MAX_NUMBER:
        raise RulesError(f"{where}: {key} must be a number from 0 to {_MAX_NUMBER}.")
    return value
