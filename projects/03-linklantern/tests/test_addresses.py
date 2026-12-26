import pytest

from linklantern.addresses import host_of, parse_start, resolve
from linklantern.errors import AddressError

PAGE = "http://site.test/shop/tea"


@pytest.mark.parametrize(
    ("written", "url", "fragment"),
    [
        ("cups", "http://site.test/shop/cups", ""),
        ("/cups", "http://site.test/cups", ""),
        ("../cups", "http://site.test/cups", ""),
        ("?page=2", "http://site.test/shop/tea?page=2", ""),
        ("#green", PAGE, "green"),
        ("#caf%C3%A9", PAGE, "café"),
        ("//other.test", "http://other.test/", ""),
        ("  HTTP://Site.TEST:80/a b ", "http://site.test/a%20b", ""),
        ("https://site.test:443", "https://site.test/", ""),
        ("https://site.test:8443/x", "https://site.test:8443/x", ""),
        ("", PAGE, ""),
    ],
)
def test_links_get_one_standard_form(written, url, fragment):
    assert resolve(PAGE, written) == (url, fragment)


@pytest.mark.parametrize("written", ["mailto:a@b.test", "tel:123", "javascript:void(0)", "data:,x"])
def test_links_that_lead_to_no_website_are_left_out(written):
    assert resolve(PAGE, written) is None


@pytest.mark.parametrize(
    "written", ["http://[bad", "https://", "http://a.test:99999/", "http://a:b/"]
)
def test_impossible_addresses(written):
    with pytest.raises(AddressError):
        resolve(PAGE, written)


def test_start_address():
    assert parse_start(" example.com ") == "https://example.com/"
    assert parse_start("http://localhost:8000/a#b") == "http://localhost:8000/a"
    for wrong in ("", "ftp://example.com"):
        with pytest.raises(AddressError):
            parse_start(wrong)


def test_host_includes_the_port_but_not_a_password():
    assert host_of("http://me:secret@site.test:8000/a") == "site.test:8000"
