"""Errors that SliceDesk raises on purpose.

Every one of them carries a message that is safe to show to the person at the
till. Anything else that escapes is a genuine bug and should not be hidden.
"""


class SliceDeskError(Exception):
    """Base class for all expected errors."""


class ValidationError(SliceDeskError):
    """A value breaks a rule, such as a negative price."""


class NotFoundError(SliceDeskError):
    """The requested order, menu item or discount does not exist."""


class StorageError(SliceDeskError):
    """The database file cannot be opened, read or written."""
