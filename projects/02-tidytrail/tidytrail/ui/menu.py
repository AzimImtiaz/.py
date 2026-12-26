"""The guided mode, for people who do not want to remember commands."""

from collections.abc import Callable
from datetime import datetime

from tidytrail.errors import TidyTrailError
from tidytrail.scanner import open_folder
from tidytrail.ui.actions import Actions
from tidytrail.ui.terminal import Cancelled, Terminal

CHANGE_FOLDER = "change folder"
QUIT = "quit"


def run_menu(ui: Terminal, now: Callable[[], datetime]) -> None:
    """Ask for a folder and show the menu until the user quits."""
    ui.heading("TidyTrail")
    ui.show("Nothing moves before you say yes, and every move can be undone.")
    ui.show("Type 'cancel' at any question to go back.")
    try:
        while True:
            folder = ui.ask_until_valid("Folder to tidy", open_folder)
            if _folder_menu(Actions(folder, ui, now), ui) == QUIT:
                break
    except Cancelled:
        pass
    ui.show("Goodbye!")


def _folder_menu(actions: Actions, ui: Terminal) -> str:
    options: list[tuple[str, Callable[[], bool] | str]] = [
        ("Preview the tidy-up", actions.preview),
        ("Tidy this folder", actions.tidy),
        ("Find duplicate files", actions.show_duplicates),
        ("Set duplicate files aside", actions.set_duplicates_aside),
        ("Undo the last run", actions.undo),
        ("Show history", actions.show_history),
        ("Show the rules", actions.show_rules),
        ("Create a rules file to edit", actions.save_rules),
        ("Choose another folder", CHANGE_FOLDER),
        ("Quit", QUIT),
    ]
    while True:
        ui.heading(str(actions.folder))
        try:
            choice = ui.choose("Choose", options)
            if isinstance(choice, str):
                return choice
            choice()
        except Cancelled:
            ui.show("Cancelled.")
        except TidyTrailError as error:
            ui.error(str(error))
