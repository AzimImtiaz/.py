"""Saves a report as a web page for people or as JSON for other programs."""

import json
from collections.abc import Sequence
from dataclasses import asdict
from html import escape
from importlib.resources import files
from pathlib import Path
from string import Template, punctuation
from urllib.parse import quote

from linklantern.errors import ReportError
from linklantern.models import Finding, Place, Report
from linklantern.wording import SECTIONS, count, notes, readable, summary

OPEN_PLACES = 5


def check_target(path: Path) -> None:
    """Find mistakes in the file name before the check starts, not minutes later."""
    if path.suffix.lower() not in WRITERS:
        raise ReportError(f"{path} should end with .html or .json.")
    if not path.parent.is_dir():
        raise ReportError(f"There is no folder {path.parent}.")


def save(report: Report, path: Path) -> None:
    content = WRITERS[path.suffix.lower()](report)
    try:
        path.write_text(content, encoding="utf-8")
    except OSError as error:
        raise ReportError(f"{path} cannot be written: {error.strerror}.") from error


def to_json(report: Report) -> str:
    return json.dumps(asdict(report), indent=2, default=str, ensure_ascii=False) + "\n"


def to_html(report: Report) -> str:
    """Fill in the template. Text from the website is escaped, so it cannot act as HTML."""
    template = files("linklantern").joinpath("report_template.html").read_text(encoding="utf-8")
    sections = [
        _section(heading, advice, found)
        for verdict, heading, advice in SECTIONS
        if (found := report.with_verdict(verdict))
    ]
    return Template(template).substitute(
        start=_text(report.start),
        started=f"{report.started:%Y-%m-%d %H:%M}",
        summary=escape(summary(report)),
        notes="".join(f"<p>{escape(note)}</p>" for note in notes(report)),
        sections="\n".join(sections) or "<p>Every link works.</p>",
    )


def _section(heading: str, advice: str, findings: Sequence[Finding]) -> str:
    items = "\n".join(
        f"<li><p class='url'>{_link(finding.url)}</p><p>{_text(finding.reason)}</p>"
        f"{_places(finding.places)}</li>"
        for finding in findings
    )
    return f"<h2>{heading} ({len(findings)})</h2>\n<p>{advice}</p>\n<ul>\n{items}\n</ul>"


def _places(places: Sequence[Place]) -> str:
    rows = "".join(
        f"<li>{place.kind} on {_link(place.page)}, line {place.line}</li>" for place in places
    )
    state = " open" if len(places) <= OPEN_PLACES else ""
    label = count(len(places), "place")
    return f"<details{state}><summary>Used in {label}</summary><ul>{rows}</ul></details>"


def _link(url: str) -> str:
    # An address that makes no sense is shown as text. It could even be "javascript:".
    if not url.startswith(("http://", "https://")):
        return _text(url)
    target = quote(url, safe=punctuation)  # also encodes invisible characters
    return f'<a href="{escape(target)}" rel="noreferrer">{_text(url)}</a>'


def _text(text: str) -> str:
    return escape(readable(text))


WRITERS = {".html": to_html, ".json": to_json}
