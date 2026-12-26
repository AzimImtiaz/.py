"""Exact money arithmetic.

Money is stored as a whole number of cents and percentages as "basis points"
(hundredths of a percent, so 8.25% is 825). Floats are never used because they
cannot represent most prices exactly: ``0.1 + 0.2 != 0.3``.
"""

import re

from slicedesk.errors import ValidationError

MAX_CENTS = 100_000_000  # 1,000,000.00
FULL_PERCENT = 10_000  # 100% in basis points

_TWO_DECIMALS = re.compile(r"([0-9]{1,9})(?:\.([0-9]{1,2}))?")


def _parse_hundredths(text: str) -> int | None:
    """Turn ``"12.5"`` into ``1250``, or return None when it is not a plain number."""
    match = _TWO_DECIMALS.fullmatch(text)
    if match is None:
        return None
    whole, fraction = match.groups()
    return int(whole) * 100 + int((fraction or "").ljust(2, "0"))


def parse_money(text: str, symbol: str = "$") -> int:
    """Convert typed text such as ``"12.50"`` or ``"$12.50"`` to cents."""
    cents = _parse_hundredths(text.strip().removeprefix(symbol).strip())
    if cents is None:
        raise ValidationError(f"'{text.strip()}' is not a valid amount. Try something like 12.50.")
    if cents > MAX_CENTS:
        raise ValidationError(f"The largest amount allowed is {format_money(MAX_CENTS, symbol)}.")
    return cents


def format_money(cents: int, symbol: str = "$") -> str:
    """Convert cents to display text, for example ``1250`` to ``"$12.50"``."""
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"{sign}{symbol}{whole:,}.{fraction:02d}"


def parse_percent(text: str) -> int:
    """Convert typed text such as ``"8.25"`` or ``"8.25%"`` to basis points."""
    points = _parse_hundredths(text.strip().removesuffix("%").strip())
    if points is None or points > FULL_PERCENT:
        raise ValidationError(f"'{text.strip()}' is not a percentage between 0 and 100.")
    return points


def format_percent(points: int) -> str:
    """Convert basis points to display text, for example ``825`` to ``"8.25%"``."""
    whole, fraction = divmod(points, 100)
    decimals = f".{fraction:02d}".rstrip("0") if fraction else ""
    return f"{whole}{decimals}%"


def percent_of(cents: int, points: int) -> int:
    """Return ``points`` percent of ``cents``, rounding half a cent up."""
    return (cents * points + FULL_PERCENT // 2) // FULL_PERCENT
