"""Finds out where a website really starts and what its robots.txt allows."""

from dataclasses import dataclass
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

from linklantern.addresses import host_of
from linklantern.errors import SiteError
from linklantern.fetcher import ROBOT_NAME, Fetcher, Read
from linklantern.models import Answer

MAX_REDIRECTS = 10


@dataclass(frozen=True)
class Site:
    home: str
    rules: RobotFileParser

    def owns(self, url: str) -> bool:
        return host_of(url) == host_of(self.home)

    def allows(self, url: str) -> bool:
        return self.rules.can_fetch(ROBOT_NAME, url)

    @property
    def delay(self) -> float:
        """The pause between requests that the site asks for."""
        return float(self.rules.crawl_delay(ROBOT_NAME) or 0)


async def open_site(fetcher: Fetcher, start: str) -> Site:
    """Follow redirects first: ``example.com`` often leads to ``www.example.com``."""
    home, answer = await _follow(fetcher, start, Read.STATUS)
    if answer.error:
        raise SiteError(f"{home} cannot be opened: {answer.error}.")
    if answer.status != 200:
        raise SiteError(f"{home} cannot be opened: the site answered {answer.status}.")
    if not answer.is_page:
        raise SiteError(f"{home} is not a web page, so it has no links to check.")
    site = Site(home, await _read_rules(fetcher, home))
    if not site.allows(home):
        raise SiteError(f"The robots.txt of this site asks programs not to visit {home}.")
    return site


async def _read_rules(fetcher: Fetcher, home: str) -> RobotFileParser:
    url, answer = await _follow(fetcher, urljoin(home, "/robots.txt"), Read.ANYTHING)
    if answer.status is None or answer.status >= 500:
        # The rules exist but are unknown, so the polite choice is to stay away.
        raise SiteError(f"{url} cannot be read, so it is unclear what the site allows. Try later.")
    rules = RobotFileParser()
    rules.parse((answer.text or "").splitlines() if answer.status == 200 else [])
    return rules


async def _follow(fetcher: Fetcher, url: str, read: Read) -> tuple[str, Answer]:
    for _ in range(MAX_REDIRECTS + 1):
        answer = await fetcher.get(url, read)
        if answer.redirect_to is None:
            return url, answer
        url = answer.redirect_to
    raise SiteError(f"{url} cannot be opened: it keeps redirecting.")
