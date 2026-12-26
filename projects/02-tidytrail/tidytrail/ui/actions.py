"""What the user can do with a folder. Commands and the guided menu share this."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from tidytrail.duplicates import DUPLICATES_FOLDER, find_duplicates
from tidytrail.history import History
from tidytrail.models import Outcome, Plan
from tidytrail.mover import carry_out, undo
from tidytrail.planner import plan_set_aside, plan_tidy
from tidytrail.rules import load_rules, save_starter_rules
from tidytrail.ui import views
from tidytrail.ui.terminal import Terminal
from tidytrail.ui.views import count


class Actions:
    """Every method returns True when all went well and False when a file was refused."""

    def __init__(
        self,
        folder: Path,
        ui: Terminal,
        now: Callable[[], datetime],
        rules_file: Path | None = None,
        show_all: bool = False,
        assume_yes: bool = False,
    ) -> None:
        self.folder = folder
        self._ui = ui
        self._now = now
        self._rules_file = rules_file
        self._show_all = show_all
        self._assume_yes = assume_yes
        self._history = History(folder)

    def preview(self) -> bool:
        self._ui.show(views.plan_view(self._tidy_plan(), self._show_all))
        self._ui.show("This was only a preview. Nothing was moved.")
        return True

    def tidy(self) -> bool:
        plan = self._tidy_plan()
        self._ui.show(views.plan_view(plan, self._show_all))
        return self._confirm_and_move(plan, f"Move {count(len(plan.moves), 'file')}?")

    def show_duplicates(self) -> bool:
        return self._duplicates(set_aside=False)

    def set_duplicates_aside(self) -> bool:
        return self._duplicates(set_aside=True)

    def undo(self, number: int | None = None) -> bool:
        run = self._history.run_to_undo(number)
        files = count(len(run.pending), "file")
        when = f"{run.started:%Y-%m-%d %H:%M}"
        if not self._agrees(f"Put back {files} from run {run.number} ({run.command}, {when})?"):
            return True
        outcome = undo(self.folder, run, self._history)
        self._ui.success(f"Put back {count(outcome.moved, 'file')}.")
        if outcome.missing:
            self._ui.show("These were moved or deleted since, so they were left out:")
            for path in outcome.missing:
                self._ui.show(f"  {views.readable(path)}")
        return self._report_failures(outcome, "Not put back")

    def show_history(self) -> bool:
        runs = self._history.runs()
        self._ui.show(views.history_table(runs) if runs else "Nothing has been moved here yet.")
        return True

    def show_rules(self) -> bool:
        book, path = load_rules(self.folder, self._rules_file)
        self._ui.show(views.rules_table(book))
        self._ui.show(f"These rules come from {path}")
        return True

    def save_rules(self) -> bool:
        path = save_starter_rules(self.folder)
        self._ui.success(f"Created {path}. Open it in a text editor to change the rules.")
        return True

    def _tidy_plan(self) -> Plan:
        book, _ = load_rules(self.folder, self._rules_file)
        return plan_tidy(self.folder, book, self._now())

    def _duplicates(self, set_aside: bool) -> bool:
        book, _ = load_rules(self.folder, self._rules_file)
        groups, skipped = find_duplicates(self.folder, book.ignore)
        if groups:
            self._ui.show(views.duplicates_view(groups, self._show_all))
        else:
            self._ui.show("There are no duplicate files.")
        if skipped:
            self._ui.show(views.problems_view("Not compared", skipped, self._show_all))
        if not (groups and set_aside):
            return True
        plan = plan_set_aside(self.folder, groups, [])
        if plan.skipped:
            self._ui.show(views.problems_view("Left alone", plan.skipped, self._show_all))
        files = count(len(plan.moves), "extra file")
        return self._confirm_and_move(plan, f"Move {files} to {DUPLICATES_FOLDER}?")

    def _confirm_and_move(self, plan: Plan, question: str) -> bool:
        if not plan.moves or not self._agrees(question):
            return True
        outcome = carry_out(self.folder, plan, self._history, self._now())
        self._ui.success(
            f"Moved {outcome.moved:,} of {count(len(plan.moves), 'file')}. Undo can put them back."
        )
        return self._report_failures(outcome, "Not moved")

    def _agrees(self, question: str) -> bool:
        if self._assume_yes or self._ui.ask_yes_no(question):
            return True
        self._ui.show("Nothing was moved.")
        return False

    def _report_failures(self, outcome: Outcome, title: str) -> bool:
        if outcome.failed:
            self._ui.show(views.problems_view(title, outcome.failed, self._show_all))
        return not outcome.failed
