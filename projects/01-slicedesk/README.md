# SliceDesk

SliceDesk is an order and billing system for a small pizza shop. It runs in the
terminal, takes orders, works out the bill, prints receipts and reports sales.
Everything is stored in a SQLite database, so nothing is lost when it closes.

It grew out of [`Pizza Order.py`](../../Pizza%20Order.py), a first script that
priced one pizza. The same prices are used here, and a test checks that both
programs agree on all 12 size and topping combinations.

New to the code? Start with the [learning guide](LEARNING_GUIDE.md).

## Features

- **Orders:** several pizzas per order, any mix of toppings, sides, drinks and quantities
- **Billing:** discount codes, tax, cash with change, or card
- **Receipts:** plain text, sized for a narrow till printer
- **Order history:** look up any order, or void it with a reason
- **Sales reports:** totals, average order, best sellers, favourite toppings, day by day
- **CSV export:** opens in Excel or Google Sheets
- **Management:** edit the menu, prices, discount codes, shop name, currency and tax rate
- **Forgiving input:** a wrong answer is explained and asked again, and `cancel` goes back

## Getting started

You need Python 3.11 or newer.

```bash
cd projects/01-slicedesk
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m slicedesk
```

To look around with two weeks of made-up orders, use a separate demo database:

```bash
python -m slicedesk --db demo.db demo
python -m slicedesk --db demo.db report
python -m slicedesk --db demo.db
```

## Commands

| Command | What it does |
| --- | --- |
| `python -m slicedesk` | Opens the interactive till |
| `python -m slicedesk menu` | Shows the menu |
| `python -m slicedesk receipt 12` | Prints the receipt of order 12 |
| `python -m slicedesk report --from 2026-01-01 --to 2026-01-31` | Shows a sales report |
| `python -m slicedesk export january.csv --from 2026-01-01 --to 2026-01-31` | Saves orders to CSV |
| `python -m slicedesk demo` | Adds sample orders to a database that has none |

`report` and `export` cover the last 7 days when no dates are given.

Data is stored in `.slicedesk/slicedesk.db` in your home folder. To use another
file, put `--db FILE` before the command or set the `SLICEDESK_DB` environment
variable. To make a backup, close the app and copy that file.

## Example receipt

```text
             SliceDesk Pizza
==========================================
Order #1                  2026-12-26 16:45
Customer: Zed
------------------------------------------
2 x Large Pizza                     $50.00
    + Pepperoni                      $4.00
    + Extra Cheese                   $2.00
1 x Potato Wedges                    $4.50
------------------------------------------
Subtotal                            $60.50
Discount (WELCOME10)                -$6.05
Tax (5%)                             $2.72
TOTAL                               $57.17
------------------------------------------
Paid by cash                        $60.00
Change                               $2.83
==========================================
       Thank you, enjoy your pizza!
```

## Architecture

Each layer only talks to the one below it, so the billing rules can be tested
without a screen, and the screens contain no SQL.

```text
cli.py             reads command line arguments
  ui/              screens: asks questions, shows tables
    shop.py        rules: what the shop allows
      pricing.py     calculates the bill
      repository.py  all SQL queries
        database.py  opens the file and creates the tables
```

`models.py` (data classes), `money.py` (exact arithmetic) and `errors.py` are
used by every layer. `receipt.py`, `export.py` and `demo.py` each do one job.

Design decisions worth knowing:

- **Money is whole cents, never floats.** Floats cannot store most prices exactly.
- **Orders copy names and prices from the menu.** Changing a price never changes an old receipt.
- **Orders are voided, not deleted.** They stay on record but no longer count as sales.
- **An order is saved in one transaction.** A failure part way through saves nothing.
- **Discounts come off before tax**, and half a cent rounds up.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=slicedesk --cov-branch   # with coverage
ruff check .                                    # code style
```

There are 87 tests covering 98% of the code. They use in-memory or temporary
databases, so they never touch your real orders. The suite was run on Python
3.11, 3.12 and 3.13.

## Limitations

- It is built for one till. There are no user accounts or passwords.
- Card payments are only recorded. The app does not contact a bank or card reader.
- Tax rules differ by country, and this app applies one flat rate to everything.
