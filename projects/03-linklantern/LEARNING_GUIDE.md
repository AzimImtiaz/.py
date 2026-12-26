# Learning guide: LinkLantern

This guide builds on the ones for [SliceDesk](../01-slicedesk/LEARNING_GUIDE.md) and
[TidyTrail](../02-tidytrail/LEARNING_GUIDE.md). Here you learn how programs talk to
websites, and how to do many things at the same time.

Run the practice site first, so you can compare what you read with a real result:

```bash
python -m linklantern demo
```

## 1. What is new compared with TidyTrail

| TidyTrail | LinkLantern |
| --- | --- |
| Works with files on your disk | Works with other people's servers |
| One thing after another | Many things at the same time |
| A failure is rare | A failure is normal, and finding it is the job |
| Reads formats made for programs (TOML, JSON) | Reads HTML, which is often untidy |

## 2. Request and answer

When you open a page, your browser sends a **request** to a server, and the server sends
back an answer (a **response**). Python can do the same:

```python
>>> import httpx
>>> response = httpx.get("https://example.com")
>>> response.status_code
200
>>> response.headers["Content-Type"]
'text/html'
```

The **status code** says how it went:

| Code | Meaning |
| --- | --- |
| 200 to 299 | It worked |
| 300 to 399 | Look somewhere else (a redirect) |
| 400 to 499 | The request is wrong. 404 means "there is no such page" |
| 500 to 599 | The server has a problem |

`judge_answer` in `findings.py` is this table written as code.

## 3. Waiting is the slow part

A computer can read a page in a thousandth of a second, but the answer from a server may
take a hundred times longer. A normal program does nothing while it waits.

Think of a cook with eight pots. Nobody cooks one pot, waits, and then starts the next.
The cook starts all of them and goes to whichever needs attention. In Python this is
called **asyncio**. See the difference yourself:

```bash
python -m linklantern demo --at-once 1
python -m linklantern demo --at-once 8
```

On the machine this was built on, the first took 1.8 seconds and the second 0.7. It is
not eight times faster, because the first page must be read before the others are known.

## 4. `async` and `await`

```python
async def _visit(self, url: str, redirects: int) -> None:
    ...
    answer = await self._fetcher.get(url, wanted)
```

- `async def` makes a function that can pause.
- `await` marks the place where it pauses: "wake me when the answer is here, and let
  others work until then".

There is still only one cook. Only one piece of code runs at any moment, and it can only
change at an `await`. That makes this short piece of code safe:

```python
if url not in self._crawl.requested:
    self._crawl.requested.add(url)
    self._tasks.create_task(self._visit(url, redirects))
```

There is no `await` between checking and adding, so no other task can add the same address
in between. TidyTrail had to work around a race condition. Here it cannot happen.

## 5. Tasks: starting work without waiting for it

`create_task` starts a function and continues at once. The tasks belong to a group:

```python
async with self._tasks:
    self._request(self._site.home)
```

The `async with` block ends when every task in the group is done. A task may add new tasks,
and the group waits for those too. So the whole crawl begins with one address and ends by
itself when nothing new is found.

## 6. Walking through a website

A website is a net: pages are the knots and links are the threads. Following every thread
once is called **graph traversal**, and the recipe is short:

1. Visit a page and collect its links.
2. For each link that has not been seen yet, remember it and visit it.
3. Stop when there is nothing new.

"Remember it" is essential. Home links to Menu, and Menu links back to Home, so without a
memory the program would never stop. The memory is a **set**, because `url in requested` is
fast in a set even with many thousands of addresses.

This only works if one page has one address. `/menu`, `menu` and
`HTTP://Example.com:80/menu` can all be the same page, so `addresses.py` turns them into one
standard form first.

## 7. Being polite: semaphores

Sending 500 requests at once could overload a small website. A **semaphore** is like a
cloakroom with a fixed number of hooks. If all are taken, you wait until one is free:

```python
self._total = asyncio.Semaphore(at_once)
...
async with self._total:
    answer = await self._try(url, read)
```

Politeness here also means:

- reading `robots.txt`, a file in which a site says what programs may visit
- pausing all requests to a server that answers "429 Too Many Requests" (`Gate.pause`)
- saying who you are, in the `User-Agent` header

## 8. Reading HTML by extending a class

Python has a parser that walks through HTML. It calls the method `handle_starttag` for
every opening tag, and that method does nothing. We make our own version of the class and
replace the method:

```python
class PageReader(HTMLParser):
    def handle_starttag(self, tag, attrs):
        ...
```

`class PageReader(HTMLParser)` means "everything HTMLParser can do, plus my changes". This
is **inheritance**. The practice site uses it as well: `DemoHandler` in `demo_site.py`
replaces `do_GET`.

Why not search the text for `href=`? Because that would also find links in comments and
scripts. `test_things_that_are_not_links` shows such cases.

## 9. Failures as results

In SliceDesk and TidyTrail, a problem raised an exception. In LinkLantern a broken link is
what we are looking for, so `Fetcher.get` never raises for it. It returns an `Answer` with a
status or an error text, and the crawl continues.

Exceptions are still used when the check cannot go on, for example when the start page does
not open. A useful question is: "Can the program carry on with its job?" If yes, return a
result. If no, raise.

## 10. Follow one link through the code

The practice site has `<a href="/old-contact">Contact</a>` on its home page.

1. `page.py`: `handle_starttag` finds the link on line 12.
2. `addresses.py`: `resolve` makes the full address.
3. `crawler.py`: `_request` sees that it is new and starts a task.
4. `fetcher.py`: `get` receives status 301, "moved permanently", to `/contact`.
5. `crawler.py`: `_visit` stores that answer and requests `/contact`, which answers 200.
6. `findings.py`: `judge` follows 301 to 200 and gives the verdict "moved".
7. `screen.py`: `show_report` prints it under "Moved".

## 11. Testing without the internet

Real websites change and sometimes fail, so tests that use them would fail for no good
reason. `FakeWeb` in `tests/conftest.py` pretends to be the internet. It is a dictionary of
addresses and answers:

```python
web[HOME] = page('<a href="/a"><a href="/b">')
web[f"{HOME}a"] = page("")
```

Everything not in the dictionary answers 404. Rare cases, such as an expired certificate,
are now easy to test. The program does not notice the difference, because httpx lets you
replace the part that uses the network (its **transport**).

One test found a real mistake: an invisible character in an address was copied into the
report. Trying odd addresses by hand found another: port 99999 made the program crash.

## Exercises

Try these in order. Work on a copy or a new branch so you can always go back.

1. **Easy:** add a new page with a broken link to `demo_site.py` and run the demo.
2. **Easy:** change the advice for "Unclear" in `wording.py`. Where does it appear?
3. **Medium:** also check `<embed src="...">`. Hint: one line in `page.py`, and a test.
4. **Medium:** add `.csv` as a report format. Hint: look at `WRITERS` in `export.py`.
5. **Hard:** warn about pages that took longer than two seconds to answer.

## Words to remember

| Word | Meaning |
| --- | --- |
| Request, response | A question to a server, and its answer |
| Status code | A number that says how a request went |
| Header | Extra information sent with a request or response |
| Redirect | An answer that says "look at this address instead" |
| Crawler | A program that goes from page to page by following links |
| Concurrency | Making progress on several things during the same time |
| Semaphore | A limit on how many tasks may do something at once |
| Inheritance | Making a class that extends another one |
