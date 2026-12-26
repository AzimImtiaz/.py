import asyncio
import socket
import ssl

import httpx
import pytest

from linklantern import fetcher as fetcher_module
from linklantern.fetcher import Fetcher, Gate, Read

from .conftest import HOME, page, redirect


@pytest.fixture
def get(web):
    """Request one address without really waiting. The waiting times go to ``get.waits``."""

    def _get(read=Read.STATUS, **options):
        async def run():
            async with httpx.AsyncClient(transport=web.transport, timeout=None) as client:
                return await Fetcher(client, sleep=note_wait, **options).get(HOME, read)

        return asyncio.run(run())

    async def note_wait(seconds):
        if seconds:
            _get.waits.append(seconds)

    _get.waits = []
    return _get


def test_only_wanted_text_is_downloaded(web, get):
    web[HOME] = lambda request: page("hello")
    assert get().text is None
    assert get(Read.PAGES).text == "hello"
    web[HOME] = lambda request: httpx.Response(200, text="plain")
    assert get(Read.PAGES).text is None
    assert get(Read.ANYTHING).text == "plain"


def test_huge_pages_are_not_kept(web, get, monkeypatch):
    monkeypatch.setattr(fetcher_module, "MAX_TEXT_BYTES", 3)
    web[HOME] = page("hello")
    answer = get(Read.PAGES)
    assert answer.is_page
    assert answer.text is None


def test_a_busy_site_is_asked_once_more(web, get):
    web[HOME] = [httpx.Response(503, headers={"Retry-After": "7"}), httpx.Response(200)]
    assert get().status == 200
    assert get.waits == [pytest.approx(7, abs=0.5)]


@pytest.mark.parametrize(("header", "wait"), [("9999", 30), ("Fri, 01 Jan 2027", 1)])
def test_waiting_times_are_limited(web, get, header, wait):
    web[HOME] = httpx.Response(429, headers={"Retry-After": header})
    assert get().status == 429
    assert get.waits == [pytest.approx(wait, abs=0.5)]
    assert len(web.requests) == 2


def test_missing_pages_are_not_asked_again(web, get):
    assert get().status == 404
    assert len(web.requests) == 1


def test_time_limit(web, get):
    web.delay = 5
    assert get(timeout=0.01).error == "no answer within 0.01 seconds"
    assert len(web.requests) == 2


def certificate_error() -> ssl.SSLCertVerificationError:
    error = ssl.SSLCertVerificationError()
    error.verify_message = "expired"
    return error


@pytest.mark.parametrize(
    ("cause", "message", "requests"),
    [
        (socket.gaierror("x"), "no website with this name", 1),
        (certificate_error(), "certificate is not valid (expired)", 1),
        (ConnectionRefusedError(), "refused or failed", 2),
    ],
)
def test_connection_problems_are_explained(web, get, cause, message, requests):
    error = httpx.ConnectError("failed")
    error.__cause__ = cause
    web[HOME] = error
    assert message in get().error
    assert len(web.requests) == requests


def test_other_failures(web, get):
    web[HOME] = httpx.ProxyError("403")
    assert "proxy" in get().error
    web[HOME] = httpx.RemoteProtocolError("nonsense")
    assert "RemoteProtocolError" in get().error


def test_redirects_are_reported_and_not_followed(web, get):
    web[HOME] = redirect("/new", 308)
    answer = get()
    assert (answer.status, answer.redirect_to) == (308, "http://site.test/new")
    web[HOME] = redirect("app://open")
    assert get().redirect_to is None
    web[HOME] = redirect("http://site.test:99999/")
    assert get().error
    web[HOME] = httpx.Response(304)
    assert get().status == 304


def test_gate_spreads_requests_over_time():
    gate = Gate(at_once=5, delay=2)
    assert [gate.seconds_to_wait(now) for now in (100, 100, 101, 110)] == [0, 2, 3, 0]


def test_a_pause_holds_back_every_request_to_the_site():
    gate = Gate(at_once=5)
    gate.pause(now=100, seconds=7)
    gate.pause(now=101, seconds=1)  # a shorter pause does not end a longer one
    assert [gate.seconds_to_wait(now) for now in (102, 103, 110)] == [5, 4, 0]
