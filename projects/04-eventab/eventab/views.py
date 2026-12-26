"""The pages. Each function answers one address: load, check the form, save, show.

After saving, the answer is always a redirect. The browser then opens a normal page, so
reloading it does not send the form a second time.
"""

import sqlite3
from datetime import date

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from eventab import storage
from eventab.database import connect
from eventab.errors import InvalidForm
from eventab.forms import (
    expense_values,
    group_values,
    new_expense_values,
    read_expense,
    read_group,
    read_payment,
)
from eventab.models import Expense, Group
from eventab.splitting import balances, settle_up

pages = Blueprint("pages", __name__)

Page = str | tuple[str, int] | Response
INVALID = 422  # the status code for a form with mistakes


def database() -> sqlite3.Connection:
    """The connection for this request. It is opened when it is first needed."""
    if "connection" not in g:
        g.connection = connect(current_app.config["DATABASE"])
    return g.connection


def close_connection(error: BaseException | None) -> None:
    connection = g.pop("connection", None)
    if connection is not None:
        connection.close()


def _group_or_404(group_id: int) -> Group:
    try:
        group = storage.load_group(database(), group_id)
    except OverflowError:  # the number in the address is too large for SQLite
        group = None
    return group or abort(404)


def _expense_or_404(group: Group, expense_id: int) -> Expense:
    """Search only inside the group, so an address cannot mix two groups."""
    for expense in group.expenses:
        if expense.id == expense_id:
            return expense
    abort(404)


def _to_group(group_id: int, message: str) -> Response:
    flash(message)
    return redirect(url_for("pages.show_group", group_id=group_id))


@pages.get("/")
def home() -> Page:
    return render_template("home.html", groups=storage.list_groups(database()))


@pages.route("/groups/new", methods=["GET", "POST"])
def new_group() -> Page:
    if request.method == "GET":
        return render_template("group_form.html", group=None, values={"currency": "$"}, errors={})
    try:
        entered = read_group(request.form)
    except InvalidForm as error:
        page = render_template(
            "group_form.html", group=None, values=request.form, errors=error.errors
        )
        return page, INVALID
    group_id = storage.create_group(database(), entered.name, entered.currency, entered.new_people)
    return _to_group(group_id, "Group created. Now add the first expense.")


@pages.get("/groups/<int:group_id>")
def show_group(group_id: int) -> Page:
    group = _group_or_404(group_id)
    group_balances = balances(group)
    return render_template(
        "group.html",
        group=group,
        balances=group_balances,
        transfers=settle_up(group_balances),
        spent=sum(expense.cents for expense in group.expenses),
    )


@pages.route("/groups/<int:group_id>/settings", methods=["GET", "POST"])
def group_settings(group_id: int) -> Page:
    group = _group_or_404(group_id)
    if request.method == "GET":
        return render_template(
            "group_form.html", group=group, values=group_values(group), errors={}
        )
    try:
        entered = read_group(request.form, group)
    except InvalidForm as error:
        page = render_template(
            "group_form.html", group=group, values=request.form, errors=error.errors
        )
        return page, INVALID
    storage.update_group(
        database(), group.id, entered.name, entered.currency, entered.names, entered.new_people
    )
    return _to_group(group.id, "Settings saved.")


@pages.post("/groups/<int:group_id>/delete")
def delete_group(group_id: int) -> Page:
    group = _group_or_404(group_id)
    storage.delete_group(database(), group.id)
    flash(f"{group.name} was deleted.")
    return redirect(url_for("pages.home"))


@pages.post("/groups/<int:group_id>/people/<int:person_id>/delete")
def delete_person(group_id: int, person_id: int) -> Page:
    group = _group_or_404(group_id)
    if person_id not in [person.id for person in group.people]:
        abort(404)
    if not group.can_remove(person_id):
        abort(409)
    storage.delete_person(database(), person_id)
    flash(f"{group.name_of(person_id)} was removed.")
    return redirect(url_for("pages.group_settings", group_id=group.id))


@pages.route("/groups/<int:group_id>/expenses/new", methods=["GET", "POST"])
def new_expense(group_id: int) -> Page:
    group = _group_or_404(group_id)
    if request.method == "GET":
        values = new_expense_values(group, date.today())
        return _expense_form(group, None, values, {})
    return _save_expense(group, None)


@pages.route("/groups/<int:group_id>/expenses/<int:expense_id>", methods=["GET", "POST"])
def edit_expense(group_id: int, expense_id: int) -> Page:
    group = _group_or_404(group_id)
    expense = _expense_or_404(group, expense_id)
    if request.method == "GET":
        return _expense_form(group, expense, expense_values(group, expense), {})
    return _save_expense(group, expense)


def _save_expense(group: Group, old: Expense | None) -> Page:
    try:
        expense = read_expense(request.form, group, old.id if old else None)
    except InvalidForm as error:
        return _expense_form(group, old, request.form, error.errors), INVALID
    storage.save_expense(database(), group.id, expense)
    return _to_group(group.id, f"{expense.description} was saved.")


def _expense_form(group: Group, expense: Expense | None, values, errors: dict[str, str]) -> str:
    return render_template(
        "expense_form.html", group=group, expense=expense, values=values, errors=errors
    )


@pages.post("/groups/<int:group_id>/expenses/<int:expense_id>/delete")
def delete_expense(group_id: int, expense_id: int) -> Page:
    expense = _expense_or_404(_group_or_404(group_id), expense_id)
    storage.delete_expense(database(), expense_id)
    return _to_group(group_id, f"{expense.description} was deleted.")


@pages.route("/groups/<int:group_id>/payments/new", methods=["GET", "POST"])
def new_payment(group_id: int) -> Page:
    group = _group_or_404(group_id)
    if request.method == "GET":
        # A suggested payment links here with its details in the address, ready to confirm.
        values = {"day": date.today().isoformat(), **request.args}
        return render_template("payment_form.html", group=group, values=values, errors={})
    try:
        payment = read_payment(request.form, group)
    except InvalidForm as error:
        page = render_template(
            "payment_form.html", group=group, values=request.form, errors=error.errors
        )
        return page, INVALID
    storage.add_payment(database(), group.id, payment)
    return _to_group(group.id, "Payment saved.")


@pages.post("/groups/<int:group_id>/payments/<int:payment_id>/delete")
def delete_payment(group_id: int, payment_id: int) -> Page:
    group = _group_or_404(group_id)
    if payment_id not in [payment.id for payment in group.payments]:
        abort(404)
    storage.delete_payment(database(), payment_id)
    return _to_group(group.id, "Payment deleted.")
