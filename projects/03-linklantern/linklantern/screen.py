"""Shows progress and results in the terminal."""

from rich.console import Console
from rich.text import Text

from linklantern.models import Crawl, Finding, Report, Verdict
from linklantern.wording import SECTIONS, count, notes, readable, summary

SHORT_LIST = 3
STYLES = {
    Verdict.BROKEN: "bold red",
    Verdict.MOVED: "yellow",
    Verdict.UNCLEAR: "magenta",
    Verdict.SKIPPED: "cyan",
}

# Text objects are used instead of strings so that addresses containing square
# brackets are shown as they are and not treated as Rich formatting.


def progress_text(crawl: Crawl) -> str:
    done, known = len(crawl.answers), len(crawl.requested)
    pages = count(len(crawl.anchors), "page")
    return f"Checked {done:,} of {known:,} known addresses, read {pages}"


def show_report(console: Console, report: Report, show_all: bool) -> None:
    for verdict, heading, advice in SECTIONS:
        findings = report.with_verdict(verdict)
        if not findings:
            continue
        title = Text(f"\n{heading} ({len(findings)})", style=STYLES[verdict])
        title.append(f"  {advice}", style="dim not bold")
        if verdict is Verdict.SKIPPED and not show_all:
            title.append(" Use --all to list them.", style="dim not bold")
            findings = []
        _print(console, title)
        for finding in findings:
            _show_finding(console, finding, show_all)
    console.print()
    for note in notes(report):
        console.print(Text(note, style="yellow"))
    style = "bold red" if report.with_verdict(Verdict.BROKEN) else "bold green"
    console.print(Text(summary(report), style=style))


def _show_finding(console: Console, finding: Finding, show_all: bool) -> None:
    _print(console, Text(f"  {readable(finding.url)}", style="bold"))
    _print(console, Text(f"    {readable(finding.reason)}"))
    places = finding.places if show_all else finding.places[:SHORT_LIST]
    for place in places:
        text = f"    {place.kind} on {readable(place.page)}, line {place.line}"
        _print(console, Text(text, style="dim"))
    if hidden := len(finding.places) - len(places):
        text = f"    ... and {count(hidden, 'more place')} (use --all to see them)"
        _print(console, Text(text, style="dim"))


def _print(console: Console, text: Text) -> None:
    # Without soft_wrap, Rich would break long addresses and they could not be copied.
    console.print(text, soft_wrap=True)
