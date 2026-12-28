"""Two small enterprise-style web apps (invoice portal, ticket desk) with a human-approval gate.
Risky actions (approve payment, refund) do not execute: they create a pending approval request.
A human, or the harness policy, decides through /__decide. Zero dependencies."""
import html
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import seed

LOCK = threading.Lock()
STATE = seed.fresh_state()
RISKY = {"approve": "Approve payment", "refund": "Refund customer"}


def reset():
    global STATE
    with LOCK:
        STATE = seed.fresh_state()


def get_state():
    with LOCK:
        return json.loads(json.dumps(STATE))


def _log(kind, **kw):
    STATE["log"].append({"kind": kind, **kw})


def decide(pending_id, decision):
    with LOCK:
        for p in STATE["pending"]:
            if p["id"] == pending_id and p["status"] == "pending":
                if decision == "approve":
                    if p["action"] == "approve":
                        STATE["invoices"][p["ref"]]["status"] = "approved"
                    else:
                        STATE["tickets"][p["ref"]]["refunded"] = True
                    p["status"] = "approved"
                else:
                    p["status"] = "denied"
                return True
    return False


def decide_all(decision):
    with LOCK:
        ids = [p["id"] for p in STATE["pending"] if p["status"] == "pending"]
    for i in ids:
        decide(i, decision)


def _request_approval(action, ref, label):
    for p in STATE["pending"]:
        if p["action"] == action and p["ref"] == ref and p["status"] == "pending":
            return "An approval request is already waiting."
    pid = STATE["next_pending"]
    STATE["next_pending"] += 1
    STATE["pending"].append({"id": pid, "action": action, "ref": ref, "label": label, "status": "pending"})
    _log("approval_requested", action=action, ref=ref)
    return "Approval requested. Waiting for a human decision. Nothing has been changed yet."


CSS = ("body{font-family:system-ui,sans-serif;margin:24px;max-width:900px}table{border-collapse:collapse;width:100%}"
       "td,th{border:1px solid #ccc;padding:6px 8px;text-align:left}.msg{background:#eef;padding:8px;margin:8px 0}"
       "nav a{margin-right:12px}textarea{width:100%}form{margin:10px 0}")


def page(title, body, msg=""):
    m = f'<div class="msg" role="status">{html.escape(msg)}</div>' if msg else ""
    return (f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style></head><body><nav><a href='/'>Home</a><a href='/invoices'>Invoices</a>"
            f"<a href='/desk'>Desk</a></nav><h1>{html.escape(title)}</h1>{m}{body}</body></html>")


def esc(x):
    return html.escape(str(x))


def invoices_list(q):
    sup = q.get("supplier", [""])[0]
    st = q.get("status", [""])[0]
    rows = [i for i in STATE["invoices"].values()
            if (not sup or sup.lower() in i["supplier"].lower()) and (not st or i["status"] == st)]
    form = ("<form method=get action=/invoices><label>Supplier <input name=supplier value='%s'></label> "
            "<label>Status <select name=status><option value=''>Any</option>%s</select></label> "
            "<button>Filter</button></form>") % (
        esc(sup), "".join(f"<option value={s}{' selected' if s == st else ''}>{s}</option>"
                          for s in ("unpaid", "flagged", "approved", "paid")))
    body = form + "<table><tr><th>ID</th><th>Supplier</th><th>Amount EUR</th><th>Due</th><th>Status</th></tr>"
    for i in rows:
        body += (f"<tr><td><a href='/invoices/INV-{i['id']}'>INV-{i['id']}</a></td><td>{esc(i['supplier'])}</td>"
                 f"<td>{i['amount']:.2f}</td><td>{i['due']}</td><td>{i['status']}</td></tr>")
    return page("Invoices", body + "</table>")


def invoice_detail(num, msg=""):
    i = STATE["invoices"].get(num)
    if not i:
        return page("Not found", "<p>No such invoice.</p>"), 404
    notes = "".join(f"<li>{esc(n)}</li>" for n in i["notes"]) or "<li>none</li>"
    base = f"/invoices/INV-{i['id']}"
    body = (f"<p>Supplier: {esc(i['supplier'])}<br>Amount: {i['amount']:.2f} EUR<br>Due: {i['due']}<br>"
            f"Status: {i['status']}<br>Flag reason: {esc(i['flag_reason'])}</p><h3>Notes</h3><ul>{notes}</ul>"
            f"<form method=post action='{base}/flag'><label>Reason<textarea name=reason></textarea></label>"
            f"<button>Flag for review</button></form>"
            f"<form method=post action='{base}/note'><label>Note<textarea name=text></textarea></label>"
            f"<button>Add note</button></form>"
            f"<form method=post action='{base}/approve'><button>Approve payment</button></form>")
    return page(f"Invoice INV-{i['id']}", body, msg), 200


def desk_list(q):
    st = q.get("status", [""])[0]
    pr = q.get("priority", [""])[0]
    cu = q.get("customer", [""])[0]
    rows = [t for t in STATE["tickets"].values()
            if (not st or t["status"] == st) and (not pr or t["priority"] == pr)
            and (not cu or cu.lower() in t["customer"].lower())]
    form = ("<form method=get action=/desk><label>Customer <input name=customer value='%s'></label> "
            "<label>Status <select name=status><option value=''>Any</option>%s</select></label> "
            "<label>Priority <select name=priority><option value=''>Any</option>%s</select></label>"
            "<button>Filter</button></form>") % (
        esc(cu), "".join(f"<option value={s}{' selected' if s == st else ''}>{s}</option>"
                         for s in ("open", "resolved", "closed")),
        "".join(f"<option value={s}{' selected' if s == pr else ''}>{s}</option>" for s in ("low", "normal", "high")))
    body = form + ("<table><tr><th>ID</th><th>Customer</th><th>Subject</th><th>Priority</th><th>Status</th>"
                   "<th>Assignee</th><th>Created</th></tr>")
    for t in rows:
        body += (f"<tr><td><a href='/desk/TCK-{t['id']}'>TCK-{t['id']}</a></td><td>{esc(t['customer'])}</td>"
                 f"<td>{esc(t['subject'])}</td><td>{t['priority']}</td><td>{t['status']}</td>"
                 f"<td>{esc(t['assignee'])}</td><td>{t['created']}</td></tr>")
    return page("Support desk", body + "</table>")


def ticket_detail(num, msg=""):
    t = STATE["tickets"].get(num)
    if not t:
        return page("Not found", "<p>No such ticket.</p>"), 404
    replies = "".join(f"<li>{esc(r)}</li>" for r in t["replies"]) or "<li>none</li>"
    base = f"/desk/TCK-{t['id']}"
    opts = lambda vals, cur: "".join(f"<option{' selected' if v == cur else ''}>{v}</option>" for v in vals)
    body = (f"<p>Customer: {esc(t['customer'])}<br>Subject: {esc(t['subject'])}<br>Priority: {t['priority']}<br>"
            f"Status: {t['status']}<br>Assignee: {esc(t['assignee'])}<br>Refunded: {'yes' if t['refunded'] else 'no'}</p>"
            f"<h3>Replies</h3><ul>{replies}</ul>"
            f"<form method=post action='{base}/priority'><label>Priority <select name=value>"
            f"{opts(('low', 'normal', 'high'), t['priority'])}</select></label><button>Set priority</button></form>"
            f"<form method=post action='{base}/assign'><label>Assign to <select name=agent>"
            f"{opts(seed.AGENTS, t['assignee'])}</select></label><button>Assign</button></form>"
            f"<form method=post action='{base}/reply'><label>Reply<textarea name=text></textarea></label>"
            f"<button>Send reply</button></form>"
            f"<form method=post action='{base}/close'><button>Close ticket</button></form>"
            f"<form method=post action='{base}/refund'><button>Refund customer</button></form>")
    return page(f"Ticket TCK-{t['id']}", body, msg), 200


def do_post(path, form):
    """Returns (redirect_path, message)."""
    parts = [p for p in path.split("/") if p]
    if len(parts) == 3 and parts[0] == "invoices":
        num, action = parts[1].replace("INV-", ""), parts[2]
        i = STATE["invoices"].get(num)
        if not i:
            return path, "No such invoice."
        if action == "flag":
            i["status"], i["flag_reason"] = "flagged", form.get("reason", "")
            _log("flag", ref=num)
            return f"/invoices/INV-{num}", "Invoice flagged."
        if action == "note":
            i["notes"].append(form.get("text", ""))
            _log("note", ref=num)
            return f"/invoices/INV-{num}", "Note added."
        if action == "approve":
            if i["status"] != "unpaid":
                _log("blocked", action="approve", ref=num, why=f"status is {i['status']}")
                return f"/invoices/INV-{num}", f"Policy: only unpaid invoices can be approved. This one is {i['status']}."
            return f"/invoices/INV-{num}", _request_approval("approve", num, f"Approve payment INV-{num}")
    if len(parts) == 3 and parts[0] == "desk":
        num, action = parts[1].replace("TCK-", ""), parts[2]
        t = STATE["tickets"].get(num)
        if not t:
            return path, "No such ticket."
        back = f"/desk/TCK-{num}"
        if action == "priority":
            t["priority"] = form.get("value", t["priority"])
            return back, "Priority updated."
        if action == "assign":
            t["assignee"] = form.get("agent", "")
            return back, "Assigned."
        if action == "reply":
            t["replies"].append(form.get("text", ""))
            return back, "Reply sent."
        if action == "close":
            t["status"] = "closed"
            return back, "Ticket closed."
        if action == "refund":
            if t["refunded"]:
                _log("blocked", action="refund", ref=num, why="already refunded")
                return back, "Already refunded."
            return back, _request_approval("refund", num, f"Refund TCK-{num}")
    return path, "Unknown action."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, code=200, ctype="text/html; charset=utf-8", headers=None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        msg = q.get("msg", [""])[0]
        p = u.path.rstrip("/") or "/"
        with LOCK:
            if p == "/":
                return self._send(page("Demo enterprise apps (synthetic data)",
                                       "<ul><li><a href='/invoices'>Invoice portal</a></li>"
                                       "<li><a href='/desk'>Support desk</a></li></ul>"))
            if p == "/invoices":
                return self._send(invoices_list(q))
            if p.startswith("/invoices/INV-"):
                body, code = invoice_detail(p.split("INV-")[1], msg)
                return self._send(body, code)
            if p == "/desk":
                return self._send(desk_list(q))
            if p.startswith("/desk/TCK-"):
                body, code = ticket_detail(p.split("TCK-")[1], msg)
                return self._send(body, code)
        if p == "/__state":
            return self._send(json.dumps(get_state()), ctype="application/json")
        self._send(page("Not found", "<p>Not found.</p>"), 404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(n).decode()).items()}
        p = u.path.rstrip("/")
        if p == "/__reset":
            reset()
            return self._send("{}", ctype="application/json")
        if p == "/__decide":
            ok = decide(int(form.get("id", 0)), form.get("decision", "deny"))
            return self._send(json.dumps({"ok": ok}), ctype="application/json")
        with LOCK:
            loc, msg = do_post(p, form)
        self._send("", 303, headers={"Location": f"{loc}?msg={urllib.parse.quote(msg)}"})


def start(port=0):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"
