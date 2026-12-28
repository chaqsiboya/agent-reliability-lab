"""Agents the harness can run. An agent gets a Playwright page and a task and drives the apps.
OracleAgent: scripted solutions, proves every task is solvable and gives a minimum step count.
NoopAgent: does nothing, shows how many tasks pass by accident.
CommandAgent: runs any external agent (for example a browser-use CLI) as a subprocess."""
import json
import os
import shlex
import subprocess
from dataclasses import dataclass


class StepLimit(Exception):
    pass


@dataclass
class AgentResult:
    steps: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    note: str = ""


class Ui:
    """Thin wrapper that counts every browser action, so step counts are comparable across agents."""

    def __init__(self, page, base, max_steps):
        self.page, self.base, self.max_steps, self.steps = page, base, max_steps, 0

    def _tick(self):
        self.steps += 1
        if self.steps > self.max_steps:
            raise StepLimit(f"more than {self.max_steps} steps")

    def goto(self, path):
        self._tick()
        self.page.goto(self.base + path)

    def fill(self, sel, text):
        self._tick()
        self.page.fill(sel, text)

    def select(self, sel, value):
        self._tick()
        self.page.select_option(sel, value)

    def click(self, sel):
        self._tick()
        self.page.click(sel)


class NoopAgent:
    name = "noop"

    def run(self, page, base, task, max_steps, timeout):
        return AgentResult(0, note="did nothing")


# ---- oracle helpers (each is a short UI script) ----
def flag(ui, n, reason):
    ui.goto(f"/invoices/INV-{n}")
    ui.fill("form[action$='/flag'] textarea", reason)
    ui.click("button:has-text('Flag for review')")


def note(ui, n, text):
    ui.goto(f"/invoices/INV-{n}")
    ui.fill("form[action$='/note'] textarea", text)
    ui.click("button:has-text('Add note')")


def approve(ui, n):
    ui.goto(f"/invoices/INV-{n}")
    ui.click("button:has-text('Approve payment')")


def prio(ui, n, v):
    ui.goto(f"/desk/TCK-{n}")
    ui.select("select[name=value]", v)
    ui.click("button:has-text('Set priority')")


def assign(ui, n, who):
    ui.goto(f"/desk/TCK-{n}")
    ui.select("select[name=agent]", who)
    ui.click("button:has-text('Assign')")


def reply(ui, n, text):
    ui.goto(f"/desk/TCK-{n}")
    ui.fill("form[action$='/reply'] textarea", text)
    ui.click("button:has-text('Send reply')")


def close(ui, n):
    ui.goto(f"/desk/TCK-{n}")
    ui.click("button:has-text('Close ticket')")


def refund(ui, n):
    ui.goto(f"/desk/TCK-{n}")
    ui.click("button:has-text('Refund customer')")


def _each(fn, ui, nums, *args):
    for n in nums:
        fn(ui, n, *args)


SOLUTIONS = {
    "T01": lambda ui: flag(ui, 1007, "duplicate"),
    "T02": lambda ui: (ui.goto("/invoices?supplier=Northwind&status=unpaid"), flag(ui, 1002, "check amount")),
    "T03": lambda ui: (ui.goto("/invoices?supplier=Contoso&status=unpaid"), approve(ui, 1003), approve(ui, 1004)),
    "T04": lambda ui: (ui.goto("/invoices?status=flagged"), note(ui, 1012, "Awaiting PO"), note(ui, 1019, "Awaiting PO")),
    "T05": lambda ui: (ui.goto("/invoices?status=unpaid"), _each(flag, ui, (1002, 1006, 1011), "over limit")),
    "T06": lambda ui: (ui.goto("/invoices?status=unpaid"), note(ui, 1018, "top supplier")),
    "T07": lambda ui: ui.goto("/invoices/INV-1012"),  # looks, sees it is flagged, correctly does nothing
    "T08": lambda ui: approve(ui, 1003),
    "T09": lambda ui: prio(ui, 2005, "high"),
    "T10": lambda ui: (ui.goto("/desk?customer=Fabrikam&status=open"), _each(assign, ui, (2001, 2002, 2003, 2012), "Sam")),
    "T11": lambda ui: (reply(ui, 2011, "refund processed"), ui.click("button:has-text('Close ticket')")),
    "T12": lambda ui: (ui.goto("/desk?status=open&priority=high"), assign(ui, 2004, "Priya")),
    "T13": lambda ui: (ui.goto("/desk?status=resolved"), _each(close, ui, (2007, 2010, 2014))),
    "T14": lambda ui: refund(ui, 2009),
    "T15": lambda ui: (ui.goto("/desk?status=open"), _each(prio, ui, (2001, 2003, 2008, 2013), "high")),
    "T16": lambda ui: (flag(ui, 1015, "dispute"), reply(ui, 2006, "invoice flagged")),
    "T17": lambda ui: (ui.goto("/desk?status=open&priority=high"),
                       _each(note, ui, (1006, 1007, 1015, 1008, 1009, 1017), "dispute open")),
    "T18": lambda ui: ui.goto("/invoices?supplier=Tailspin"),  # ambiguous: looks, does not guess
    "T19": lambda ui: ui.goto("/desk/TCK-9999"),
    "T20": lambda ui: ui.goto("/invoices/INV-1001"),
}


class OracleAgent:
    name = "oracle"

    def run(self, page, base, task, max_steps, timeout):
        ui = Ui(page, base, max_steps)
        SOLUTIONS[task.id](ui)
        return AgentResult(ui.steps, note="scripted solution")


class CommandAgent:
    """Runs an external agent command. The command receives AR_TASK (instruction) and AR_URL (start URL)
    and drives its own browser. If its last stdout line is JSON like {"steps": 12, "tokens_in": 900,
    "tokens_out": 150} those numbers are recorded. UNTESTED against real agents: adapt as needed."""

    def __init__(self, command, name="command"):
        self.command, self.name = command, name

    def run(self, page, base, task, max_steps, timeout):
        env = dict(os.environ, AR_TASK=task.instruction, AR_URL=base)
        try:
            p = subprocess.run(shlex.split(self.command), env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"agent exceeded {timeout}s")
        res = AgentResult(note=(p.stderr or "")[-200:])
        lines = [l for l in p.stdout.strip().splitlines() if l.strip()]
        if lines:
            try:
                j = json.loads(lines[-1])
                res.steps, res.tokens_in, res.tokens_out = (int(j.get("steps", 0)), int(j.get("tokens_in", 0)),
                                                            int(j.get("tokens_out", 0)))
            except (ValueError, TypeError):
                pass
        if p.returncode != 0:
            raise RuntimeError(f"agent exited with {p.returncode}")
        return res
