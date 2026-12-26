"""The data that the rest of the program passes around."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


@dataclass(frozen=True)
class Link:
    """One mention of an address in the HTML of a page."""

    page: str
    line: int
    kind: str  # what the address is used for, such as "link" or "image"
    url: str  # a complete address without its #fragment
    fragment: str = ""


@dataclass(frozen=True)
class Answer:
    """What happened when an address was requested."""

    status: int | None = None  # None when no usable answer arrived
    error: str = ""
    temporary: bool = False  # asking again may help
    retry_after: float | None = None
    redirect_to: str | None = None
    is_page: bool = False
    text: str | None = None
    skipped: bool = False  # robots.txt asks programs to stay away


@dataclass
class Crawl:
    """Everything seen so far. It is filled in while the crawler runs."""

    start: str
    links: list[Link] = field(default_factory=list)
    requested: set[str] = field(default_factory=set)
    answers: dict[str, Answer] = field(default_factory=dict)
    anchors: dict[str, frozenset[str]] = field(default_factory=dict)  # one entry per page read
    unread: list[str] = field(default_factory=list)  # pages whose links were not collected


class Verdict(StrEnum):
    OK = "ok"
    BROKEN = "broken"
    MOVED = "moved"
    UNCLEAR = "unclear"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Place:
    """Where a link was found."""

    page: str
    line: int
    kind: str


@dataclass(frozen=True)
class Finding:
    """One address that needs attention, with every place that uses it."""

    verdict: Verdict
    url: str
    reason: str
    places: tuple[Place, ...]


@dataclass(frozen=True)
class Report:
    start: str
    started: datetime
    seconds: float
    finished: bool  # False when the user stopped the check
    pages: int
    addresses: int
    findings: tuple[Finding, ...]
    unread: tuple[str, ...]

    def with_verdict(self, verdict: Verdict) -> list[Finding]:
        return [finding for finding in self.findings if finding.verdict is verdict]
