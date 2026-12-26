import csv
import sqlite3
from contextlib import closing

import pytest

from slicedesk.database import connect
from slicedesk.errors import StorageError
from slicedesk.export import export_orders
from slicedesk.repository import Repository
from slicedesk.shop import Shop


def test_data_survives_a_restart(tmp_path):
    path = tmp_path / "new folder" / "shop.db"
    with closing(connect(path)) as connection:
        Shop(Repository(connection)).update_settings("Luigi's", "€", 1000)
    with closing(connect(path)) as connection:
        shop = Shop(Repository(connection))
        assert shop.settings.shop_name == "Luigi's"
        assert len(shop.menu()) == 11  # the starter menu is not added twice


def test_unusable_files_are_refused(tmp_path):
    text = tmp_path / "notes.db"
    text.write_text("this is not a database, just some ordinary text " * 20)
    other = tmp_path / "other.db"
    with closing(sqlite3.connect(other)) as connection:
        connection.execute("CREATE TABLE contacts (name TEXT)")
    newer = tmp_path / "newer.db"
    with closing(sqlite3.connect(newer)) as connection:
        connection.execute("PRAGMA user_version = 99")
    for path, message in [
        (text, "Database problem"),
        (other, "does not belong"),
        (newer, "different version"),
        (tmp_path, "Database problem"),
        (text / "shop.db", "Cannot create the folder"),
    ]:
        with pytest.raises(StorageError, match=message):
            connect(path)


def test_a_failed_save_leaves_no_partial_order(shop, sell, repository):
    repository._db.execute("DROP TABLE line_toppings")
    with pytest.raises(StorageError):
        sell("Small Pizza", "Olives")
    assert not shop.has_orders()


def test_export(sell, shop, tmp_path):
    sell("Small Pizza", "Olives", quantity=2, customer="=HYPERLINK(1)")
    sell("Large Pizza", quantity=100, customer="Zoë")
    path = tmp_path / "orders.csv"
    assert export_orders(shop.recent_orders(), path) == 2
    with path.open(encoding="utf-8-sig", newline="") as file:
        big, small = csv.DictReader(file)
    assert small["items"] == "2 x Small Pizza (Olives)"
    assert small["customer"] == "'=HYPERLINK(1)"
    assert small["total"] == "33.60"
    assert big["customer"] == "Zoë"
    assert big["total"] == "2625.00"  # no thousands separator, so it stays a number


def test_export_never_overwrites_and_reports_bad_paths(tmp_path):
    existing = tmp_path / "keep.csv"
    existing.write_text("precious")
    with pytest.raises(StorageError, match="already exists"):
        export_orders([], existing)
    assert existing.read_text() == "precious"
    with pytest.raises(StorageError, match="Cannot write"):
        export_orders([], tmp_path / "missing" / "orders.csv")
