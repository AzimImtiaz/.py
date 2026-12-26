# Learning guide: SliceDesk

This guide explains the project to someone who knows what is already in this
repository: `print`, `input`, `if`/`else` and variables. Take it one section at
a time, with the code open next to it.

## 1. From your script to an application

Your `Pizza Order.py` asks for a size and toppings, then prints a bill. SliceDesk
does the same job, and adds what a real shop needs.

| Your script | SliceDesk | Why |
| --- | --- | --- |
| Prices are written inside `if` blocks | Prices are rows in a database | The owner can change a price without editing code |
| The bill code is repeated for S, M and L | One function handles every size | One place to fix a mistake |
| Typing `s` instead of `S` prints nothing | The question is asked again | People make typing mistakes |
| Everything is forgotten at the end | Orders are saved | You can look back and make reports |

## 2. Replacing repeated `if` blocks with data

Your script has three nearly identical blocks, one per size. If the sizes are
data, one calculation is enough:

```python
prices = {"S": 15, "M": 20, "L": 25}
bill = prices[size]
```

A **dictionary** looks up a value by its key. SliceDesk takes the same idea
further and keeps prices in a database table. That is why a new pizza needs no
new code.

## 3. Functions

A **function** is a named piece of code you can reuse. This one is in
`slicedesk/money.py`:

```python
def percent_of(cents: int, points: int) -> int:
    """Return ``points`` percent of ``cents``, rounding half a cent up."""
    return (cents * points + FULL_PERCENT // 2) // FULL_PERCENT
```

- `cents: int` is a **type hint**. It tells the reader to pass a whole number.
- `-> int` says a whole number comes back.
- `return` hands the answer to whoever called the function. `print` only shows it.
- `//` is division that drops the remainder: `7 // 2` is `3`.

## 4. Why money is counted in cents

Try this in Python:

```python
>>> 0.1 + 0.2
0.30000000000000004
```

Decimal numbers are stored approximately, which is not acceptable for a bill. So
SliceDesk stores $12.50 as `1250` cents and only adds the `$` and the dot when
showing it.

## 5. Classes: grouping things that belong together

A pizza on an order has a name, a price, a quantity and toppings. Four loose
variables are easy to mix up, so `slicedesk/models.py` groups them. Shortened:

```python
@dataclass(frozen=True)
class OrderLine:
    item_name: str
    unit_price_cents: int
    quantity: int = 1
```

You create one with `OrderLine("Cola", 250, quantity=2)` and read it with
`line.item_name`. `@dataclass` writes the setup code for you. `frozen=True` means
it cannot be changed afterwards, which prevents accidents.

## 6. Handling mistakes with exceptions

`int("hello")` stops a script with an error. Such an error is an **exception**,
and you can catch it. This loop from `slicedesk/ui/terminal.py` asks until the
answer is good:

```python
while True:
    answer = self.ask(question)
    try:
        return convert(answer)
    except ValidationError as error:
        self.error(str(error))
```

It tries to convert the answer. If that fails, it shows why and goes round again.

## 7. Saving data with SQLite

SQLite is a database in a single file, and Python includes it. You talk to it in
a language called **SQL**:

```sql
SELECT * FROM menu_items WHERE id = ?
```

The `?` is filled in separately by Python. Never build SQL by joining text the
user typed, because they could type SQL of their own. That attack is called
**SQL injection**.

An order is saved as several rows. A **transaction** makes them all succeed or
all fail, so half an order can never be stored.

## 8. Follow one order through the code

1. `ui/order_screen.py`: `_add_pizza` asks which pizza, toppings and quantity.
2. `models.py`: `OrderLine.from_menu` checks the choice and copies the prices.
3. `pricing.py`: `calculate_bill` adds up lines, takes off the discount, adds tax.
4. `shop.py`: `place_order` checks there is enough cash.
5. `repository.py`: `add_order` saves it.
6. `receipt.py`: `render_receipt` turns it into text.

Each file has one job. When a total looks wrong, you know to open `pricing.py`.

## 9. Tests: code that checks code

```python
def test_toppings_are_charged_for_every_pizza():
    assert pizza(1000, 3, Topping("Olives", 100)).total_cents == 3300
```

`assert` means "this must be true". Three pizzas at $10 with a $1 topping must
cost $33. Run `python -m pytest` after a change, and it tells you within seconds
if you broke something.

## 10. Lessons from your own scripts

- **`Midlife Crisis.py`:** a 12-year-old matches both `age<=12` and `age >= 12`,
  so the program asks about photos twice and prints two bills. The same happens at
  18. Using `if` / `elif` / `else` guarantees that only one branch runs.
- **`Pizza Order.py`:** a lowercase `s` prints no bill at all. `size = size.upper()`
  accepts both.
- **`Two digit sum.py`:** typing `5` crashes, because there is no second digit.
  Check `len(a) == 2` first.

## Exercises

Try these in order. Work on a copy or a new branch so you can always go back.

1. **Easy:** change the thank-you message in `receipt.py`.
2. **Easy:** add a dessert from inside the app (Edit menu, Add an item).
3. **Medium:** fix the age 12 and 18 problem in a copy of `Midlife Crisis.py`.
4. **Medium:** add "Card" and "Cash" order counts to the sales report.
5. **Hard:** add a delivery fee that is charged below $30, and write a test for it.

## Words to remember

| Word | Meaning |
| --- | --- |
| Module | One `.py` file |
| Package | A folder of modules, such as `slicedesk/` |
| Import | Using code from another module |
| Virtual environment | A private folder of installed libraries for one project |
| `requirements.txt` | The list of libraries a project needs |
| Pull request | A proposal to add changes, which you review before accepting |
