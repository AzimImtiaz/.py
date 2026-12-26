"""Errors that TidyTrail raises on purpose.

Every one of them carries a message that is safe to show to the user. Anything
else that escapes is a genuine bug and should not be hidden.
"""


class TidyTrailError(Exception):
    """Base class for all expected errors."""


class FolderError(TidyTrailError):
    """The chosen folder does not exist, cannot be read or must not be touched."""


class RulesError(TidyTrailError):
    """The rules file contains a mistake."""


class HistoryError(TidyTrailError):
    """The record of past runs cannot be read or written."""


class ValidationError(TidyTrailError):
    """An answer typed by the user cannot be used."""
