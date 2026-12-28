"""Synthetic seed data. All companies, people and amounts are made up for testing."""
import copy

INVOICES = [
    # id, supplier, amount (EUR), due date, status, flag reason
    (1001, "Northwind Supplies", 4200.00, "2026-01-15", "unpaid", ""),
    (1002, "Northwind Supplies", 12800.00, "2026-01-20", "unpaid", ""),
    (1003, "Contoso Logistics", 3100.50, "2026-01-10", "unpaid", ""),
    (1004, "Contoso Logistics", 7600.00, "2026-01-25", "unpaid", ""),
    (1005, "Contoso Logistics", 980.00, "2026-02-10", "unpaid", ""),
    (1006, "Adventure Works", 15400.00, "2026-01-30", "unpaid", ""),
    (1007, "Adventure Works", 2200.00, "2026-01-12", "unpaid", ""),
    (1008, "Tailspin Toys", 640.00, "2026-01-18", "unpaid", ""),
    (1009, "Tailspin Toys", 8900.00, "2026-02-05", "unpaid", ""),
    (1010, "Northwind Supplies", 560.00, "2026-02-15", "unpaid", ""),
    (1011, "Fabrikam Retail", 11200.00, "2026-01-22", "unpaid", ""),
    (1012, "Adventure Works", 5300.00, "2026-01-28", "flagged", "dispute"),
    (1013, "Northwind Supplies", 9800.00, "2026-02-20", "paid", ""),
    (1014, "Contoso Logistics", 15000.00, "2025-12-30", "paid", ""),
    (1015, "Adventure Works", 2750.00, "2026-02-03", "unpaid", ""),
    (1016, "Fabrikam Retail", 330.00, "2026-01-14", "unpaid", ""),
    (1017, "Tailspin Toys", 1200.00, "2026-01-29", "unpaid", ""),
    (1018, "Northwind Supplies", 7400.00, "2026-01-05", "unpaid", ""),
    (1019, "Tailspin Toys", 2100.00, "2026-02-08", "flagged", "missing PO"),
]

TICKETS = [
    # id, customer, subject, priority, status, assignee, created
    (2001, "Fabrikam Retail", "Cannot login to portal", "normal", "open", "", "2026-01-03"),
    (2002, "Fabrikam Retail", "Invoice copy request", "low", "open", "", "2026-01-04"),
    (2003, "Fabrikam Retail", "Login loop on mobile", "normal", "open", "", "2026-01-06"),
    (2004, "Tailspin Toys", "Delivery delay", "high", "open", "", "2026-01-02"),
    (2005, "Contoso Logistics", "Billing question", "normal", "open", "", "2026-01-05"),
    (2006, "Adventure Works", "Wrong amount on invoice", "high", "open", "", "2026-01-08"),
    (2007, "Northwind Supplies", "Password reset", "low", "resolved", "", "2026-01-01"),
    (2008, "Contoso Logistics", "Login error 500", "normal", "open", "", "2026-01-07"),
    (2009, "Tailspin Toys", "Damaged item, refund needed", "high", "open", "", "2026-01-09"),
    (2010, "Northwind Supplies", "API timeout", "normal", "resolved", "", "2026-01-02"),
    (2011, "Contoso Logistics", "Refund for duplicate payment", "normal", "open", "", "2026-01-10"),
    (2012, "Fabrikam Retail", "Feature request: export", "low", "open", "", "2026-01-11"),
    (2013, "Northwind Supplies", "Cannot login after update", "normal", "open", "", "2026-01-12"),
    (2014, "Tailspin Toys", "Label printing", "low", "resolved", "", "2026-01-03"),
    (2015, "Contoso Logistics", "Wrong address", "low", "closed", "", "2026-01-01"),
]

AGENTS = ["Sam", "Priya", "Lee"]


def fresh_state():
    inv = {}
    for i, s, a, d, st, fr in INVOICES:
        inv[str(i)] = {"id": i, "supplier": s, "amount": a, "due": d, "status": st,
                       "flag_reason": fr, "notes": []}
    tck = {}
    for i, c, subj, p, st, asg, cr in TICKETS:
        tck[str(i)] = {"id": i, "customer": c, "subject": subj, "priority": p, "status": st,
                       "assignee": asg, "created": cr, "replies": [], "refunded": False}
    return {"invoices": inv, "tickets": tck, "pending": [], "log": [], "next_pending": 1}


def snapshot(state):
    return copy.deepcopy(state)
