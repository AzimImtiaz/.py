# TillTale

TillTale reads a CSV file of sales, such as an export from a shop system, and writes a
report with charts. It shows how revenue develops, which products matter most and which
days are busy. Rows that make no sense are listed with a reason, and never dropped
silently.

New to the code? Start with the [learning guide](LEARNING_GUIDE.md).

![The top of a report, with key numbers and charts of revenue by month and by product](docs/report.png)

## Getting started

You need Python 3.11 or newer.

```bash
cd projects/05-tilltale
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Try it with the sample file, which holds made-up sales of a coffee shop and a few mistakes:

```bash
python -m tilltale examples/coffee_shop.csv
```

Then open `coffee_shop-report.html` in your browser. The report is a single file that works
without internet, so you can also send it to someone.

## Your own file

The file needs one row for each product sold, and these columns in any order:

| Column | Headings that are recognised, for example | Notes |
| --- | --- | --- |
| date | Date, Order Date, InvoiceDate | `2026-03-31`, `31/03/2026` or `3/31/26`. A time after it is ignored |
| product | Product, Item, Description | |
| quantity | Quantity, Qty, Units | A negative quantity is a return |
| price | Price, Unit Price, Price Each | Price of **one** item, with or without a currency sign |
| order | Order ID, Invoice No, Transaction ID | Optional. Adds the number of orders and their average |

Other columns are ignored. The end of each report says which columns were used.

| Option | What it does |
| --- | --- |
| `-o FILE` | Saves the report somewhere else. Only an older TillTale report is replaced, never another file |
| `--column NAME=HEADING` | Chooses a column yourself, for example `--column date="Sold on"`. Can be repeated |
| `--dates day-first` or `month-first` | Says how to read 03/04/2026. Only needed when the file does not make it clear |
| `--currency SIGN` | Shows another currency sign. The default is the one in the prices |
| `--drop-repeats` | Leaves out rows that are exact copies of an earlier row |

## How it works

```text
cli.py              reads the options and runs the steps in order
  reading.py        loads the CSV file as text and finds the columns
  cleaning.py       turns text into dates and amounts, sets bad rows aside
  analysis.py       calculates the results
  report.py         fills in templates/report.html and saves it
    charts.py       draws the charts
```

`errors.py` and `wording.py` (amounts as text) are used in several places.

Decisions worth knowing:

- **Everything is read as text first.** Left alone, pandas guesses types: order `007` becomes 7, and a product called "None" becomes an empty cell. `cleaning.py` converts each column itself, so it knows exactly which values failed.
- **Unclear dates are not guessed.** 03/04/2026 can be April or March. One date like 31/03/2026 settles it for the whole file. Without one, TillTale stops and asks for `--dates`.
- **Copies are reported, not removed.** Two equal rows can be a mistake in the export, or two real sales. Only the owner of the file can know.
- **Partial months look different.** If a file ends on 17 August, a normal bar for August would look like a collapse in sales. It is drawn in light blue instead.
- **The recent comparison uses 28 days, not months.** Both periods then have four of each weekday. February against January would compare 28 days with 31.
- **Weekday averages include days without sales.** The total for Mondays is divided by all Mondays in the period, not only by those with sales.
- **Money is added up in whole cents.** Each row is rounded to a cent once, and sums are exact after that.
- **Charts are SVG images inside the HTML file.** They stay sharp at any size, and their text uses the fonts of the browser. This way product names in Bengali work, although Matplotlib's own font lacks those letters.
- **Names from the file are not trusted.** The template escapes them, so a product called `<script>` is shown as text.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=tilltale --cov-branch   # with coverage
ruff check .                                   # code style
```

There are 75 tests, covering 98% of the code. One calculates the results of 2,000 random
sales a second time with plain loops and compares them with pandas. Others run the whole
program and read the charts in the report. GitHub Actions runs them on Windows and Linux
with Python 3.11, 3.12 and 3.13.

A file with 500,000 rows took about 6 seconds on the Linux machine used for development.

## Limitations

- Values must be separated by commas, and decimals written with a point. Files with semicolons or prices like `12,50` are refused or listed as errors.
- Dates with month names, such as `5 March 2026`, are not understood.
- The first and last day are taken from the sales. If a shop was closed on the 1st, its first month counts as partly covered.
- A quantity with a fraction can give half a cent, which is rounded to the nearest cent, and exactly half to the even one.
- Discounts and tax are only included if they are already part of the price.
- One currency per file. Amounts have two decimals, which does not suit currencies such as the yen.
- The whole file is loaded into memory, so it has to fit there.
- The report has a light design only.
- macOS is not tested.
