# EvenTab

EvenTab is a small web app for groups that share costs, such as a trip or a flat. You
enter who paid for what, and it shows the few payments that make everyone even. It runs
on your own computer and keeps its data in one file.

New to the code? Start with the [learning guide](LEARNING_GUIDE.md).

![The page of a group, with suggested payments, balances and expenses](docs/group.png)

## Getting started

You need Python 3.11 or newer.

```bash
cd projects/04-eventab
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Try it with a sample group. All changes are forgotten when you stop it:

```bash
python -m eventab --demo
```

Open <http://127.0.0.1:8000> in your browser, and press Ctrl+C in the terminal to stop.
To keep your own groups, start it without `--demo`.

| Option | What it does |
| --- | --- |
| `--demo` | Starts with a sample group in a temporary database |
| `--db FILE` | Uses another database file (default: `.eventab/eventab.db` in your home folder) |
| `--port N` | Uses another port, if 8000 is taken |

To make a backup, stop EvenTab and copy the database file.

## What you can do

- Create groups, each with its own currency sign
- Add expenses that are shared equally, or by parts: someone with 2 parts pays twice as much as someone with 1, and 0 leaves a person out
- See what each person paid, their own share and their balance
- Get suggested payments, and record them once they are made, in full or partly
- Correct or delete expenses, rename or add people, and remove people who are not part of anything yet

## How it works

```text
cli.py              reads the options and starts the web server
  app.py            builds the app: settings, protection, error pages
    views.py        one function per page: load, check, save, show
      forms.py      checks what was typed and turns it into data
      splitting.py  shares, balances and suggested payments
      storage.py    all SQL queries
        database.py opens the file and creates the tables
templates/          the HTML pages
static/style.css    the design, light and dark
```

`models.py` (data classes), `money.py` and `errors.py` are used in several places.
`demo.py` holds the sample group.

Decisions worth knowing:

- **Balances are never stored.** The database only holds what happened: expenses, parts and payments. Balances are calculated each time a page opens, so they cannot disagree with the expenses after an edit.
- **Shares add up to the cent.** 10.00 between three people is 3.34, 3.33 and 3.33. Every share is rounded down, and the cents left over go to those who lost the most by rounding.
- **Suggested payments: largest first.** The person who owes the most pays the person who is owed the most, again and again. A group of N people never needs more than N - 1 payments. It is not always the lowest possible number, see the limitations.
- **A page loads its whole group.** One `Group` object holds everything the page needs. An expense is looked up inside it, so an address that mixes two groups gives "not found".
- **Forms are checked on the server.** The browser checks some fields too, but that can be bypassed. All mistakes are shown at once, and what was typed is kept.
- **No JavaScript.** Plain forms and links are enough here, so the security policy of the pages can forbid scripts completely.

### Security

EvenTab has no login, because it only accepts connections from the same computer. A
website in your browser could still try to reach it, so:

- Forms sent by other websites are refused, based on the `Sec-Fetch-Site` and `Origin` headers that browsers add
- Requests for any host name except `127.0.0.1` and `localhost` are refused
- Typed text is escaped by the templates, and SQL values are always passed as parameters

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=eventab --cov-branch   # with coverage
ruff check .                                  # code style
```

There are 81 tests, covering 99% of the code. Most send forms and read pages through
Flask's test client. One settles 300 random groups and checks that everyone ends at
exactly zero, and one starts the real server. GitHub Actions runs them on Windows and
Linux with Python 3.11, 3.12 and 3.13.

## Limitations

- For one person on one computer. Sharing it on a network or the internet would need logins and HTTPS first.
- The suggested payments are not always the fewest possible. With balances of +6, +5, -5, -3 and -3 it suggests four payments, although three are enough. Finding the minimum gets very slow for large groups.
- When an equal split leaves cents over, they go to the first people in the list. Over many expenses these people pay a few cents more.
- One currency per group, without conversion. Amounts always have two decimals, which does not suit currencies such as the yen.
- If the same expense is edited in two windows, the last save wins.
- macOS is not tested.
