from html.parser import HTMLParser

from linklantern.page import read_page

URL = "http://site.test/a/"


def urls(html: str) -> list[str]:
    return [link.url for link in read_page(URL, html).links]


def test_links_know_their_line_kind_and_fragment():
    reader = read_page(URL, '<p>\n<a href="b#c">B</a>\n<img src="/i.png">')
    found = [(link.line, link.kind, link.url, link.fragment) for link in reader.links]
    assert found == [
        (2, "link", "http://site.test/a/b", "c"),
        (3, "image", "http://site.test/i.png", ""),
    ]


def test_every_supported_element():
    html = """
    <link rel="stylesheet" href="1"><script src="2"></script><area href="3">
    <video src="4"><source src="5"></video><audio src="6"></audio><iframe src="7"></iframe>
    """
    assert [url[-1] for url in urls(html)] == list("1234567")


def test_srcset_lists_several_images():
    html = '<img srcset="s.jpg 480w, /img/w_9,h_9/m.jpg 1.5x,l.jpg">'
    assert urls(html) == [f"{URL}s.jpg", "http://site.test/img/w_9,h_9/m.jpg", f"{URL}l.jpg"]


def test_things_that_are_not_links():
    html = """
    <!-- <a href="comment"> --> <script>"<a href='text'>"</script>
    <a>no address</a> <a href>empty</a> <a href="mailto:a@b.test">mail</a>
    <link rel="preconnect" href="https://fonts.test"> <link rel="DNS-Prefetch" href="//x.test">
    """
    assert urls(html) == []


def test_base_changes_relative_links():
    assert urls('<base href="/b/"><a href="c">') == ["http://site.test/b/c"]
    assert urls('<base href="http://[bad"><a href="c">') == [f"{URL}c"]


def test_anchors_come_from_ids_and_old_names():
    reader = read_page(URL, '<h2 id="one"></h2><a name="two"></a><input name="three">')
    assert reader.anchors == {"one", "two"}


def test_invalid_address_is_kept_as_written():
    reader = read_page(URL, '<a href="http://[bad">')
    assert reader.links[0].url == "http://[bad"
    assert "not a valid address" in reader.invalid["http://[bad"]


def test_html_that_older_python_versions_give_up_on(monkeypatch):
    def give_up(self):
        raise AssertionError

    monkeypatch.setattr(HTMLParser, "close", give_up)
    assert urls('<a href="b">') == [f"{URL}b"]
