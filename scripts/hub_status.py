#!/usr/bin/env python3
"""Proven script: compact view of the run state for the hub agent.

Reading ~10 handoff files costs thousands of tokens; this prints ~10 lines.

  python3 scripts/hub_status.py
"""
import json
import sys

import handoff_lib as H


def main():
    acc = json.loads((H.ROOT / "spec/acceptance.json").read_text())["hub"]
    msgs = [json.loads(p.read_text()) for p in sorted(H.HANDOFF.glob("H-*.json"))]
    last_by_agent = {}
    for m in msgs:
        if m["from"] != "hub":
            last_by_agent[m["from"]] = {k: m.get(k) for k in ("msg_id", "status", "iteration", "summary")}
    open_tasks = [m["msg_id"] for m in msgs if m["type"] == "task"
                  and not any(r.get("reply_to") == m["msg_id"] for r in msgs)]
    iteration = max((m["iteration"] for m in msgs), default=0)
    stale = [m["msg_id"] for m in msgs if m["status"] == "done" and H.validate(m, True)]
    failed_by_agent = {}
    for m in msgs:
        if m["type"] == "result" and m["status"] == "failed":
            failed_by_agent[m["from"]] = failed_by_agent.get(m["from"], 0) + 1
    sims = [m for m in msgs if m["from"] == "sim_agent" and m["status"] == "failed"]
    no_convergence = len(sims) >= 2 and sims[-1].get("metrics", {}).get("first_mismatches") == sims[-2].get("metrics", {}).get("first_mismatches")
    escalated = any(m["type"] == "escalation" for m in msgs)
    out = {
        "run_id": H.run_id() if msgs else None,
        "messages": len(msgs),
        "iteration": iteration,
        "max_iterations": acc["max_iterations"],
        "budget_exceeded": iteration > acc["max_iterations"],
        "open_tasks": open_tasks,
        "stale_results": stale,
        "failed_results_by_agent": failed_by_agent,
        "no_convergence": no_convergence,
        "escalated": escalated,
        "last_by_agent": last_by_agent,
        "next": "python3 scripts/route.py",
    }
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
