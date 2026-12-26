"""Errors that LinkLantern raises on purpose.

Every one of them carries a message that is safe to show to the user. A broken
link is not an error: finding those is the job, so they are ordinary results.
"""


class LinkLanternError(Exception):
    """Base class for all expected errors."""


class AddressError(LinkLanternError):
    """Some text cannot be used as a web address."""


class SiteError(LinkLanternError):
    """The website cannot be opened, so there is nothing to check."""


class ReportError(LinkLanternError):
    """The report file cannot be written."""
