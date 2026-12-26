"""Command line entry point: starts EvenTab as a small web server on this computer."""

import argparse
import socket
import sys
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask
from waitress.server import create_server

from eventab import __version__
from eventab.app import create_app
from eventab.demo import fill_demo
from eventab.errors import EvenTabError

HOST = "127.0.0.1"  # reachable from this computer only


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eventab", description="Splits shared costs and works out who should pay whom."
    )
    parser.add_argument("--version", action="version", version=f"EvenTab {__version__}")
    parser.add_argument(
        "--port", type=int, default=8000, help="port of the web page (default: %(default)s)"
    )
    data = parser.add_mutually_exclusive_group()
    data.add_argument(
        "--db",
        type=Path,
        metavar="FILE",
        default=Path.home() / ".eventab" / "eventab.db",
        help="database file (default: %(default)s)",
    )
    data.add_argument(
        "--demo", action="store_true", help="use a sample group, and forget all changes at the end"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            with TemporaryDirectory(prefix="eventab-") as folder:
                database = Path(folder) / "demo.db"
                fill_demo(database)
                serve(create_app(database), args.port)
        else:
            serve(create_app(args.db), args.port)
    except EvenTabError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def serve(app: Flask, port: int) -> None:
    """Answer requests until Ctrl+C is pressed."""
    server = create_server(app, sockets=[open_port(port)])
    print(f"EvenTab is running. Open http://{HOST}:{port} in your browser.")
    print("Press Ctrl+C to stop it.", flush=True)
    server.run()  # returns after Ctrl+C


def open_port(port: int) -> socket.socket:
    """Reserve the port. Waitress could do it, but on Windows it would share a used port."""
    try:
        return socket.create_server((HOST, port))
    except (OSError, OverflowError) as error:
        raise EvenTabError(
            f"Cannot use port {port}: {error}. Try another one, for example --port 8001."
        ) from error
