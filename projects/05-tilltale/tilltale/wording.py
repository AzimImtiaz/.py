"""Turns numbers into text for the report and the terminal. Money is stored as whole cents."""


def format_money(cents: float, currency: str, decimals: int = 2) -> str:
    """Turn -123450 into ``"-$1,234.50"``, or ``"-Tk 1,234.50"`` for a sign made of letters."""
    space = " " if currency[-1:].isalpha() or currency.endswith(".") else ""
    number = f"{abs(cents) / 100:,.{decimals}f}"
    minus = "-" if cents < 0 and number.strip("0.,") else ""
    return f"{minus}{currency}{space}{number}"


def count_rows(number: int) -> str:
    return "1 row" if number == 1 else f"{number:,} rows"
