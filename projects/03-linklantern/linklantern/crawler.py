"""Walks through a website, from page to page, until every link has been requested."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase

import httpx

from linklantern.addresses import host_of
from linklantern.fetcher import Fetcher, Gate, Read
from linklantern.models import Answer, Crawl
from linklantern.page import read_page
from linklantern.site import MAX_REDIRECTS, Site, open_site


@dataclass(frozen=True)
class Settings:
    max_pages: int = 200
    at_once: int = 8
    timeout: float = 15
    internal_only: bool = False
    ignore: tuple[str, ...] = ()


class Crawler:
    def __init__(
        self,
        fetcher: Fetcher,
        site: Site,
        settings: Settings,
        crawl: Crawl,
        on_progress: Callable[[Crawl], None],
    ) -> None:
        self._fetcher = fetcher
        self._site = site
        self._settings = settings
        self._crawl = crawl
        self._on_progress = on_progress
        self._tasks = asyncio.TaskGroup()

    async def run(self) -> None:
        async with self._tasks:  # waits here until every task is done, new ones included
            self._request(self._site.home)

    def _request(self, url: str, redirects: int = 0) -> None:
        """Start a task for an address, unless it has been requested before."""
        if self._settings.internal_only and not self._site.owns(url):
            return
        if url not in self._crawl.requested:
            self._crawl.requested.add(url)
            self._tasks.create_task(self._visit(url, redirects))

    async def _visit(self, url: str, redirects: int) -> None:
        internal = self._site.owns(url)
        if internal and not self._site.allows(url):
            answer = Answer(skipped=True)
        else:
            wanted = Read.PAGES if internal and not self._is_full() else Read.STATUS
            answer = await self._fetcher.get(url, wanted)

        if answer.redirect_to:
            if redirects < MAX_REDIRECTS:
                self._request(answer.redirect_to, redirects + 1)
            else:
                answer = Answer(error=f"redirects more than {MAX_REDIRECTS} times")
        elif internal and answer.is_page:
            if answer.text is None or self._is_full():
                self._crawl.unread.append(url)
            else:
                self._read(url, answer.text)
        self._crawl.answers[url] = replace(answer, text=None)  # the text is no longer needed
        self._on_progress(self._crawl)

    def _is_full(self) -> bool:
        return len(self._crawl.anchors) >= self._settings.max_pages

    def _read(self, url: str, html: str) -> None:
        page = read_page(url, html)
        self._crawl.anchors[url] = frozenset(page.anchors)
        for link in page.links:
            if self._is_ignored(link.url):
                continue
            if link.url in page.invalid:
                self._crawl.answers[link.url] = Answer(error=page.invalid[link.url])
            else:
                self._request(link.url)
            self._crawl.links.append(link)

    def _is_ignored(self, url: str) -> bool:
        return any(fnmatchcase(url, pattern) for pattern in self._settings.ignore)


async def crawl_site(
    crawl: Crawl,
    settings: Settings,
    on_progress: Callable[[Crawl], None] = lambda crawl: None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """Fill ``crawl`` with results. What was found so far stays in it after an interruption."""
    # The fetcher has its own time limit, which covers the whole request.
    async with httpx.AsyncClient(timeout=None, transport=transport) as client:
        fetcher = Fetcher(client, settings.at_once, settings.timeout)
        site = await open_site(fetcher, crawl.start)
        fetcher.set_gate(host_of(site.home), Gate(settings.at_once, site.delay))
        await Crawler(fetcher, site, settings, crawl, on_progress).run()
