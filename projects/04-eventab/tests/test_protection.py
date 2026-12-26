"""Other websites must not be able to use EvenTab through the user's browser."""

import pytest

from eventab import views


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Sec-Fetch-Site": "same-origin"}, 302),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Sec-Fetch-Site": "same-site"}, 403),  # another program on this computer
        ({"Origin": "http://localhost"}, 302),
        ({"Origin": "https://bad.example"}, 403),
        ({"Origin": "null"}, 403),
        ({}, 302),
    ],
)
def test_where_a_form_may_come_from(site, headers, status):
    assert site.client.post("/groups/1/delete", headers=headers).status_code == status
    assert (site.group() is None) == (status == 302)


def test_other_host_names_are_refused(site):
    response = site.client.get("/", headers={"Host": "bad.example"})
    assert response.status_code == 400
    assert "Trip" not in response.text


def test_pages_forbid_scripts_and_frames(site):
    policy = site.client.get("/").headers["Content-Security-Policy"]
    assert "default-src 'none'" in policy
    assert "frame-ancestors 'none'" in policy


def test_change_in_another_window_is_a_conflict(site, monkeypatch):
    """Chloe is removed after the form was checked, but before the expense is saved."""
    check_form = views.read_expense

    def check_then_remove(*args):
        expense = check_form(*args)
        site.post("/groups/1/people/3/delete")
        return expense

    monkeypatch.setattr(views, "read_expense", check_then_remove)
    assert "another window" in site.add_expense(409)
    assert site.group().expenses == []
