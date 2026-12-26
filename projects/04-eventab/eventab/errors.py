"""Errors that EvenTab raises on purpose. Their messages are safe to show to the user."""


class EvenTabError(Exception):
    """Base class for all expected errors."""


class StorageError(EvenTabError):
    """The database file cannot be opened or used."""


class InvalidForm(EvenTabError):
    """A submitted form has mistakes. ``errors`` maps each field name to a message."""

    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__("Some fields need to be corrected.")
        self.errors = errors
