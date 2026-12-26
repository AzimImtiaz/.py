# LinkLantern

LinkLantern walks through a website, page by page, and finds the links that do not
work: missing pages and images, wrong `#sections`, expired certificates, and
redirects that go in circles. For each one it names the page and the line in the
HTML, so it can be fixed.

New to the code? Start with the [learning guide](LEARNING_GUIDE.md).

![A saved report that lists broken addresses and where each one is used](docs/report.png)

## Getting started

You need Python 3.11 or newer.

```bash
cd projects/03-linklantern
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Try it on the built-in practice site. It runs on your own computer, works without
internet, and has mistakes on purpose:

```bash
python -m linklantern demo
```

Then check a real website, and save the result as a web page:

```bash
python -m linklantern check https://example.com --report report.html
```

Please check your own websites, or ones where you have permission. A check requests
every page it can find.

## Example

A shortened result for the practice site:

```text
Broken (5)  These do not work and should be fixed.
  http://127.0.0.1:39713/images/cake.png
    404 Not Found
    image on http://127.0.0.1:39713/menu, line 7
  http://127.0.0.1:39713/menu#breakfast
    the page has no part called "breakfast"
    link on http://127.0.0.1:39713/, line 10
...
Moved (1)  These still work, but the address has changed for good.
  http://127.0.0.1:39713/old-contact
    has moved to http://127.0.0.1:39713/contact
    link on http://127.0.0.1:39713/, line 12
...
5 broken addresses. Checked 16 addresses on 5 pages in 0.7 s.
```

## What the results mean

| Result | Meaning |
| --- | --- |
| Broken | An error such as 404 or 500, no connection, or a `#section` that is not on the page |
| Moved | It works, but through a permanent redirect. Update the link |
| Unclear | The site answered, but refuses programs (401, 403, 429). Try it in a browser |
| Skipped | The site's `robots.txt` asks programs not to visit it. Listed with `--all` |

## Options

These work with both `check ADDRESS` and `demo`:

| Option | What it does |
| --- | --- |
| `--report FILE` | Saves the result as `.html` or `.json`. An existing file is replaced |
| `--all` | Shows every place that uses an address, and the skipped ones |
| `--internal-only` | Does not check links to other websites |
| `--ignore PATTERN` | Leaves out addresses, for example `--ignore "*/archive/*"`. Can be repeated |
| `--max-pages N` | Searches at most N pages for links (default 200) |
| `--at-once N` | Sends at most N requests at the same time (default 8) |
| `--timeout SECONDS` | How long to wait for one address (default 15) |

The exit code is 0 when no link is broken, 1 when some are, and 2 when the check could
not be completed. Scripts can use it, for example to stop a website from being
published with broken links. Ctrl+C stops a check and shows what was found so far.

## How it works

```text
cli.py              reads the options and starts the check
  crawler.py        goes from page to page, with one task per address
    site.py         finds the real start address and reads robots.txt
    fetcher.py      sends the requests, with limits, a time limit and one retry
    page.py         finds links and #sections in the HTML
      addresses.py  gives every address one standard form
  findings.py       decides what the answers mean
  screen.py         shows the result in the terminal
  export.py         saves it, using report_template.html
```

`models.py` (data classes), `errors.py` and `wording.py` (shared texts) are used in
several places. `demo_site.py` is the practice site.

Decisions worth knowing:

- **Collecting and judging are separate.** The crawler only stores links and answers. `findings.py` turns them into results without using the network. This also makes Ctrl+C simple: the same function judges a half-finished check.
- **Redirects are not followed inside a request.** The target is treated as another address to visit. A page that is both linked directly and reached through a redirect is therefore still requested once, and circles are easy to see.
- **Always GET, never HEAD.** A HEAD request asks for the status alone, but some servers answer it wrongly. LinkLantern sends GET and closes the connection without reading the body, unless it needs the page.
- **Two limits on requests.** One covers everything, and one covers each website. Other websites get at most two requests at a time, however many links lead to them. When a site answers 429 or 503, or not at all, every request to it pauses before the next try.
- **Results are grouped by address.** A broken link in a footer appears once, with a list of pages, and not once per page.
- **`robots.txt` applies to the site being checked.** If it cannot be read because the server fails, the check stops, because the rules are then unknown. Each link to another site is a single request, so the `robots.txt` files of other sites are not read.
- **Text from websites is not trusted.** It is escaped in the HTML report, so a page cannot place a script in it.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=linklantern --cov-branch   # with coverage
ruff check .                                      # code style
```

There are 79 tests, covering 99% of the code. None of them needs the internet: most use a
pretend one (`FakeWeb` in `tests/conftest.py`), and the rest use the practice site.
GitHub Actions runs them on Windows and Linux with Python 3.11, 3.12 and 3.13, and once
on macOS.

## Limitations

- macOS is only partly verified. All tests passed there with Python 3.11 and 3.12 on 2026-12-26. Python 3.13 was not tested that day, because GitHub had no free macOS machine.
- Links that JavaScript adds after a page has loaded are not found, because no JavaScript is run. Images named in CSS files are not found either.
- A few websites answer programs with 404 or a made-up error although the page exists. Open a surprising result in a browser before you remove the link.
- `#sections` are only checked on the site itself, not on other websites.
- Pages behind a login cannot be checked.
- `www.example.com` and `example.com` count as different websites, unless the start address redirects from one to the other.
- If your network uses a proxy server that blocks a website, its links are listed as broken, with the proxy named as the reason.
- Once `--max-pages` is reached, the remaining pages are requested but not searched for links. The report says how many.
