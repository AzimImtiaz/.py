import pytest

from eventab.models import Person
from tests.conftest import form_of


def test_home_lists_groups(site):
    site.add_expense()
    page = site.get("/")
    assert "Trip" in page
    assert "3 people, $30.00 spent" in page


def test_group_page_shows_who_pays_whom(site):
    site.add_expense()
    page = " ".join(site.get("/groups/1").split())
    assert "Ben pays Asha <strong>$10.00</strong>" in page
    assert "Chloe pays Asha <strong>$10.00</strong>" in page
    assert "gets $20.00" in page
    assert "owes $10.00" in page
    assert "10 Mar 2026" in page


def test_text_is_escaped(site):
    site.add_expense(description="<script>alert(1)</script>")
    page = site.get("/groups/1")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page


# Expenses


def test_new_expense_starts_with_equal_parts(site):
    assert site.get("/groups/1/expenses/new").count('value="1" min="0"') == 3


def test_expense_leaves_out_people_with_zero_parts(site):
    site.add_expense(**{"parts-1": "0", "parts-2": "2", "parts-3": ""})
    assert site.group().expenses[0].parts == {2: 2}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"description": "  "}, "Please fill this in."),
        ({"description": "x" * 81}, "at most 80 characters"),
        ({"description": "a\x00b"}, "cannot be shown"),
        ({"amount": "-3"}, "Enter an amount"),
        ({"day": "2026-02-30"}, "Choose a date."),
        ({"payer": "99"}, "Choose a person."),
        ({"parts-1": "0", "parts-2": "0", "parts-3": "0"}, "At least one person"),
        ({"parts-1": "1.5"}, "Parts must be whole numbers"),
    ],
)
def test_wrong_expense_is_explained_and_not_saved(site, changes, message):
    page = site.add_expense(422, **changes)
    assert message in page
    assert site.group().expenses == []


def test_wrong_form_keeps_what_was_typed(site):
    page = site.add_expense(422, amount="ten", description="Boat hire")
    assert 'value="Boat hire"' in page
    assert 'value="ten"' in page


def test_all_mistakes_are_shown_together(site):
    page = site.add_expense(422, amount="", payer="")
    assert "Enter an amount" in page
    assert "Choose a person." in page


def test_edit_expense(site):
    site.add_expense()
    address = "/groups/1/expenses/1"
    assert 'value="30.00"' in site.get(address)
    site.post(address, **(form_of(site.group()) | {"amount": "45", "parts-3": "0"}))
    (changed,) = site.group().expenses
    assert (changed.id, changed.cents, changed.parts) == (1, 4500, {1: 1, 2: 1})


def test_delete_expense(site):
    site.add_expense()
    site.post("/groups/1/expenses/1/delete")
    assert site.group().expenses == []


# Payments


def test_suggested_payment_is_filled_in_and_settles_the_debt(site):
    site.add_expense(**{"parts-3": "0"})
    link = "/groups/1/payments/new?sender=2&receiver=1&amount=15.00"
    assert link.replace("&", "&amp;") in site.get("/groups/1")
    page = site.get(link)
    assert '<option value="2" selected>Ben' in page
    assert 'value="15.00"' in page

    site.post("/groups/1/payments/new", sender="2", receiver="1", amount="15", day="2026-03-11")
    assert "Everyone is even" in site.get("/groups/1")

    site.post("/groups/1/payments/1/delete")
    assert "Everyone is even" not in site.get("/groups/1")


def test_payment_needs_two_different_people(site):
    fields = {"sender": "2", "receiver": "2", "amount": "5", "day": "2026-03-11"}
    assert "two different people" in site.post("/groups/1/payments/new", 422, **fields)


# Groups and people


def test_new_group_form_opens(site):
    assert "one name per line" in site.get("/groups/new")


@pytest.mark.parametrize(
    ("people", "message"),
    [
        ("Asha", "2 to 50 people"),
        ("Asha\nasha", "Two people are called asha"),
        ("Asha\n" + "x" * 41, "at most 40"),
        ("\n".join(str(number) for number in range(51)), "2 to 50 people"),
    ],
)
def test_wrong_people_are_explained(site, people, message):
    page = site.post("/groups/new", 422, name="Home", currency="$", new_people=people)
    assert message in page
    assert site.group(2) is None


def test_settings_rename_and_add_people(site):
    assert 'value="Chloe"' in site.get("/groups/1/settings")
    names = {"name-1": "Ben", "name-2": "Asha", "name-3": "Chloe"}
    site.post("/groups/1/settings", name="Road trip", currency="€", new_people="Dev", **names)
    group = site.group()
    assert (group.name, group.currency) == ("Road trip", "€")
    assert group.people == [
        Person(1, "Ben"),
        Person(2, "Asha"),
        Person(3, "Chloe"),
        Person(4, "Dev"),
    ]


def test_settings_with_a_mistake_are_not_saved(site):
    names = {"name-1": "Ben", "name-2": "Ben", "name-3": ""}
    page = site.post("/groups/1/settings", 422, name="Trip", currency="$", **names)
    assert "Two people are called Ben" in page
    assert "Please fill this in." in page
    assert site.group().name_of(1) == "Asha"


def test_only_uninvolved_people_can_be_removed(site):
    site.add_expense(**{"parts-3": "0"})
    assert site.get("/groups/1/settings").count("Remove</button>") == 1
    site.post("/groups/1/people/2/delete", 409)
    site.post("/groups/1/people/3/delete")
    assert [person.name for person in site.group().people] == ["Asha", "Ben"]


def test_two_people_always_remain(site):
    site.post("/groups/1/people/3/delete")
    site.post("/groups/1/people/2/delete", 409)


def test_delete_group_with_everything_in_it(site):
    site.add_expense()
    site.post("/groups/1/payments/new", sender="2", receiver="1", amount="5", day="2026-03-11")
    site.post("/groups/1/delete")
    assert site.group() is None
    assert "Trip was deleted." in site.get("/")


# Wrong addresses


@pytest.mark.parametrize(
    "address", ["/nothing", "/groups/9", "/groups/1/expenses/9", f"/groups/{10**30}"]
)
def test_unknown_address(site, address):
    assert "does not exist" in site.get(address, 404)


def test_items_of_another_group_are_not_reachable(site):
    site.add_expense()
    site.post("/groups/1/payments/new", sender="2", receiver="1", amount="5", day="2026-03-11")
    site.post("/groups/new", name="Home", currency="$", new_people="Eli\nFay")
    site.get("/groups/2/expenses/1", 404)
    site.post("/groups/2/expenses/1/delete", 404)
    site.post("/groups/2/payments/1/delete", 404)
    site.post("/groups/2/people/3/delete", 404)
    assert len(site.group(1).expenses) == len(site.group(1).payments) == 1
