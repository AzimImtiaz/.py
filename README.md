# Python projects

Five small applications, each with its own README, tests and learning guide, and the four first scripts they grew from.

| Project | What it does | Built with | Tests |
|---|---|---|:---:|
| [SliceDesk](projects/01-slicedesk) | Orders, billing, receipts and sales reports for a pizza shop, in the terminal | SQLite, Rich | 87 |
| [TidyTrail](projects/02-tidytrail) | Sorts messy folders by rules you can edit, finds duplicates, and can undo every run | Rich, TOML | 110 |
| [LinkLantern](projects/03-linklantern) | Walks through a website and reports broken links with the page and line | asyncio, HTTPX | 79 |
| [EvenTab](projects/04-eventab) | Web app that splits shared costs and suggests a few payments that settle them | Flask, SQLite | 81 |
| [TillTale](projects/05-tilltale) | Turns a CSV file of sales into a report with charts, and lists the rows it rejects | pandas, Matplotlib | 75 |

| | |
|:---:|:---:|
| ![EvenTab: suggested payments, balances and expenses of a group](projects/04-eventab/docs/group.png) | ![TillTale: a sales report with key numbers and charts](projects/05-tilltale/docs/report.png) |
| EvenTab | TillTale, with made-up sample data |

## Run a project

You need Python 3.11 or newer. The steps are the same for every project; this is TidyTrail:

```bash
git clone https://github.com/AzimImtiaz/python-projects.git
cd python-projects/projects/02-tidytrail
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m tidytrail --help
```

To run its tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

GitHub Actions runs each project's tests on Windows and Linux when that project changes. Some TidyTrail tests apply to one system only and are skipped on the other.

## First scripts

| Script | Practises |
|---|---|
| [Band Name.py](Band%20Name.py) | Input and output |
| [Two digit sum.py](Two%20digit%20sum.py) | Indexing and type conversion |
| [Pizza Order.py](Pizza%20Order.py) | Nested conditions; SliceDesk began here |
| [Midlife Crisis.py](Midlife%20Crisis.py) | Number ranges and combined conditions |

## How this was made

I wrote the four scripts in 2025 and 2026. The five projects were built in December 2026. [PORTFOLIO_PROGRESS.md](PORTFOLIO_PROGRESS.md) records the plan behind them.

## License

[MIT](LICENSE)
