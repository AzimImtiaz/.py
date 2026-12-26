"""Decides what the answers mean. Nothing in here uses the network."""

from collections import defaultdict
from datetime import datetime
from http import HTTPStatus

from linklantern.models import Answer, Crawl, Finding, Link, Place, Report, Verdict

# The site did answer, but does not want to talk to a program. 999 is used by LinkedIn.
REFUSALS = {401, 403, 429, 999}
PERMANENT_REDIRECTS = {301, 308}


def build_report(crawl: Crawl, started: datetime, seconds: float, finished: bool) -> Report:
    places: dict[tuple[Verdict, str, str], list[Place]] = defaultdict(list)
    for link in crawl.links:
        verdict, reason = judge(link, crawl)
        if verdict is not Verdict.OK:
            url = f"{link.url}#{link.fragment}" if link.fragment else link.url
            places[verdict, url, reason].append(Place(link.page, link.line, link.kind))
    return Report(
        start=crawl.start,
        started=started,
        seconds=seconds,
        finished=finished,
        pages=len(crawl.anchors),
        addresses=len(crawl.answers),
        findings=tuple(
            Finding(verdict, url, reason, tuple(sorted(found, key=lambda p: (p.page, p.line))))
            for (verdict, url, reason), found in sorted(places.items())
        ),
        unread=tuple(sorted(crawl.unread)),
    )


def judge(link: Link, crawl: Crawl) -> tuple[Verdict, str]:
    """Follow the redirects of a link and give a verdict about where it ends."""
    url, moved, visited = link.url, False, set()
    while True:
        answer = crawl.answers.get(url)
        if answer is None:  # not requested: --internal-only, or the check was stopped
            return Verdict.OK, ""
        if answer.redirect_to is None:
            break
        visited.add(url)
        moved = moved or answer.status in PERMANENT_REDIRECTS
        url = answer.redirect_to
        if url in visited:
            return Verdict.BROKEN, "redirects in a circle"

    verdict, reason = judge_answer(answer)
    if verdict is not Verdict.OK:
        return verdict, reason if url == link.url else f"leads to {url}: {reason}"
    if url in crawl.anchors and not _has_anchor(link.fragment, crawl.anchors[url]):
        return Verdict.BROKEN, f'the page has no part called "{link.fragment}"'
    if moved:
        return Verdict.MOVED, f"has moved to {url}"
    return Verdict.OK, ""


def judge_answer(answer: Answer) -> tuple[Verdict, str]:
    if answer.skipped:
        return Verdict.SKIPPED, "robots.txt asks programs not to visit it"
    if answer.status is None:
        return Verdict.BROKEN, answer.error
    if 200 <= answer.status < 300:
        return Verdict.OK, ""
    if answer.status in REFUSALS:
        return Verdict.UNCLEAR, f"the site refuses to answer programs ({answer.status})"
    if answer.status < 400:
        return Verdict.UNCLEAR, f"unusual answer ({_describe(answer.status)})"
    return Verdict.BROKEN, _describe(answer.status)


def _describe(status: int) -> str:
    try:
        return f"{status} {HTTPStatus(status).phrase}"
    except ValueError:  # sites may invent their own numbers
        return str(status)


def _has_anchor(fragment: str, anchors: frozenset[str]) -> bool:
    """Browsers accept #top on every page. #/ and #! belong to JavaScript, not to an anchor."""
    fragment = fragment.partition(":~:")[0]  # the rest asks the browser to highlight some text
    return (
        not fragment
        or fragment.lower() == "top"
        or fragment.startswith(("/", "!"))
        or fragment in anchors
    )
