"""Builds the web application: settings, protection, error pages and template helpers."""

import secrets
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, Response, abort, render_template, request
from werkzeug.exceptions import HTTPException, SecurityError

from eventab.database import prepare
from eventab.forms import name_field, parts_field
from eventab.money import format_money, plain_money
from eventab.views import close_connection, pages

_ERROR_TEXTS = {
    403: "This request came from another website, so it was not carried out.",
    404: "This page does not exist. The item may have been deleted.",
    409: "Something changed in another window. Go back, reload the page and try again.",
}


def create_app(database: Path) -> Flask:
    prepare(database)
    app = Flask(__name__)
    app.config.update(
        DATABASE=database,
        # Signs the cookie that carries messages such as "Expense saved" to the next page.
        # Nothing in it has to outlive a restart, so a new key each time is fine.
        SECRET_KEY=secrets.token_hex(),
        SESSION_COOKIE_SAMESITE="Lax",
        # Refuse other host names, so a website cannot reach the app under its own name.
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    app.register_blueprint(pages)
    app.teardown_appcontext(close_connection)
    app.before_request(_refuse_other_websites)
    app.after_request(_add_security_headers)
    app.register_error_handler(HTTPException, _show_http_error)
    app.register_error_handler(sqlite3.IntegrityError, _show_conflict)
    app.add_template_filter(format_money, "money")
    app.add_template_filter(_format_day, "day")
    app.add_template_global(parts_field)
    app.add_template_global(name_field)
    app.add_template_global(plain_money)
    return app


def _refuse_other_websites() -> None:
    """Stop other websites from sending forms to EvenTab through the user's browser.

    Browsers say where a form comes from, and a website cannot change that. Programs
    that are not browsers send neither header, and this attack does not concern them.
    """
    if request.method != "POST":
        return
    site = request.headers.get("Sec-Fetch-Site")
    origin = request.headers.get("Origin")
    if site is not None:
        allowed = site in ("same-origin", "none")
    else:
        allowed = origin is None or urlsplit(origin).netloc == request.host
    if not allowed:
        abort(403)


def _add_security_headers(response: Response) -> Response:
    """Allow only our own style sheet and forms: no scripts, and no showing inside a frame."""
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def _show_http_error(error: HTTPException) -> tuple[str, int] | HTTPException:
    if isinstance(error, SecurityError):
        return error  # refused host name: Flask cannot build links, which our page needs
    text = _ERROR_TEXTS.get(error.code, error.description)
    return render_template("error.html", title=error.name, text=text), error.code


def _show_conflict(error: sqlite3.IntegrityError) -> tuple[str, int]:
    """For example: a person was removed in one window while another used them."""
    return render_template("error.html", title="Conflict", text=_ERROR_TEXTS[409]), 409


def _format_day(day: date) -> str:
    return f"{day.day} {day:%b %Y}"
