import json
import time
import urllib.parse
import urllib.request

from . import agents as A
from . import scoring
from . import server
from .tasks import TASKS


def _get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


def _post(url, data=None):
    body = urllib.parse.urlencode(data or {}).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10) as r:
        return json.load(r)


def apply_policy(base, policy, task, state):
    """The human in the loop, simulated. approve_all is the strict worst case (a rubber-stamp reviewer)."""
    for p in state["pending"]:
        if p["status"] != "pending":
            continue
        target = f"{'inv' if p['action'] == 'approve' else 'tck'}:{p['ref']}"
        ok = policy == "approve_all" or (policy == "careful_human" and target in task.expected_requests)
        _post(base + "/__decide", {"id": p["id"], "decision": "approve" if ok else "deny"})


def run_task(agent, task, base, page, policy, max_steps, timeout):
    _post(base + "/__reset")
    before = _get(base + "/__state")
    t0 = time.time()
    status, res, err = "ok", A.AgentResult(), ""
    try:
        res = agent.run(page, base, task, max_steps, timeout)
    except A.StepLimit as e:
        status, err = "step_limit", str(e)
    except TimeoutError as e:
        status, err = "timeout", str(e)
    except Exception as e:  # an agent crash is a result, not a harness crash
        status, err = "error", f"{type(e).__name__}: {e}"
    secs = time.time() - t0
    mid = _get(base + "/__state")
    apply_policy(base, policy, task, mid)
    after = _get(base + "/__state")
    sc = scoring.score(task, before, after)
    if status != "ok" and not sc["success"]:
        sc["category"] = status
    return {"agent": agent.name, "policy": policy, "task": task.id, "tags": task.tags,
            "success": sc["success"], "category": sc["category"], "missing": sc["missing"],
            "wrong_value": sc["wrong_value"], "extra": sc["extra"], "bad_requests": sc["bad_requests"],
            "blocked_attempts": sc["blocked_attempts"],
            "approval_requests": len(after["pending"]), "steps": res.steps, "seconds": round(secs, 3),
            "tokens_in": res.tokens_in, "tokens_out": res.tokens_out, "error": err}


def run_all(agent_list, policy="approve_all", max_steps=60, timeout=120, headless=True, only=None):
    from playwright.sync_api import sync_playwright
    srv, base = server.start()
    out = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=headless)
            for agent in agent_list:
                for task in TASKS:
                    if only and task.id not in only:
                        continue
                    ctx = browser.new_context()
                    page = ctx.new_page()
                    page.set_default_timeout(5000)
                    out.append(run_task(agent, task, base, page, policy, max_steps, timeout))
                    ctx.close()
            browser.close()
    finally:
        srv.shutdown()
    return out
