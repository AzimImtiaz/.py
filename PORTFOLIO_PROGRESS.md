# Python portfolio progress

Target: 10 complete projects, built one at a time. Each one gets its own folder
in `projects/` and its own pull request.

**Merged: 5 of 10.**

| # | Project | Main skills shown | Status |
| --- | --- | --- | --- |
| 1 | [SliceDesk](projects/01-slicedesk/README.md): pizza shop orders and billing | Data classes, SQLite, layered design, testing | Merged |
| 2 | [TidyTrail](projects/02-tidytrail/README.md): folder organiser with undo | Files and paths, JSON and TOML, hashing, crash safety | Merged |
| 3 | [LinkLantern](projects/03-linklantern/README.md): website link checker | Web requests, asyncio, reading HTML, testing without a network | Merged |
| 4 | [EvenTab](projects/04-eventab/README.md): web app for sharing costs | Web pages and forms, checking input, splitting money, web security | Merged |
| 5 | [TillTale](projects/05-tilltale/README.md): sales reports with charts | Data analysis with pandas, cleaning messy data, charts with Matplotlib | Merged |
| 6 to 10 | Chosen one at a time | | Not started |

## Starting point

Assessed on 2026-12-26 from the four scripts in this repository.

**Level: beginner.** The basics are in place, and the next step is structure.

| Script | Shows | Next thing to learn |
| --- | --- | --- |
| `Band Name.py` | Input, output, joining text | f-strings |
| `Two digit sum.py` | Indexing text, converting types | Checking input before using it |
| `Pizza Order.py` | Nested conditions, running totals | Functions and dictionaries instead of repeated blocks |
| `Midlife Crisis.py` | Number ranges, several conditions | `elif`, so ranges cannot overlap |

Not used yet: functions, loops, lists, dictionaries, classes, files, error
handling and tests. Project 1 uses all of them, and its
[learning guide](projects/01-slicedesk/LEARNING_GUIDE.md) explains the main ones.

## Why SliceDesk came first

| Idea | Builds on | Decision |
| --- | --- | --- |
| Pizza shop orders and billing | `Pizza Order.py` and `Midlife Crisis.py`, which both calculate bills | **Chosen:** familiar problem, real business use |
| Ticket booking with age-based prices | `Midlife Crisis.py` | Similar skills, but less to report on |
| Expense tracker | General arithmetic | Useful, but very common in portfolios |

## Why TidyTrail came second

SliceDesk worked with its own data. The next step is working safely with files
that already exist, which most real programs need.

| Idea | New skills | Decision |
| --- | --- | --- |
| Folder organiser with undo | Files, settings files, hashing, recovering from crashes | **Chosen:** useful every day, and all of its core skills are new |
| Flashcard quiz | Scheduling | Mostly repeats the database and menus of Project 1 |
| Weather dashboard | Web requests | Better once files and settings are familiar |

## Why LinkLantern came third

SliceDesk and TidyTrail stay on one computer and do one thing at a time. The next step
is working with servers, which are slow and sometimes fail.

| Idea | New skills | Decision |
| --- | --- | --- |
| Website link checker | Web requests, concurrency, reading HTML, redirects | **Chosen:** useful to anyone with a website, and it can be tried without an account or internet |
| Weather dashboard | Web requests | Depends on one outside service, and has little logic of its own |
| Expense web app | Building web pages, forms | Easier to understand after learning how requests work |

## Why EvenTab came fourth

LinkLantern sent requests to websites. The next step is the other side: building one.

| Idea | New skills | Decision |
| --- | --- | --- |
| Shared costs web app | Routes, templates, forms, web security, a settling algorithm | **Chosen:** a familiar problem with real logic behind the pages |
| Personal expense web app | Routes, templates, forms | Same web skills, but little to calculate |
| Sales data analysis | Tables of data, charts | Good for a later project |

## Why TillTale came fifth

The first four projects handle one order, file, page or expense at a time. The next step is
answering questions about a whole table that someone else made, with all its mistakes.

| Idea | New skills | Decision |
| --- | --- | --- |
| Sales report from a CSV file | Tables of data, cleaning, charts | **Chosen:** every shop has such files, and wrong conclusions are easy to draw from them |
| Dashboard for public data, such as weather | Tables of data, charts | Data is already clean, so the hardest part would be missing |
| Reading receipts from photos | Text recognition | Results are hard to check, and it needs extra software |

## Log

- **2026-12-26:** Project 1 built. 87 tests pass on Python 3.11, 3.12 and 3.13.
- **2026-12-26:** Project 1 approved and merged.
- **2026-12-26:** Project 2 built. 81 tests pass on Python 3.11, 3.12 and 3.13.
- **2026-12-26:** Project 2 checked on Windows and macOS with GitHub Actions. It now has 110 tests.
- **2026-12-26:** Project 2 approved and merged.
- **2026-12-26:** Project 3 built. 79 tests pass on Windows and Linux with Python 3.11, 3.12 and 3.13, and on macOS with 3.11 and 3.12. macOS with 3.13 is unverified.
- **2026-12-26:** Project 3 approved and merged.
- **2026-12-26:** Project 4 built. 81 tests pass on Windows and Linux with Python 3.11, 3.12 and 3.13.
- **2026-12-26:** Project 4 approved and merged.
- **2026-12-26:** Project 5 built. 75 tests pass on Windows and Linux with Python 3.11, 3.12 and 3.13.
- **2026-12-26:** Project 5 approved and merged.
