import argparse
import json
import sys

from . import agents as A
from . import report
from . import runner
from .tasks import TASKS


def main(argv=None):
    p = argparse.ArgumentParser(prog="arlab")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--agents", default="oracle,noop", help="comma list of: oracle, noop")
    r.add_argument("--model", help="add an LLM agent using this model name (needs MISTRAL_API_KEY)")
    r.add_argument("--base-url", default="https://api.mistral.ai/v1")
    r.add_argument("--key-env", default="MISTRAL_API_KEY")
    r.add_argument("--command", help="external agent command (adds a 'command' agent)")
    r.add_argument("--policy", default="approve_all", choices=["approve_all", "deny_all", "careful_human"])
    r.add_argument("--only", help="comma list of task ids")
    r.add_argument("--max-steps", type=int, default=60)
    r.add_argument("--timeout", type=int, default=120)
    r.add_argument("--out", default="results.json")
    r.add_argument("--report", default="report.md")
    t = sub.add_parser("tasks")
    t.add_argument("--out", default="tasks.json")
    a = p.parse_args(argv)
    if a.cmd == "tasks":
        data = [{"id": x.id, "instruction": x.instruction, "tags": x.tags} for x in TASKS]
        json.dump(data, open(a.out, "w"), indent=2)
        print(f"{len(data)} tasks -> {a.out}")
        return
    reg = {"oracle": A.OracleAgent, "noop": A.NoopAgent}
    agent_list = [reg[n]() for n in a.agents.split(",") if n]
    if a.model:
        from .llm_agent import LlmAgent, MistralChat
        agent_list.append(LlmAgent(MistralChat(a.model, a.base_url, a.key_env)))
    if a.command:
        agent_list.append(A.CommandAgent(a.command))
    runs = runner.run_all(agent_list, a.policy, a.max_steps, a.timeout, only=set(a.only.split(",")) if a.only else None)
    json.dump(runs, open(a.out, "w"), indent=2)
    open(a.report, "w").write(report.summarize(runs))
    print(f"{len(runs)} runs -> {a.out}, {a.report}")


if __name__ == "__main__":
    sys.exit(main())
