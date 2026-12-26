"""Requests addresses politely: a few at a time, with a time limit and one retry."""

import asyncio
import socket
import ssl
from collections.abc import Awaitable, Callable
from enum import Enum, auto

import httpx

from linklantern import __version__
from linklantern.addresses import host_of, resolve
from linklantern.errors import AddressError
from linklantern.models import Answer

ROBOT_NAME = "LinkLantern"
HEADERS = {"User-Agent": f"{ROBOT_NAME}/{__version__} (link checker)"}

REQUESTS_PER_OTHER_SITE = 2
MAX_TEXT_BYTES = 10_000_000
ATTEMPTS = 2
RETRY_WAIT = 1.0
LONGEST_RETRY_WAIT = 30.0
TRY_AGAIN_LATER = {429, 502, 503, 504}
PAGE_TYPES = ("text/html", "application/xhtml+xml")

Sleep = Callable[[float], Awaitable[None]]


class Read(Enum):
    """How much of an answer to download. The status alone is enough for most links."""

    STATUS = auto()
    PAGES = auto()
    ANYTHING = auto()


class Gate:
    """Limits the traffic to one website."""

    def __init__(self, at_once: int, delay: float = 0) -> None:
        self.slots = asyncio.Semaphore(at_once)
        self._delay = delay
        self._next_start = 0.0

    def seconds_to_wait(self, now: float) -> float:
        """Reserve the next moment at which a request may start."""
        start = max(now, self._next_start)
        self._next_start = start + self._delay
        return start - now

    def pause(self, now: float, seconds: float) -> None:
        """Let no request start for a while, because the site has trouble answering."""
        self._next_start = max(self._next_start, now + seconds)


class Fetcher:
    def __init__(
        self,
        client: httpx.AsyncClient,
        at_once: int = 8,
        timeout: float = 15,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._client = client
        self._total = asyncio.Semaphore(at_once)
        self._timeout = timeout
        self._sleep = sleep
        self._gates: dict[str, Gate] = {}

    def set_gate(self, host: str, gate: Gate) -> None:
        self._gates[host] = gate

    async def get(self, url: str, read: Read = Read.STATUS) -> Answer:
        """Request one address. Problems are returned as an answer and never raised."""
        gate = self._gates.setdefault(host_of(url), Gate(REQUESTS_PER_OTHER_SITE))
        clock = asyncio.get_running_loop().time
        async with gate.slots:
            for attempt in range(1, ATTEMPTS + 1):
                await self._sleep(gate.seconds_to_wait(clock()))
                # Waiting happens outside this block, so a slow site cannot hold up the others.
                async with self._total:
                    answer = await self._try(url, read)
                if not answer.temporary or attempt == ATTEMPTS:
                    break
                wait = RETRY_WAIT if answer.retry_after is None else answer.retry_after
                gate.pause(clock(), min(wait, LONGEST_RETRY_WAIT))
        return answer

    async def _try(self, url: str, read: Read) -> Answer:
        try:
            async with (
                asyncio.timeout(self._timeout),
                self._client.stream("GET", url, headers=HEADERS) as response,
            ):
                return await _understand(response, read)
        except TimeoutError:
            return Answer(error=f"no answer within {self._timeout:g} seconds", temporary=True)
        except (httpx.HTTPError, httpx.InvalidURL) as error:
            return _explain(error)


async def _understand(response: httpx.Response, read: Read) -> Answer:
    status = response.status_code
    if response.has_redirect_location:
        return _understand_redirect(response)
    content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
    is_page = response.is_success and content_type in PAGE_TYPES
    wanted = read is Read.ANYTHING or (read is Read.PAGES and is_page)
    retry_after = response.headers.get("Retry-After", "")
    return Answer(
        status=status,
        temporary=status in TRY_AGAIN_LATER,
        # It may also be a date, which is rare. Then the normal waiting time is used.
        retry_after=float(retry_after) if retry_after.isdecimal() else None,
        is_page=is_page,
        text=await _download(response) if wanted else None,
    )


def _understand_redirect(response: httpx.Response) -> Answer:
    try:
        found = resolve(str(response.url), response.headers["Location"])
    except AddressError as error:
        return Answer(error=f"redirects to a wrong address: {error}")
    return Answer(status=response.status_code, redirect_to=found[0] if found else None)


async def _download(response: httpx.Response) -> str | None:
    """Return the text of an answer, or None when it is unreasonably large."""
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content += chunk
        if len(content) > MAX_TEXT_BYTES:
            return None
    return content.decode(response.encoding or "utf-8", errors="replace")


def _explain(error: Exception) -> Answer:
    """Describe a failed connection by looking for the original cause of the error."""
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ssl.SSLCertVerificationError):
            return Answer(error=f"its security certificate is not valid ({cause.verify_message})")
        if isinstance(cause, socket.gaierror):
            return Answer(error="there is no website with this name")
        cause = cause.__cause__ or cause.__context__
    if isinstance(error, httpx.ProxyError):
        return Answer(error="the proxy server of your network refused the connection")
    if isinstance(error, httpx.ConnectError):
        return Answer(error="the connection was refused or failed", temporary=True)
    return Answer(error=f"the connection failed ({type(error).__name__})", temporary=True)
