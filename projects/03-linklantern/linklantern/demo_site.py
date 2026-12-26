"""A small website with deliberate mistakes. It runs on this computer, without internet."""

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Real websites need time to answer. This makes the effect of --at-once visible.
ANSWER_TIME = 0.1

FOOTER = '<footer><a href="/">Home</a> <a href="/imprint">Imprint</a></footer>'

PAGES = {
    "/": """<!DOCTYPE html>
<html lang="en">
<head><title>Lantern Café</title><link rel="stylesheet" href="/style.css"></head>
<body>
<h1>Lantern Café</h1>
<img src="/images/front.png" alt="Our front door">
<ul>
  <li><a href="/menu">Menu</a></li>
  <li><a href="/menu#desserts">Desserts</a></li>
  <li><a href="/menu#breakfast">Breakfast</a></li>
  <li><a href="/news/">News</a></li>
  <li><a href="/old-contact">Contact</a></li>
  <li><a href="/staff">Staff only</a></li>
  <li><a href="mailto:hello@lantern.example">Write to us</a></li>
</ul>
""",
    "/menu": """<!DOCTYPE html>
<html lang="en">
<head><title>Menu</title></head>
<body>
<h1 id="drinks">Drinks</h1>
<h1 id="desserts">Desserts</h1>
<img src="/images/cake.png" alt="Chocolate cake">
<a href="/menu.pdf">Printable menu</a>
""",
    "/news/": """<!DOCTYPE html>
<html lang="en">
<head><title>News</title></head>
<body>
<a href="summer">Summer opening hours</a>
<a href="winter">Winter opening hours</a>
<a href="/shop">Our new shop</a>
<a href="/private/plans">Our plans</a>
""",
    "/news/summer": '<title>Summer</title>\n<p>Open until 22:00.</p>\n<a href="./">All news</a>\n',
    "/contact": "<title>Contact</title>\n<h1>Contact</h1>\n",
}

FILES = {
    "/robots.txt": ("text/plain", b"User-agent: *\nDisallow: /private/\n"),
    "/style.css": ("text/css", b"body { font-family: sans-serif }"),
    "/images/front.png": ("image/png", b""),
    "/menu.pdf": ("application/pdf", b""),
}

REDIRECTS = {
    "/old-contact": (301, "/contact"),
    "/shop": (302, "/shop/closed"),
    "/shop/closed": (302, "/shop"),
}


class DemoHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        """Called by the server for every request. The base class chooses this name."""
        time.sleep(ANSWER_TIME)
        if self.path in PAGES:
            html = f"{PAGES[self.path]}{FOOTER}\n"
            self._answer(200, "text/html; charset=utf-8", html.encode())
        elif self.path in FILES:
            self._answer(200, *FILES[self.path])
        elif self.path in REDIRECTS:
            status, target = REDIRECTS[self.path]
            self._answer(status, "text/plain", b"", Location=target)
        elif self.path == "/staff":
            self._answer(403, "text/plain", b"Staff only")
        else:
            self._answer(404, "text/plain", b"Not found")

    def _answer(self, status: int, content_type: str, body: bytes, **headers: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        """Stay silent. The base class prints a line for every request."""


@contextmanager
def running_demo() -> Iterator[str]:
    """Run the site while a ``with`` block is active, and give its address."""
    # Only this computer can reach 127.0.0.1. Port 0 means "any free port".
    server = ThreadingHTTPServer(("127.0.0.1", 0), DemoHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
