"""Reads the links and anchors out of the HTML of one page."""

import re
from html.parser import HTMLParser

from linklantern.addresses import resolve
from linklantern.errors import AddressError
from linklantern.models import Link

# Which attributes hold an address, and what to call the thing it leads to.
ADDRESS_ATTRIBUTES = {
    "a": ("href", "link"),
    "area": ("href", "link"),
    "link": ("href", "page resource"),
    "script": ("src", "script"),
    "img": ("src", "image"),
    "source": ("src", "media"),
    "audio": ("src", "media"),
    "video": ("src", "media"),
    "iframe": ("src", "embedded page"),
}

# These only prepare a connection to a server. There is no file behind them.
CONNECTION_HINTS = {"preconnect", "dns-prefetch"}

# One entry of srcset="small.jpg 480w, large.jpg 1080w".
SRCSET_ENTRY = re.compile(r"([^\s,]\S*[^\s,])(?:\s+[\d.]+[wxh])?\s*(?:,|$)")


class PageReader(HTMLParser):
    """Collects links while Python's own parser walks through the HTML."""

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url
        self.links: list[Link] = []
        self.anchors: set[str] = set()
        self.invalid: dict[str, str] = {}  # addresses that make no sense, and why
        self._base = url

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Called by HTMLParser for every opening tag."""
        values = {name: value for name, value in attrs if value is not None}
        if "id" in values:
            self.anchors.add(values["id"])
        if tag == "a" and "name" in values:  # the old way to write an anchor
            self.anchors.add(values["name"])

        if tag == "base" and "href" in values:
            self._use_base(values["href"])
        if tag == "link" and CONNECTION_HINTS & set(values.get("rel", "").lower().split()):
            return
        if tag in ADDRESS_ATTRIBUTES:
            attribute, kind = ADDRESS_ATTRIBUTES[tag]
            if attribute in values:
                self._add(values[attribute], kind)
        if tag in ("img", "source"):
            for address in SRCSET_ENTRY.findall(values.get("srcset", "")):
                self._add(address, "image")

    def _use_base(self, written: str) -> None:
        """Follow <base href>, which changes what the links on a page are relative to."""
        try:
            found = resolve(self.url, written)
        except AddressError:
            return  # browsers ignore a base they cannot use, too
        if found:
            self._base = found[0]

    def _add(self, written: str, kind: str) -> None:
        line = self.getpos()[0]
        try:
            found = resolve(self._base, written)
        except AddressError as error:
            self.invalid[written] = str(error)
            self.links.append(Link(self.url, line, kind, written))
            return
        if found:
            url, fragment = found
            self.links.append(Link(self.url, line, kind, url, fragment))


def read_page(url: str, html: str) -> PageReader:
    reader = PageReader(url)
    try:
        reader.feed(html)
        reader.close()
    except AssertionError:
        # Older Python versions give up at a malformed "<![". Keep what was found before it.
        pass
    return reader
