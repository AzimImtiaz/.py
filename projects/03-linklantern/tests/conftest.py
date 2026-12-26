"""A pretend internet, so that no test needs a connection."""

import asyncio
from collections.abc import Callable
from datetime import datetime

import httpx
import pytest

from linklantern.crawler import Settings, crawl_site
from linklantern.findings import build_report
from linklantern.models import Crawl, Report

HOME = "http://site.test/"
Reply = httpx.Response | Exception | Callable[[httpx.Request], httpx.Response]


def page(body: str, **headers: str) -> httpx.Response:
    return httpx.Response(200, headers={"Content-Type": "text/html", **headers}, text=body)


def redirect(target: str, status: int = 301) -> httpx.Response:
    return httpx.Response(status, headers={"Location": target})


class FakeWeb:
    """Answers requests from a dictionary and remembers them. Unknown addresses give 404."""

    def __init__(self) -> None:
        self.replies: dict[str, Reply | list[Reply]] = {}
        self.requests: list[str] = []
        self.delay = 0.0
        self.active: dict[str, int] = {}
        self.busiest: dict[str, int] = {}  # most requests at the same time, per host

    def __setitem__(self, url: str, reply: Reply | list[Reply]) -> None:
        """Set the reply for an address. A list gives one reply after another."""
        self.replies[url] = reply

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        url, host = str(request.url), request.url.host
        self.requests.append(url)
        self.active[host] = self.active.get(host, 0) + 1
        self.busiest[host] = max(self.busiest.get(host, 0), self.active[host])
        try:
            await asyncio.sleep(self.delay)
        finally:
            self.active[host] -= 1
        reply = self.replies.get(url, httpx.Response(404))
        if isinstance(reply, list):
            reply = reply.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply(request) if callable(reply) else reply

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def crawl(self, start: str = HOME, **settings) -> Report:
        """Check the pretend website and return the report."""
        crawl = Crawl(start)
        asyncio.run(crawl_site(crawl, Settings(**settings), transport=self.transport))
        return build_report(crawl, datetime(2026, 3, 10, 18, 30), 1.0, finished=True)


@pytest.fixture
def web() -> FakeWeb:
    return FakeWeb()


def problems(report: Report) -> dict[str, tuple[str, str]]:
    """The findings as {address: (verdict, reason)}, which is easy to compare."""
    return {found.url: (found.verdict.value, found.reason) for found in report.findings}
