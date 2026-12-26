"""Checks whole pretend websites, from the first request to the report."""

import asyncio

import httpx
import pytest

from linklantern.errors import SiteError
from linklantern.fetcher import Fetcher
from linklantern.site import open_site

from .conftest import HOME, page, problems, redirect


def test_follows_links_and_reports_every_place(web):
    web[HOME] = page('<a href="/a">A</a>\n<a href="/gone">Gone</a>')
    web[f"{HOME}a"] = page('<a href="/">Home</a> <a href="/gone">Gone</a>')
    report = web.crawl()
    assert (report.pages, report.addresses) == (2, 3)
    assert problems(report) == {f"{HOME}gone": ("broken", "404 Not Found")}
    assert [(place.page, place.line) for place in report.findings[0].places] == [
        (HOME, 2),
        (f"{HOME}a", 1),
    ]


def test_every_address_is_requested_once(web):
    web[HOME] = page('<a href="/a"><a href="a#x"><a href="HTTP://SITE.TEST:80/a">')
    web[f"{HOME}a"] = page('<p id="x"><a href="/a"><a href="/">')
    assert web.crawl().findings == ()
    assert web.requests.count(f"{HOME}a") == 1


def test_other_websites_are_checked_but_not_searched(web):
    web[HOME] = page('<a href="http://other.test/"><a href="http://other.test/bad">')
    web["http://other.test/"] = page('<a href="/deeper">')
    report = web.crawl()
    assert problems(report) == {"http://other.test/bad": ("broken", "404 Not Found")}
    assert "http://other.test/deeper" not in web.requests


def test_anchors(web):
    web[HOME] = page(
        '<h1 id="here"><a href="#here"><a href="#"><a href="#top"><a href="#/route">'
        '<a href="#:~:text=hi"><a href="#lost"><a href="http://other.test/#unknown">'
    )
    web["http://other.test/"] = page("")
    reason = 'the page has no part called "lost"'
    assert problems(web.crawl()) == {f"{HOME}#lost": ("broken", reason)}


def test_redirects(web):
    web[HOME] = page('<a href="/old#x"><a href="/temp"><a href="/lost"><a href="/loop">')
    web[f"{HOME}old"] = redirect("/new")
    web[f"{HOME}temp"] = redirect("/new", 302)
    web[f"{HOME}lost"] = redirect("/gone")
    web[f"{HOME}loop"] = redirect("/loop2")
    web[f"{HOME}loop2"] = redirect("/loop")
    web[f"{HOME}new"] = page('<p id="x">')
    assert problems(web.crawl()) == {
        f"{HOME}old#x": ("moved", f"has moved to {HOME}new"),
        f"{HOME}lost": ("broken", f"leads to {HOME}gone: 404 Not Found"),
        f"{HOME}loop": ("broken", "redirects in a circle"),
    }


def test_redirects_without_end_are_stopped(web):
    web[HOME] = page('<a href="/n?0">')
    for number in range(30):
        web[f"{HOME}n?{number}"] = redirect(f"/n?{number + 1}", 302)
    [(verdict, reason)] = problems(web.crawl()).values()
    assert verdict == "broken"
    assert "redirects more than 10 times" in reason
    assert len(web.requests) < 20


@pytest.mark.parametrize(
    ("status", "verdict"),
    [
        (204, None),
        (304, "unclear"),
        (403, "unclear"),
        (999, "unclear"),
        (410, "broken"),
        (500, "broken"),
        (599, "broken"),
    ],
)
def test_verdict_for_each_kind_of_answer(web, status, verdict):
    web[HOME] = page('<a href="/x">')
    web[f"{HOME}x"] = httpx.Response(status)
    found = problems(web.crawl())
    assert (found[f"{HOME}x"][0] if found else None) == verdict


def test_robots_txt_is_respected(web):
    web[f"{HOME}robots.txt"] = httpx.Response(200, text="User-agent: *\nDisallow: /private")
    web[HOME] = page('<a href="/private/a"><a href="/open">')
    web[f"{HOME}open"] = redirect("/private/b", 302)
    found = problems(web.crawl())
    assert found[f"{HOME}private/a"][0] == "skipped"
    assert found[f"{HOME}open"][0] == "skipped"
    assert not [url for url in web.requests if "private" in url]


def test_crawl_delay_is_read_from_robots_txt(web):
    robots = "User-agent: LinkLantern\nCrawl-delay: 3"
    web[f"{HOME}robots.txt"] = httpx.Response(200, text=robots)
    web[HOME] = page("")

    async def open_it():
        async with httpx.AsyncClient(transport=web.transport) as client:
            return await open_site(Fetcher(client), HOME)

    assert asyncio.run(open_it()).delay == 3


def test_page_limit(web):
    web[HOME] = page('<a href="/a"><a href="/b">')
    web[f"{HOME}a"] = page('<a href="/deep">')
    web[f"{HOME}b"] = page('<a href="/deep">')
    report = web.crawl(max_pages=1)
    assert report.pages == 1
    assert report.unread == (f"{HOME}a", f"{HOME}b")
    assert f"{HOME}deep" not in web.requests


@pytest.mark.parametrize(("host", "busiest"), [("site.test", 5), ("other.test", 2)])
def test_limits_on_simultaneous_requests(web, host, busiest):
    web.delay = 0.01
    web[HOME] = page("".join(f'<a href="http://{host}/{number}">' for number in range(20)))
    web.crawl(at_once=5)
    assert web.busiest[host] == busiest


def test_internal_only_and_ignore(web):
    web[HOME] = page(
        '<a href="http://other.test/"><a href="/old/x"><a href="/bad"><a href="http://[wrong">'
    )
    report = web.crawl(internal_only=True, ignore=("*/old/*",))
    assert set(problems(report)) == {f"{HOME}bad", "http://[wrong"}
    assert not [url for url in web.requests if "other" in url or "old" in url]


def test_internal_only_does_not_follow_redirects_to_other_websites(web):
    web[HOME] = page('<a href="/shop">')
    web[f"{HOME}shop"] = redirect("http://other.test/")
    assert problems(web.crawl(internal_only=True)) == {}
    assert "http://other.test/" not in web.requests


def test_start_may_redirect_to_another_name(web):
    web["http://short.test/"] = redirect("http://www.long.test/")
    web["http://www.long.test/"] = page('<a href="/a">')
    web["http://www.long.test/a"] = page("")
    assert web.crawl("http://short.test/").pages == 2


@pytest.mark.parametrize(
    ("home", "robots", "message"),
    [
        (httpx.Response(404), httpx.Response(404), "answered 404"),
        (httpx.RemoteProtocolError("x"), httpx.Response(404), "the connection failed"),
        (httpx.Response(200, text="plain"), httpx.Response(404), "not a web page"),
        (redirect("/"), httpx.Response(404), "keeps redirecting"),
        (page(""), httpx.Response(500), "unclear what the site allows"),
        (page(""), httpx.Response(200, text="User-agent: *\nDisallow: /"), "not to visit"),
    ],
)
def test_sites_that_cannot_be_checked(web, home, robots, message):
    web[HOME] = home
    web[f"{HOME}robots.txt"] = robots
    with pytest.raises(SiteError, match=message):
        web.crawl()
