# Python portfolio progress

Target: 10 complete projects, built one at a time. Each one gets its own folder
in `projects/` and its own pull request.

**Submitted: 1 of 10**

| # | Project | Main skills shown | Status |
| --- | --- | --- | --- |
| 1 | [SliceDesk](projects/01-slicedesk/README.md): pizza shop orders and billing | Data classes, SQLite, layered design, testing | Built and tested, waiting for review |
| 2 to 10 | Chosen one at a time | | Not started |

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

## Log

- **2026-12-26:** Project 1 built. 87 tests pass on Python 3.11, 3.12 and 3.13.
