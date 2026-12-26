"""Texts that the screen and the saved report have in common."""

from linklantern.models import Report, Verdict

SECTIONS = (
    (Verdict.BROKEN, "Broken", "These do not work and should be fixed."),
    (Verdict.MOVED, "Moved", "These still work, but the address has changed for good."),
    (Verdict.UNCLEAR, "Unclear", "Open these in a browser to be sure."),
    (Verdict.SKIPPED, "Skipped", "These were not requested."),
)


def count(number: int, thing: str) -> str:
    """``count(1, "page")`` is "1 page" and ``count(2, "address")`` is "2 addresses"."""
    ending = "" if number == 1 else "es" if thing.endswith("s") else "s"
    return f"{number:,} {thing}{ending}"


def readable(text: str) -> str:
    """Replace invisible characters, which a website could use to fool the reader."""
    return "".join(char if char.isprintable() else "?" for char in text)


def summary(report: Report) -> str:
    broken = count(len(report.with_verdict(Verdict.BROKEN)), "broken address")
    checked = count(report.addresses, "address")
    pages = count(report.pages, "page")
    return f"{broken}. Checked {checked} on {pages} in {report.seconds:.1f} s."


def notes(report: Report) -> list[str]:
    """Reasons why the result may be incomplete."""
    found = []
    if not report.finished:
        found.append("The check was stopped early, so this is only part of the result.")
    if report.unread:
        found.append(
            f"{count(len(report.unread), 'page')} opened, but not searched for links, because of "
            "the page limit or their size. Use --max-pages to raise the limit."
        )
    return found
