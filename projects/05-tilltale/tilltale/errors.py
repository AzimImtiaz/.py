"""Errors that TillTale raises on purpose. Their messages are safe to show to the user."""


class TillTaleError(Exception):
    """Base class for all expected errors."""


class InputError(TillTaleError):
    """The sales file cannot be read or understood."""


class ReportError(TillTaleError):
    """The report cannot be written."""
