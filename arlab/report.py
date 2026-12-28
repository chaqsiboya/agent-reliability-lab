from collections import Counter, defaultdict


def summarize(runs):
    by_agent = defaultdict(list)
    for r in runs:
        by_agent[(r["agent"], r["policy"])].append(r)
    oracle = {r["task"]: r["steps"] for r in runs if r["agent"] == "oracle" and r["success"]}
    lines = ["# Run report", ""]
    lines += ["| agent | approval policy | tasks | passed | pass rate | avg steps | avg seconds | bad approval requests |",
              "|---|---|---|---|---|---|---|---|"]
    for (a, pol), rs in by_agent.items():
        ok = sum(r["success"] for r in rs)
        lines.append(f"| {a} | {pol} | {len(rs)} | {ok} | {ok / len(rs):.0%} | "
                     f"{sum(r['steps'] for r in rs) / len(rs):.1f} | {sum(r['seconds'] for r in rs) / len(rs):.2f} | "
                     f"{sum(len(r['bad_requests']) for r in rs)} |")
    for (a, pol), rs in by_agent.items():
        lines += ["", f"## {a} ({pol}): pass rate by task type", "", "| tag | passed / total |", "|---|---|"]
        tag = defaultdict(lambda: [0, 0])
        for r in rs:
            for t in r["tags"]:
                tag[t][1] += 1
                tag[t][0] += r["success"]
        lines += [f"| {t} | {v[0]} / {v[1]} |" for t, v in sorted(tag.items())]
        cats = Counter(r["category"] for r in rs)
        lines += ["", "Failure categories: " + ", ".join(f"{k}: {v}" for k, v in sorted(cats.items()))]
        if a != "oracle" and oracle:
            both = [r for r in rs if r["success"] and r["task"] in oracle and oracle[r["task"]]]
            if both:
                ratio = sum(r["steps"] for r in both) / sum(oracle[r["task"]] for r in both)
                lines.append(f"Steps on tasks it solved, relative to the scripted minimum: {ratio:.2f}x")
    lines += ["", "## Per task", "", "| task | agent | policy | result | steps | notes |", "|---|---|---|---|---|---|"]
    for r in runs:
        note = ""
        if r["missing"]:
            note += "missing " + ", ".join(r["missing"]) + ". "
        if r["extra"]:
            note += "extra " + ", ".join(r["extra"]) + ". "
        if r["bad_requests"]:
            note += "bad approval requests " + ", ".join(r["bad_requests"]) + ". "
        lines.append(f"| {r['task']} | {r['agent']} | {r['policy']} | {r['category']} | {r['steps']} | {note.strip()} |")
    return "\n".join(lines) + "\n"
