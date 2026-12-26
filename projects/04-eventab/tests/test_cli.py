import http.client
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from eventab import cli
from eventab.database import prepare


def test_demo_runs_and_leaves_no_files(monkeypatch):
    seen = {}

    def look_instead_of_serving(app, port):
        seen["page"] = app.test_client().get("/groups/1").text
        seen["database"] = app.config["DATABASE"]
        assert seen["database"].exists()

    monkeypatch.setattr(cli, "serve", look_instead_of_serving)
    assert cli.main(["--demo"]) == 0
    assert "Weekend in Lisbon" in seen["page"]
    assert not seen["database"].parent.exists()


def test_data_is_kept_between_starts(tmp_path, monkeypatch):
    database = tmp_path / "new folder" / "costs.db"
    pages = []

    def use(app, port):
        client = app.test_client()
        pages.append(client.get("/").text)
        client.post("/groups/new", data={"name": "Home", "currency": "$", "new_people": "Eli\nFay"})

    monkeypatch.setattr(cli, "serve", use)
    assert cli.main(["--db", str(database)]) == cli.main(["--db", str(database)]) == 0
    assert "Home" not in pages[0]
    assert "Home" in pages[1]


def test_real_server_answers(tmp_path):
    with socket.create_server((cli.HOST, 0)) as free:
        port = free.getsockname()[1]
    command = [sys.executable, "-m", "eventab", "--port", str(port), "--db", str(tmp_path / "a.db")]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        try:
            assert str(port) in process.stdout.readline()
            with closing(http.client.HTTPConnection(cli.HOST, port, timeout=10)) as connection:
                connection.request("GET", "/static/style.css")
                assert connection.getresponse().status == 200
        finally:
            process.terminate()


def test_port_in_use_is_explained(tmp_path, capsys):
    with socket.create_server((cli.HOST, 0)) as taken:
        port = taken.getsockname()[1]
        assert cli.main(["--port", str(port), "--db", str(tmp_path / "a.db")]) == 1
    assert f"Cannot use port {port}" in capsys.readouterr().err


def test_impossible_port_is_explained(tmp_path, capsys):
    assert cli.main(["--port", "99999", "--db", str(tmp_path / "a.db")]) == 1
    assert "Cannot use port 99999" in capsys.readouterr().err


def make_text_file(path):
    path.write_text("These are my notes, not a database. " * 40)


def make_foreign_database(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE recipes (name TEXT)")
        connection.execute("PRAGMA user_version = 1")


def make_newer_database(path):
    prepare(path)
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA user_version = 2")


@pytest.mark.parametrize("make", [make_text_file, make_foreign_database, make_newer_database])
def test_wrong_database_file_is_refused_and_unchanged(tmp_path, capsys, make):
    path = tmp_path / "file"
    make(path)
    before = path.read_bytes()
    assert cli.main(["--db", str(path)]) == 1
    assert "Error:" in capsys.readouterr().err
    assert path.read_bytes() == before
