"""Runs the real program against the demo site, and checks the saved reports."""

import json
from datetime import datetime

import pytest

from linklantern import cli, demo_site
from linklantern.cli import main
from linklantern.export import to_html
from linklantern.models import Answer, Finding, Link, Place, Report, Verdict
from linklantern.wording import count


@pytest.fixture
def run(capsys, monkeypatch):
    """Run LinkLantern and return (exit code, output, error output)."""
    monkeypatch.setattr(demo_site, "ANSWER_TIME", 0)

    def _run(*args):
        code = main([str(arg) for arg in args])
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return _run


def test_demo_finds_every_deliberate_mistake(run, tmp_path):
    target = tmp_path / "report.json"
    code, out, _ = run("demo", "--report", target)
    assert code == 1
    assert "5 broken addresses. Checked 16 addresses on 5 pages" in out
    assert "... and 2 more places" in out
    assert "/private/plans" not in out

    report = json.loads(target.read_text(encoding="utf-8"))
    found = {
        (finding["verdict"], finding["url"].removeprefix(report["start"]))
        for finding in report["findings"]
    }
    assert found == {
        ("broken", "images/cake.png"),
        ("broken", "imprint"),
        ("broken", "menu#breakfast"),
        ("broken", "news/winter"),
        ("broken", "shop"),
        ("moved", "old-contact"),
        ("unclear", "staff"),
        ("skipped", "private/plans"),
    }


def test_check_uses_the_address_and_all_shows_everything(run):
    with demo_site.running_demo() as address:
        code, out, _ = run("check", address, "--all", "--max-pages", 1)
    assert code == 1
    assert f"link on {address}, line 16" in out
    assert "not searched for links" in out


def test_exit_code_is_zero_without_broken_links(run):
    patterns = ("*cake.png", "*imprint", "*menu", "*winter", "*shop")
    ignore = [part for pattern in patterns for part in ("--ignore", pattern)]
    code, out, _ = run("demo", *ignore)
    assert code == 0
    assert "0 broken addresses." in out


def test_problems_before_the_check(run, tmp_path):
    for args, message in (
        (("check", "ftp://site.test"), "is not a web address"),
        (("demo", "--report", tmp_path / "report.pdf"), "should end with"),
        (("demo", "--report", tmp_path / "missing" / "r.html"), "There is no folder"),
    ):
        code, _, err = run(*args)
        assert code == 2
        assert err.startswith("Error: ")
        assert message in err.replace("\n", " ")
    with pytest.raises(SystemExit):
        run("demo", "--at-once", "0")
    assert "usage:" in run()[1]


def test_report_that_cannot_be_written(run, tmp_path):
    (tmp_path / "folder.html").mkdir()
    code, out, err = run("demo", "--report", tmp_path / "folder.html")
    assert code == 2
    assert "5 broken addresses" in out  # the result is still shown
    assert "cannot be written" in err.replace("\n", " ")


def test_ctrl_c_shows_what_was_found_so_far(run, monkeypatch):
    async def interrupted(crawl, settings, on_progress):
        crawl.links += [Link(crawl.start, 1, "link", url) for url in ("http://a/", "http://b/")]
        crawl.answers["http://a/"] = Answer(status=404)
        on_progress(crawl)
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "crawl_site", interrupted)
    code, out, _ = run("check", "site.test")
    assert code == 2
    assert "stopped early" in out
    assert "http://a/" in out
    assert "http://b/" not in out


def report_with(*findings: Finding) -> Report:
    return Report("http://s.test/", datetime(2026, 3, 10), 1, True, 1, 1, findings, ())


def test_html_report_cannot_be_hijacked_by_a_website():
    nasty = '"><script>alert(1)</script>\u202e'
    places = (Place("http://s.test/", 1, "link"),) * 6
    html = to_html(
        report_with(
            Finding(Verdict.BROKEN, f"http://s.test/{nasty}", nasty, places),
            Finding(Verdict.BROKEN, "javascript://[bad", "not valid", places[:1]),
        )
    )
    assert "<script" not in html
    assert "\u202e" not in html
    assert 'href="javascript' not in html
    assert "Used in 6 places" in html


def test_html_report_without_problems():
    assert "Every link works." in to_html(report_with())


def test_count_uses_the_right_plural():
    assert [count(1, "address"), count(2, "address"), count(1000, "page")] == [
        "1 address",
        "2 addresses",
        "1,000 pages",
    ]
