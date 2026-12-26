"""Turns the many ways to write a web address into one standard form.

``/about``, ``about`` and ``HTTP://Example.com:80/about`` can all mean the same
page. Without a standard form, that page would be requested several times.
"""

from urllib.parse import unquote, urldefrag, urljoin, urlsplit

import httpx

from linklantern.errors import AddressError


def resolve(base: str, written: str) -> tuple[str, str] | None:
    """Return the full address and the fragment of a link found on the page ``base``.

    Links that do not lead to a website, such as ``mailto:``, give None.
    """
    try:
        joined, fragment = urldefrag(urljoin(base, written.strip()))
        parts = urlsplit(joined)
        if parts.scheme not in ("http", "https"):
            return None
        _ = parts.port  # reading it raises ValueError when the number is impossible
        url = httpx.URL(joined)
    except (ValueError, httpx.InvalidURL) as error:
        raise AddressError(f"{written.strip()} is not a valid address") from error
    if not url.host:
        raise AddressError(f"{written.strip()} has no website name")
    if url.path == "/":
        url = url.copy_with(path="/")  # writes the / that "http://example.com" leaves out
    return str(url), unquote(fragment)


def parse_start(typed: str) -> str:
    """Read the address typed by the user, who may leave out ``https://``."""
    text = typed.strip()
    if "://" not in text:
        text = f"https://{text}"
    found = resolve(text, text)
    if found is None:
        raise AddressError(f"{typed} is not a web address. It should start with https://")
    return found[0]


def host_of(url: str) -> str:
    """The website name and port. Pages with the same one belong to the same site."""
    return urlsplit(url).netloc.rpartition("@")[2]
