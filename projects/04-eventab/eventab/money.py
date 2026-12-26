"""Reads and shows amounts of money, which are stored as whole cents."""

import re

MAX_CENTS = 100_000_000  # 1,000,000.00

_AMOUNT = re.compile(r"([0-9]{1,7})(?:\.([0-9]{1,2}))?")


def parse_money(text: str) -> int | None:
    """Turn ``"12.5"`` into 1250, or return None if it is not an amount above zero."""
    match = _AMOUNT.fullmatch(text.strip())
    if match is None:
        return None
    whole, fraction = match.groups()
    cents = int(whole) * 100 + int((fraction or "").ljust(2, "0"))
    return cents if 0 < cents <= MAX_CENTS else None


def plain_money(cents: int) -> str:
    """Turn 1250 into ``"12.50"``, the form that input fields use."""
    return f"{cents // 100}.{cents % 100:02d}"


def format_money(cents: int, currency: str) -> str:
    """Turn 1250 into ``"$12.50"``, or ``"kr 12.50"`` when the currency ends in a letter."""
    space = " " if currency[-1:].isalpha() else ""
    return f"{currency}{space}{cents // 100:,}.{cents % 100:02d}"
