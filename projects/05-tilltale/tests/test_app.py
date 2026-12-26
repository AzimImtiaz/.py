"""Runs the whole program and looks at the report it writes."""

import base64
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from tilltale import cli
from tilltale.wording import format_money

SAMPLE = Path(__file__).parent.parent / "examples" / "coffee_shop.csv"


def charts_in(html: str) -> list[str]:
    """The text inside each chart. Parsing also proves that the SVG is valid."""
    images = re.findall(r'src="data:image/svg\+xml;base64,([^"]+)"', html)
    return ["|".join(ElementTree.fromstring(base64.b64decode(i)).itertext()) for i in images]


@pytest.fixture
def report(tmp_path):
    """Return a function that runs TillTale and gives back the HTML."""

    def run(source: Path, *options: str) -> str:
        target = tmp_path / "out.html"
        assert cli.main([str(source), "-o", str(target), *options]) == 0
        return target.read_text(encoding="utf-8")

    return run


def test_sample_file(report, capsys):
    html = report(SAMPLE)
    assert "$5,040.10 revenue from 1,016 rows, 2025-01-02 to 2025-08-17" in capsys.readouterr().out
    assert "$5,040.10" in html
    assert "The date is not valid: 1" in html
    trend, products, weekdays = charts_in(html)
    assert "The file covers only part of this month" in trend
    assert "Latte" in products
    assert "Sat" in weekdays


def test_same_file_gives_the_same_report(report):
    assert report(SAMPLE) == report(SAMPLE)


def test_text_from_the_file_cannot_act_as_html(report, write):
    html = report(write("2026-01-05,<script>alert(1)</script>,1,2", "x,<img src=x>,1,2"))
    assert "<script>" not in html
    assert "<img src=x>" not in html
    assert "&lt;script&gt;" in html


def test_unusual_names_reach_the_chart(report, write):
    names = ["$5 cup & $3 lid", "চা", "A name that is far too long to fit beside a bar"]
    html = report(write(*(f"2026-01-05,{name},1,2" for name in names)))
    chart = charts_in(html)[1]
    assert "$5 cup & $3 lid" in chart
    assert "চা" in chart
    assert "A name that is far too long t…" in chart
    assert names[2] in html


def test_small_amounts_keep_their_cents_in_charts(report, write):
    small = report(write("2026-01-05,Tea,1,2.40"))
    large = report(write("2026-01-05,Tea,1,240.40"))
    assert "2.40" in charts_in(small)[1]
    assert "240.40" not in charts_in(large)[1]


def test_smallest_file_leaves_sections_out(report, write):
    html = report(write("2026-01-05,Tea,-1,2"), "--currency", "kr")
    assert "-kr 2.00" in html
    assert "Average day" not in html
    assert "Biggest changes" not in html
    assert "Rows that are left out" not in html


def test_options_reach_the_calculation(report, write):
    rows = ["03/04/2026,Tea,1,2", "03/04/2026,Tea,1,2"]
    html = report(
        write(*rows, heading="Paid on,product,quantity,price"),
        *("--dates", "day-first", "--column", "date=Paid on", "--drop-repeats"),
    )
    assert "2026-04-03 to 2026-04-03" in html
    assert "The row is a copy of an earlier row: 1" in html


def test_default_name_and_replacing_an_older_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main([str(SAMPLE)]) == cli.main([str(SAMPLE)]) == 0
    assert [path.name for path in tmp_path.iterdir()] == ["coffee_shop-report.html"]


def test_other_files_are_never_replaced(write, capsys):
    source = write("2026-01-05,Tea,1,2")
    before = source.read_bytes()
    assert cli.main([str(source), "-o", str(source)]) == 1
    assert "is not a TillTale report" in capsys.readouterr().err
    assert source.read_bytes() == before


def test_impossible_targets_are_explained(tmp_path, capsys):
    assert cli.main([str(SAMPLE), "-o", str(tmp_path / "missing" / "a.html")]) == 1
    assert "There is no folder" in capsys.readouterr().err
    assert cli.main([str(SAMPLE), "-o", str(tmp_path)]) == 1
    assert "Cannot write" in capsys.readouterr().err


def test_wrong_column_option_is_explained(capsys):
    with pytest.raises(SystemExit):
        cli.main([str(SAMPLE), "--column", "colour=Red"])
    assert "NAME=HEADING" in capsys.readouterr().err


def test_runs_as_a_program(tmp_path):
    command = [sys.executable, "-m", "tilltale", str(tmp_path / "nothing.csv")]
    done = subprocess.run(command, capture_output=True, text=True, cwd=SAMPLE.parent.parent)
    assert done.returncode == 1
    assert done.stderr.startswith("Error: Cannot read")


@pytest.mark.parametrize(
    ("cents", "currency", "decimals", "expected"),
    [
        (-123450, "$", 2, "-$1,234.50"),
        (500, "Rs.", 2, "Rs. 5.00"),
        (-20, "€", 0, "€0"),
        (0, "", 2, "0.00"),
    ],
)
def test_money(cents, currency, decimals, expected):
    assert format_money(cents, currency, decimals) == expected
