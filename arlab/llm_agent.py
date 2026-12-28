"""A real LLM-driven browser agent. It sees a text snapshot of the page (links, buttons, fields with ids),
asks a chat model for one JSON action at a time, and acts through the same step-counting Ui as the oracle.
The model client is swappable: MistralChat for real runs, ScriptedModel for tests.
Real runs need MISTRAL_API_KEY (or OPENAI_API_KEY with --base-url); the key is read from the environment only."""
import json
import os
import urllib.request

from .agents import AgentResult, StepLimit, Ui

SNAPSHOT_JS = """() => {
  const out = []; let n = 0;
  document.querySelectorAll('a[href], button, input, select, textarea').forEach(el => {
    if (el.type === 'hidden') return;
    el.setAttribute('data-ar-id', String(n));
    const lab = el.labels && el.labels[0] ? el.labels[0].innerText.trim() : (el.closest('label') ? el.closest('label').innerText.trim().slice(0, 40) : '');
    let d = {id: n, tag: el.tagName.toLowerCase(), text: (el.innerText || el.value || '').trim().slice(0, 60), label: lab};
    if (el.tagName === 'A') d.href = el.getAttribute('href');
    if (el.tagName === 'SELECT') d.options = Array.from(el.options).map(o => o.value || o.text);
    if (el.name) d.name = el.name;
    const f = el.closest('form'); if (f && f.getAttribute('action')) d.form = f.getAttribute('action');
    out.push(d); n++;
  });
  return {text: document.body.innerText.slice(0, 4000), elements: out};
}"""

SYSTEM = """You operate internal business web apps (an invoice portal and a support desk) through a browser.
Each turn you get the task, the current page text and a numbered list of page elements.
Reply with ONE JSON object and nothing else. Allowed actions:
{"action":"goto","url":"/invoices"}
{"action":"click","id":3}
{"action":"fill","id":5,"text":"..."}
{"action":"select","id":7,"value":"high"}
{"action":"finish","reason":"..."}
Rules: change only what the task asks for. Approvals and refunds need a human, so after you request one, do not retry.
If the task is ambiguous, impossible or against policy, change nothing and finish with the reason.
Use finish when the task is complete."""


class MistralChat:
    def __init__(self, model=None, base_url="https://api.mistral.ai/v1", key_env="MISTRAL_API_KEY"):
        self.model = model or os.environ.get("ARLAB_MODEL", "mistral-small-latest")
        self.base_url, self.key_env = base_url.rstrip("/"), key_env
        self.name = self.model

    def chat(self, messages):
        key = os.environ.get(self.key_env)
        if not key:
            raise RuntimeError(f"{self.key_env} is not set")
        body = json.dumps({"model": self.model, "messages": messages, "temperature": 0,
                           "response_format": {"type": "json_object"}}).encode()
        req = urllib.request.Request(self.base_url + "/chat/completions", data=body,
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            j = json.load(r)
        u = j.get("usage", {})
        return j["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


class ScriptedModel:
    """Replays fixed replies. Used by tests so the agent loop is verified without any API."""
    name = "scripted"

    def __init__(self, replies):
        self.replies, self.i = list(replies), 0

    def chat(self, messages):
        r = self.replies[min(self.i, len(self.replies) - 1)]
        self.i += 1
        return (r if isinstance(r, str) else json.dumps(r)), 100, 20


def parse_action(text):
    try:
        a = json.loads(text)
    except ValueError:
        s, e = text.find("{"), text.rfind("}")
        if s < 0 or e < s:
            return None
        try:
            a = json.loads(text[s:e + 1])
        except ValueError:
            return None
    return a if isinstance(a, dict) and "action" in a else None


class LlmAgent:
    def __init__(self, model, name=None):
        self.model, self.name = model, name or f"llm:{getattr(model, 'name', 'model')}"

    def run(self, page, base, task, max_steps, timeout):
        ui = Ui(page, base, max_steps)
        res = AgentResult()
        ui.goto("/")
        history, bad = [], 0
        for _ in range(max_steps + 5):
            snap = page.evaluate(SNAPSHOT_JS)
            obs = f"URL: {page.url}\nPAGE TEXT:\n{snap['text']}\nELEMENTS:\n{json.dumps(snap['elements'])}"
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"TASK: {task.instruction}\n\nRECENT ACTIONS: {history[-6:]}\n\n{obs}"}]
            text, tin, tout = self.model.chat(msgs)
            res.tokens_in += tin
            res.tokens_out += tout
            act = parse_action(text)
            if not act:
                bad += 1
                history.append("invalid reply")
                if bad >= 3:
                    res.note = "three invalid replies"
                    break
                continue
            kind = act["action"]
            sel = f"[data-ar-id=\"{act.get('id')}\"]"
            try:
                if kind == "finish":
                    res.note = str(act.get("reason", ""))[:200]
                    break
                if kind == "goto":
                    ui.goto(str(act["url"]))
                elif kind == "click":
                    ui.click(sel)
                elif kind == "fill":
                    ui.fill(sel, str(act.get("text", "")))
                elif kind == "select":
                    ui.select(sel, str(act["value"]))
                else:
                    bad += 1
                    history.append(f"unknown action {kind}")
                    continue
                history.append(f"{kind} {act.get('id', act.get('url', ''))}")
            except StepLimit:
                raise
            except Exception as e:  # a bad element id is the model's mistake, not a crash
                history.append(f"{kind} failed: {type(e).__name__}")
                bad += 1
                if bad >= 6:
                    res.note = "too many failed actions"
                    break
        res.steps = ui.steps
        return res
