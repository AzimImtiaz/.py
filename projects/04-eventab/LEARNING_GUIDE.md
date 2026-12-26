# Learning guide: EvenTab

This guide builds on [SliceDesk](../01-slicedesk/LEARNING_GUIDE.md) (databases and layers)
and [LinkLantern](../03-linklantern/LEARNING_GUIDE.md) (requests and status codes). Here
you learn how to build a website with forms.

Start the sample group first, and keep it open while you read:

```bash
python -m eventab --demo
```

## 1. What is new compared with LinkLantern

| LinkLantern | EvenTab |
| --- | --- |
| Sends requests to websites | **Is** the website, and answers requests |
| Reads HTML | Produces HTML |
| Runs once and ends | Keeps running and waits |
| Input comes from the command line | Input comes from forms |

## 2. Routes: which function answers which address

EvenTab uses **Flask**, a library for websites. You write a function for each page, and
a line above it says which address it answers:

```python
@pages.get("/groups/<int:group_id>")
def show_group(group_id: int) -> Page:
    group = _group_or_404(group_id)
    ...
```

When the browser asks for `/groups/1`, Flask calls `show_group(1)`. The line starting
with `@` is a **decorator**. This one registers the function in Flask's list of pages.
The connection between an address and a function is called a **route**.

## 3. Templates: HTML with gaps

The function does not write HTML itself. It passes data to a **template**, which is an
HTML file with gaps:

```html
{% for expense in group.expenses %}
  <td>{{ group.name_of(expense.payer_id) }}</td>
{% endfor %}
```

- `{{ ... }}` puts in a value
- `{% ... %}` is a command, such as a loop or a condition
- `|money` in other places is a **filter**: it changes a value before it is shown

All pages start with `{% extends "base.html" %}`. The base holds the parts that every page
has, so the title bar exists only once. `macros.html` does the same for form fields: a
**macro** is a function for HTML.

## 4. GET and POST

| Method | Meaning | Example |
| --- | --- | --- |
| GET | "Show me something." Changes nothing | Opening a page |
| POST | "Do something." Changes data | Saving an expense |

This is why "Delete" is a form with a button and not a link. Browsers and search engines
open links on their own, and that must never delete anything.

One function can handle both. `new_expense` shows the form for GET and saves it for POST.

## 5. After saving: redirect

Save an expense and then reload the page. Nothing is saved twice. The answer to the form
was not a page, but a **redirect** ("now open `/groups/1`"). The browser then made a new
GET request, and only that one is repeated when you reload.

This pattern is called **Post/Redirect/Get**. See `_to_group` in `views.py`.

The message "Dinner was saved." has to survive that jump to the next page. `flash` puts it
in a **cookie**, a small text that the browser sends back with its next request.

## 6. Never trust a form

Everything in a form arrives as text, and it can be anything. The page offers a drop-down
list of people, but a program could still send person 99. So `forms.py` checks every field:

```python
def person(self, field: str, group: Group) -> int:
    for person in group.people:
        if self.raw(field) == str(person.id):
            return person.id
    self.errors[field] = "Choose a person."
    return 0
```

It does not stop at the first mistake. It collects them in a dictionary, and `finish`
raises `InvalidForm` with all of them. The view then shows the same form again, with the
messages and with what was typed. Try it with the amount `ten`.

After `forms.py`, the rest of the program works with an `Expense` and not with raw text.
This idea is called **parsing at the boundary**.

## 7. Splitting money exactly

10.00 between three people is 3.333..., which nobody can pay. `split` works in cents:

1. Round each share down: 333, 333, 333. That is 999.
2. One cent is left over: `1000 - 999`.
3. Give it to whoever lost the most by rounding. In a tie, the first in the list gets it.

`//` divides and rounds down, and `%` gives the remainder, which is what was lost.

## 8. Who pays whom: a greedy algorithm

Each balance is what someone paid, minus their share, plus payments sent, minus payments
received. Then `settle_up` repeats:

1. Find who owes the most and who is owed the most.
2. Let one pay the other as much as possible, so at least one of them reaches zero.
3. Stop when everyone is at zero.

Taking the best-looking step each time, without planning ahead, is called a **greedy**
algorithm. It is short and fast, and often good enough. The README shows a case where it
needs one payment more than necessary.

## 9. Transactions: all or nothing

Saving an expense takes several SQL commands: one for the expense and one for each person
who shares it. If the program stopped in the middle, half an expense would remain. So they
are grouped in a **transaction**:

```python
with connection:
    ...
```

If anything fails inside the block, SQLite undoes all of it. The database also has rules of
its own. A person who is part of an expense cannot be deleted, because the expense
**references** them. `test_change_in_another_window_is_a_conflict` shows why this helps
even though the program checks first.

## 10. An attack, and how it is stopped

Suppose EvenTab is running, and you visit a bad website. That page can contain a hidden
form that points to `http://127.0.0.1:8000/groups/1/delete`. Your browser would send it.
This is called **cross-site request forgery** (CSRF).

Browsers add a header that says where a form came from, and a website cannot fake it.
`_refuse_other_websites` in `app.py` reads it and answers 403 (Forbidden).

Another attack is typing `<script>` as a description, to run a program in the page. Jinja,
the template library, turns `<` into `&lt;`, so it is shown as text. That is called
**escaping**. LinkLantern did the same in its report.

## 11. Follow one expense through the code

You press "Save expense".

1. The browser sends a POST request to `/groups/1/expenses/new`.
2. `app.py`: `_refuse_other_websites` sees that it comes from our own page.
3. `views.py`: `new_expense` loads the group and calls `_save_expense`.
4. `forms.py`: `read_expense` checks the fields and returns an `Expense`.
5. `storage.py`: `save_expense` writes it in one transaction.
6. `views.py`: `_to_group` answers with a redirect.
7. The browser asks for `/groups/1`, and `show_group` calls `balances` and `settle_up`.
8. `group.html` turns the result into the page you see.

## 12. Testing a website without a browser

Flask has a **test client** that calls your pages directly, without a server or a port.
`Site` in `tests/conftest.py` builds on it:

```python
site.add_expense(amount="45")
assert site.group().expenses[0].cents == 4500
```

`test_random_groups_always_settle_exactly` works differently. It does not compare with a
known answer. It makes 300 random groups and checks a rule that must always hold: after the
suggested payments, everyone is at zero. This is called **property-based testing**.

One test found a real mistake. A request for a refused host name should answer 400, but the
error page itself crashed, because Flask cannot build links for such a request.

## Exercises

Try these in order. Work on a copy or a new branch so you can always go back.

1. **Easy:** change the accent colour in `style.css`. Why are there two values?
2. **Easy:** add another expense to `demo.py`.
3. **Medium:** show how many expenses a group has on the home page. Hint: `list_groups`, `GroupSummary` and `home.html`.
4. **Medium:** add an optional note to a payment. Hint: start with the table in `database.py`, and use a new database file.
5. **Hard:** let the cents that are left over go to a different person each time. Which tests must change?

## Words to remember

| Word | Meaning |
| --- | --- |
| Web framework | A library that handles requests, so you only write the pages |
| Route | The connection between an address and a function |
| Template | An HTML file with gaps for data |
| Form | Fields in a page that the browser sends to the server |
| Cookie | A small text that the browser keeps and sends back |
| Validation | Checking input before using it |
| Greedy algorithm | One that takes the best-looking step each time |
| CSRF | A bad website sending a form in your name |
