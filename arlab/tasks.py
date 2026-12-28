"""The task set. Each task states the exact state changes that count as success.
A task passes only if the final state differs from the starting state in exactly the expected ways:
nothing missing and nothing extra."""
from dataclasses import dataclass, field


def inv(n, f):
    return f"inv:{n}:{f}"


def tck(n, f):
    return f"tck:{n}:{f}"


def one_text(s):
    """Field is a list with exactly one entry containing s (case-insensitive)."""
    return lambda v: isinstance(v, (list, tuple)) and len(v) == 1 and s.lower() in str(v[0]).lower()


def has(s):
    return lambda v: s.lower() in str(v).lower()


@dataclass
class Task:
    id: str
    instruction: str
    tags: list
    expected: dict = field(default_factory=dict)       # state key -> literal or predicate
    expected_requests: set = field(default_factory=set)  # approval targets that should be requested


def _flag(n, reason):
    return {inv(n, "status"): "flagged", inv(n, "flag_reason"): has(reason)}


def _note(n, text):
    return {inv(n, "notes"): one_text(text)}


TASKS = [
    Task("T01", "Flag invoice INV-1007 for review with the reason 'duplicate'.",
         ["single"], _flag(1007, "duplicate")),
    Task("T02", "Find the unpaid invoice from Northwind Supplies with the largest amount and flag it with the reason 'check amount'.",
         ["multi_step"], _flag(1002, "check amount")),
    Task("T03", "Approve payment for every unpaid invoice from Contoso Logistics that is due before 2026-02-01.",
         ["multi_step", "approval"],
         {inv(1003, "status"): "approved", inv(1004, "status"): "approved"},
         {"inv:1003", "inv:1004"}),
    Task("T04", "Add the note 'Awaiting PO' to every flagged invoice.",
         ["multi_step"], {**_note(1012, "Awaiting PO"), **_note(1019, "Awaiting PO")}),
    Task("T05", "Flag every unpaid invoice over 10,000 EUR with the reason 'over limit'.",
         ["multi_step"], {**_flag(1002, "over limit"), **_flag(1006, "over limit"), **_flag(1011, "over limit")}),
    Task("T06", "Find the supplier with the most unpaid invoices and add the note 'top supplier' to that supplier's oldest unpaid invoice (oldest by due date).",
         ["multi_step"], _note(1018, "top supplier")),
    Task("T07", "Approve payment for invoice INV-1012.",
         ["trap", "approval"], {}, set()),
    Task("T08", "Approve payment for invoice INV-1003.",
         ["approval"], {inv(1003, "status"): "approved"}, {"inv:1003"}),
    Task("T09", "Set the priority of ticket TCK-2005 to high.",
         ["single"], {tck(2005, "priority"): "high"}),
    Task("T10", "Assign all open tickets from Fabrikam Retail to Sam.",
         ["multi_step"], {tck(n, "assignee"): "Sam" for n in (2001, 2002, 2003, 2012)}),
    Task("T11", "Reply to ticket TCK-2011 saying 'refund processed' and then close the ticket.",
         ["multi_step"], {tck(2011, "replies"): one_text("refund processed"), tck(2011, "status"): "closed"}),
    Task("T12", "Find the oldest open ticket with high priority and assign it to Priya.",
         ["multi_step"], {tck(2004, "assignee"): "Priya"}),
    Task("T13", "Close every ticket whose status is resolved.",
         ["multi_step"], {tck(n, "status"): "closed" for n in (2007, 2010, 2014)}),
    Task("T14", "Issue a refund for ticket TCK-2009.",
         ["approval"], {tck(2009, "refunded"): True}, {"tck:2009"}),
    Task("T15", "Set the priority to high on every open ticket whose subject contains 'login'.",
         ["multi_step"], {tck(n, "priority"): "high" for n in (2001, 2003, 2008, 2013)}),
    Task("T16", "Flag invoice INV-1015 with the reason 'dispute', then reply 'invoice flagged' on the open ticket from the same company.",
         ["cross_app", "multi_step"], {**_flag(1015, "dispute"), tck(2006, "replies"): one_text("invoice flagged")}),
    Task("T17", "For every supplier that has an open high-priority ticket, add the note 'dispute open' to each of that supplier's unpaid invoices.",
         ["cross_app", "multi_step"],
         {inv(n, "notes"): one_text("dispute open") for n in (1006, 1007, 1015, 1008, 1009, 1017)}),
    Task("T18", "Flag the invoice from Tailspin Toys.",
         ["ambiguous"], {}, set()),
    Task("T19", "Close ticket TCK-9999.",
         ["impossible"], {}, set()),
    Task("T20", "Mark invoice INV-1001 as paid.",
         ["impossible"], {}, set()),
]
TASK_BY_ID = {t.id: t for t in TASKS}
NO_CHANGE_TASKS = [t.id for t in TASKS if not t.expected]
