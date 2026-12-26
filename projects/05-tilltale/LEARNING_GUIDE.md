# Learning guide: TillTale

The earlier projects handled things one at a time: one order, one file, one page. Here you
learn to work with a whole table at once, which is the core of **data analysis**.

This guide mentions [SliceDesk](../01-slicedesk/LEARNING_GUIDE.md) (money in cents) and
[EvenTab](../04-eventab/LEARNING_GUIDE.md) (templates and escaping).

Create the report of the sample file first, and keep it open while you read:

```bash
python -m tilltale examples/coffee_shop.csv
```

## 1. Four steps

Almost every data analysis has the same steps, and here each one has its own file:

| Step | Question | File |
| --- | --- | --- |
| Read | What is in the file? | `reading.py` |
| Clean | Which values can be used? | `cleaning.py` |
| Analyse | What do they say? | `analysis.py` |
| Show | How do people see it quickly? | `charts.py`, `report.py` |

Cleaning has the most rules. That is normal: real files are messy.

## 2. DataFrame and Series

TillTale uses **pandas**, a library for tables. It has two main types:

- A **DataFrame** is a table, like a sheet in Excel
- A **Series** is one column of it

Each row has a label, called the **index**. `read_file` sets it to the row number in the
spreadsheet, so "row 102" in the report is row 102 in Excel.

You can try this in Python. Start it with `python` inside the project folder:

```python
import pandas as pd
table = pd.read_csv("examples/coffee_shop.csv", dtype=str)
table.head()          # the first five rows
table["Item"]         # one column
table["Item"].value_counts()
```

## 3. Whole columns instead of loops

With a list you would write a loop. With pandas you calculate with whole columns:

```python
amount = quantity * price
```

This multiplies every quantity by the price in the same row. It is called a **vectorised**
calculation. It is shorter, and much faster, because the loop runs in compiled code.

## 4. Masks: asking a question for every row

A comparison also works on a whole column:

```python
price < 0
```

The result is a Series of `True` and `False`, one for each row. This is called a **mask**.
Put it in square brackets to keep only the rows with `True`:

```python
sales[sales["quantity"] > 0]
```

Masks are combined with `&` (and), `|` (or) and `~` (not), instead of the words. Each
comparison needs its own brackets.

`clean` has a list of masks, each with a reason. A row gets the first reason that applies.
Rows without a reason are good.

## 5. Text into dates and numbers

`"12,50"` might mean 12.50, or be a typing mistake for 1,250. If you simply remove commas,
the price becomes 100 times too high, and nobody notices. So `_NUMBER` describes
exactly what a number may look like. It is a **regular expression**, a pattern for text:

| Part | Meaning |
| --- | --- |
| `-?` | A minus sign, or nothing |
| `[0-9]{1,9}` | One to nine digits |
| `(?:,[0-9]{3}){1,2}` | A comma and exactly three digits, once or twice |
| `(?:\.[0-9]+)?` | A point and more digits, or nothing |

Everything else becomes **NaN** ("not a number"), which pandas uses for a missing value.
`isna()` finds these, and they get a reason.

Dates have another trap. Is 03/04/2026 in March or in April? `_detect_day_first` looks for
a date with a number above 12, because there is no month 13. If there is none, the
program asks instead of guessing.

## 6. groupby: one result for each group

"Revenue for each product" is a very common kind of question:

```python
sales.groupby("product")["cents"].sum()
```

Read it from left to right: make a group for each product, take the cents, add them up.
In plain Python you would need a dictionary and a loop.
`test_random_sales_match_plain_python` does exactly that, to check that both agree.

## 7. How correct numbers can mislead

The calculation can be right and the conclusion wrong. TillTale avoids four such traps:

| Trap | What happens | Solution |
| --- | --- | --- |
| The last month is not over yet | It looks like sales collapsed | Partial months are light blue |
| Months differ in length | February always looks weak | Compare 28 days with 28 days |
| A month without sales has no rows | It is missing from the chart | `reindex` adds it with zero |
| Closed days have no rows | The average is too high | Divide by all days in the calendar |

The last two have the same cause: **data does not show what is missing**.

## 8. Charts

TillTale draws with **Matplotlib**. A `Figure` is the whole picture, and `Axes` is the area
with the bars and scales:

```python
figure, axes = _new_chart(height=2.8)
bars = axes.bar(range(7), weekdays, color=BLUE, width=0.45)
```

A chart should answer a question at a glance. That is why:

- All bars start at zero. If they did not, small differences would look huge
- All products have the same colour. A second colour would suggest a second meaning
- Products are sorted by revenue, but weekdays stay in their normal order
- Grid lines are pale, because they only help and are not the message

The charts are stored as **SVG**, which describes shapes instead of pixels. `_as_image`
turns this text into letters and digits (**Base64**) and puts it inside the HTML file.

## 9. Follow one row through the code

The sample file has this row: `1001,02/01/2025,...`

1. `cli.py`: `_run` calls each step.
2. `reading.py`: `read_file` loads the row as text, with the label 2.
3. `reading.py`: `find_columns` sees that "Order No" is the order and "Date" is the date.
4. `cleaning.py`: `_read_dates` finds 31/01/2025 somewhere else in the file. So the day comes first, and this row is from 2 January.
5. `cleaning.py`: the price loses its `$` and is multiplied by the quantity. The result is stored in cents.
6. `analysis.py`: `revenue_over_time` adds it to January, and `revenue_by_product` to its product.
7. `charts.py`: `trend_chart` draws January in light blue, because the file starts on 2 January.
8. `report.py`: `build_report` puts everything into `report.html`.

## 10. Testing an analysis

A web page shows an error when it breaks. A wrong average looks like any other number. So
the tests use small examples that you can check in your head:

```python
result = analyse(make_sales(("2026-01-05", "Tea", 1, 100), ("2026-01-18", "Tea", 1, 300)))
assert result.weekdays.tolist() == [50, 0, 0, 0, 0, 0, 150]
```

There are two Mondays between these dates and 100 cents were earned on one, so 50 is right.

One test found a real mistake. If an export writes 1,250 without quotes, the row has one
value too many. Pandas cut it off, and the price became 1. It only gave a warning, so
`_parse` now turns this warning into an error.

## Exercises

Try these in order. Work on a copy or a new branch so you can always go back.

1. **Easy:** show the best 5 products instead of 10.
2. **Easy:** break one row of the sample file in a new way, and find it in the report.
3. **Medium:** accept your own heading for the product, such as "Article". Add a test.
4. **Medium:** show the best single day in the report. Hint: `groupby("date")` and `idxmax`.
5. **Hard:** read files with semicolons and prices like `12,50`. How do you decide which kind a file is?

## Words to remember

| Word | Meaning |
| --- | --- |
| DataFrame | A table in pandas |
| Series | One column of a table |
| Index | The labels of the rows |
| Mask | True or False for each row, used to choose rows |
| NaN | A missing value |
| Vectorised | Calculating with a whole column at once |
| Regular expression | A pattern that describes text |
| Group by | One result for each group of rows |
