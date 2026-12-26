"""Asks questions and prints messages. Bad answers are explained and asked again."""

from collections.abc import Callable, Sequence
from typing import TypeVar

from rich.console import Console, RenderableType
from rich.text import Text

from tidytrail.errors import TidyTrailError, ValidationError

T = TypeVar("T")

CANCEL_WORD = "cancel"


class Cancelled(Exception):
    """The user typed 'cancel' to leave the current task."""


class Terminal:
    """Wraps the screen and keyboard so that tests can replace both."""

    def __init__(self, console: Console, read: Callable[[str], str] = input) -> None:
        self._console = console
        self._read = read

    # Text objects are used instead of strings so that file names containing
    # square brackets are shown as they are and not treated as Rich formatting.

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
            except TidyTrailError as error:
                self.error(str(error))

    def ask_yes_no(self, question: str) -> bool:
        def convert(answer: str) -> bool:
            if answer.lower() in ("y", "yes"):
                return True
            if answer.lower() in ("n", "no"):
                return False
            raise ValidationError("Please answer Y or N.")

        return self.ask_until_valid(f"{question} (Y/N)", convert)

    def choose(self, question: str, options: Sequence[tuple[str, T]]) -> T:
        """Show a numbered list and return the value of the chosen option."""

        def convert(answer: str) -> T:
            numbers = [str(number) for number in range(1, len(options) + 1)]
            if answer not in numbers:
                raise ValidationError(f"Please enter a whole number from 1 to {len(options)}.")
            return options[numbers.index(answer)][1]

        for number, (label, _) in enumerate(options, start=1):
            self.show(f"  {number}. {label}")
        return self.ask_until_valid(question, convert)
