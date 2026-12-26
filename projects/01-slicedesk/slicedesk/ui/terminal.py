"""Asks questions and prints messages. Bad answers are explained and asked again."""

from collections.abc import Callable, Sequence
from datetime import date
from typing import TypeVar

from rich.console import Console, RenderableType
from rich.text import Text

from slicedesk.errors import ValidationError

T = TypeVar("T")

CANCEL_WORD = "cancel"


class Cancelled(Exception):
    """The user typed 'cancel' to leave the current task."""


class Terminal:
    """Wraps the screen and keyboard so that tests can replace both."""

    def __init__(self, console: Console, read: Callable[[str], str] = input) -> None:
        self._console = console
        self._read = read

    # Text objects are used instead of strings so that names containing square
    # brackets are shown as typed and not treated as Rich formatting.

    def show(self, content: RenderableType = "") -> None:
        self._console.print(Text(content) if isinstance(content, str) else content)

    def success(self, message: str) -> None:
        self._console.print(Text(message, style="green"))

    def error(self, message: str) -> None:
        self._console.print(Text(message, style="bold red"))

    def heading(self, title: str) -> None:
        self._console.print()
        self._console.rule(Text(title, style="bold cyan"))

    def ask(self, question: str) -> str:
        mark = "" if question.endswith("?") else ":"
        answer = self._read(f"{question}{mark} ").strip()
        if answer.lower() == CANCEL_WORD:
            raise Cancelled
        return answer

    def ask_until_valid(self, question: str, convert: Callable[[str], T]) -> T:
        """Repeat a question until ``convert`` accepts the answer."""
        while True:
            answer = self.ask(question)
            try:
                return convert(answer)
            except ValidationError as error:
                self.error(str(error))

    def ask_text(self, question: str) -> str:
        return self.ask_until_valid(question, _required)

    def ask_number(self, question: str, low: int, high: int, default: int | None = None) -> int:
        def convert(answer: str) -> int:
            if not answer and default is not None:
                return default
            return _whole_number(answer, low, high)

        return self.ask_until_valid(question, convert)

    def ask_numbers(self, question: str, high: int) -> list[int]:
        """Ask for several list numbers such as ``1,3``. Enter means none."""

        def convert(answer: str) -> list[int]:
            parts = answer.replace(",", " ").split()
            return sorted({_whole_number(part, 1, high) for part in parts})

        return self.ask_until_valid(question, convert)

    def ask_yes_no(self, question: str) -> bool:
        def convert(answer: str) -> bool:
            if answer.lower() in ("y", "yes"):
                return True
            if answer.lower() in ("n", "no"):
                return False
            raise ValidationError("Please answer Y or N.")

        return self.ask_until_valid(f"{question} (Y/N)", convert)

    def ask_date(self, question: str, default: date) -> date:
        def convert(answer: str) -> date:
            return parse_date(answer) if answer else default

        return self.ask_until_valid(f"{question} [{default.isoformat()}]", convert)

    def choose(self, question: str, options: Sequence[tuple[str, T]]) -> T:
        """Show a numbered list and return the value of the chosen option."""
        for number, (label, _) in enumerate(options, start=1):
            self.show(f"  {number}. {label}")
        return options[self.ask_number(question, 1, len(options)) - 1][1]


def _required(answer: str) -> str:
    if not answer:
        raise ValidationError("Please type an answer.")
    return answer


def _whole_number(answer: str, low: int, high: int) -> int:
    message = f"Please enter a whole number from {low} to {high}."
    if not (answer.isascii() and answer.isdigit() and len(answer) <= 18):
        raise ValidationError(message)
    number = int(answer)
    if not low <= number <= high:
        raise ValidationError(message)
    return number


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text.strip())
    except ValueError as error:
        raise ValidationError(
            f"'{text.strip()}' is not a valid date. Use YYYY-MM-DD, for example 2026-01-31."
        ) from error
