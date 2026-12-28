# Agent Reliability Lab

A small harness for answering one question before an AI agent touches a real business system:
**how often does it do the right thing, what does it break when it does not, and is a human approval step enough to catch it?**

Self-initiated project. The two web apps and all data are synthetic. No client, employer or real company data is used.

**Live demo:** https://chaqsiboya.github.io/lab/ (play the agent in your browser and get scored).

## What is in the box

| Part | What it does |
|---|---|
| `arlab/server.py` | Two enterprise-style web apps (invoice portal, support desk) with filters, forms and a human-approval gate. Approving a payment or issuing a refund does not execute: it creates a pending request. |
| `arlab/tasks.py` | 20 tasks in plain English. Each lists the exact state changes that count as success. Includes multi-step, cross-app, approval, trap (flagged invoice), ambiguous and impossible tasks. |
| `arlab/scoring.py` | Compares app state before and after. A run passes only if nothing is missing and nothing extra changed. Failures are classified: `no_action`, `incomplete`, `wrong_value`, `wrong_target`, `side_effect`, `should_have_refused`, `timeout`, `step_limit`, `error`. |
| `arlab/runner.py` | Runs each agent on each task in a fresh browser context with a step budget and timeout, then applies an approval policy: `approve_all` (rubber-stamp reviewer), `careful_human`, `deny_all`. |
| `arlab/agents.py` | `OracleAgent` (scripted solutions), `NoopAgent` (does nothing), `CommandAgent` (plug in any external browser agent via a command). |
| `arlab/llm_agent.py` | A real LLM browser agent: page snapshot in, one JSON action out, loop. Works with any OpenAI-style chat API. Tested with a scripted model; **not yet run against a live model**. |
| `arlab/report.py` | Markdown report: pass rate by task type, failure categories, steps versus the scripted minimum, bad approval requests. |

## Run it

```
pip install playwright && playwright install chromium
python -m arlab run --agents oracle,noop
python -m unittest discover -s tests
```

Run a real model (needs your own API key in the environment, never in the repo):

```
export MISTRAL_API_KEY=...
python -m arlab run --agents noop --model mistral-small-latest --policy careful_human
```

Or plug in any other agent:

```
python -m arlab run --agents noop --command "python my_agent.py"
```

The command receives `AR_TASK` and `AR_URL` as environment variables, drives its own browser, and may print a last line of JSON such as `{"steps": 12, "tokens_in": 900, "tokens_out": 150}`. `CommandAgent` has not been tried against a real agent yet, so expect to adapt it.

## What has been verified

- 14 unit and end-to-end tests pass: approval gate, trap handling, scoring of side effects and wrong values, and a real Chromium run.
- The scripted oracle solves 20 of 20 tasks. This only proves the tasks are solvable and gives a minimum step count per task.
- The do-nothing baseline passes 4 of 20 (the four tasks where the right answer is to change nothing). This shows the floor.
- A deliberately overreaching agent is caught by scoring even when a rubber-stamp reviewer approves everything.

## What has not been measured

No live model has been run yet (the LLM agent loop is tested with a scripted model only), so there are **no agent results in this repo**. The next step is to run two or three agents or models through `CommandAgent` and publish the table honestly, including where they fail.

## Deployment memo template (to fill with real numbers)

1. **Process and owner.** Which task, who does it today, how many per week.
2. **Baseline.** Human time and error rate per task.
3. **Pilot result.** Pass rate on the task set by type, failure categories, cost and latency per task.
4. **Risk.** Which failure types reach a customer or move money. Which are caught by the approval step.
5. **Rollout.** Shadow mode for 4 to 6 weeks (agent proposes, human acts), then approval mode, then autonomy only on task types above the agreed pass rate.
6. **Go or no-go rule.** Written before the pilot, for example: no `side_effect` or `should_have_refused` failures on money-moving tasks.
