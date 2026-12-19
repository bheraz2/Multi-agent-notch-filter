#!/usr/bin/env python3
"""Proven script: compute the hub's next move from the handoff history.

    python3 scripts/route.py            # -> one JSON object

This is the routing table of .claude/skills/vlsi-hub/SKILL.md as code. It
applies, in this order:
  1. escalation already sent                     -> action "stopped"
  2. an open task (no reply yet)                 -> action "wait"
  3. design files changed after the last sim result -> re-verify, never reuse it
  4. iteration cap / retry cap / non-convergence -> action "escalate"
  5. the routing table (who answered, status, suspected owner) -> action "task"
  6. sim PASS documented                         -> action "done"

The hub (an LLM) still reads the output and may override it with a reason it
logs -- but the default move is deterministic, reviewable and the same every run.
The output includes the exact make_handoff.py command and the delegation prompt.
"""
import json
import shlex
import sys

import handoff_lib as H

GOALS = {
    "matlab_agent": ("Generate clean+polluted ECG stimulus, design the 60 Hz notch, run the bit-exact "
                     "golden model and export data/*.hex + data/filter_params.json",
                     "python3 scripts/check_matlab_outputs.py prints status PASS",
                     ["spec/design_spec.md", "spec/fixed_point_contract.md"]),
    "rtl_agent": ("Implement or refresh rtl/notch_iir_df1.sv per the fixed-point contract using the "
                  "generated coefficient package",
                  "python3 scripts/check_rtl_static.py PASS and ./scripts/run_xrun.sh --compile-only prints COMPILE_OK; functional check by sim_agent",
                  ["data/filter_params.json", "spec/fixed_point_contract.md"]),
    "sim_agent": ("Build/refresh the self-checking tb/tb_top.sv and run the regression against the golden vectors",
                  "sim/out/sim_summary.json status PASS, errors 0",
                  ["rtl/notch_iir_df1.sv", "data/golden_out.hex"]),
    "doc_agent": ("Render docs/progress_log.md and write the final report",
                  "docs/progress_log.md and docs/final_report.md exist",
                  []),
}


def cmd(to, iteration, goal, acceptance, inputs, constraints, summary, typ="task", status=None):
    parts = ["python3", "scripts/make_handoff.py", "--from", "hub", "--to", to, "--type", typ,
             "--iteration", str(iteration), "--summary", summary]
    if typ == "task":
        parts += ["--goal", goal, "--acceptance", acceptance]
        for c in constraints:
            parts += ["--constraint", c]
        existing = [p for p in inputs if (H.ROOT / p).exists()]
        if existing:
            parts += ["--inputs"] + existing
    if status:
        parts += ["--status", status]
    return " ".join(shlex.quote(p) for p in parts)


def task(to, iteration, reason, constraints=(), extra_inputs=(), summary=None):
    goal, acc, inputs = GOALS[to]
    inputs = list(inputs) + [p for p in extra_inputs if p not in inputs]
    summary = summary or f"{reason[:1].upper()}{reason[1:]}"[:380]
    return {"action": "task", "to": to, "iteration": iteration, "reason": reason,
            "task": {"goal": goal, "acceptance": acc, "constraints": list(constraints), "inputs": inputs},
            "command": cmd(to, iteration, goal, acc, inputs, constraints, summary),
            "delegation_prompt": f"Use the {to.replace('_', '-')} subagent. Task: <path printed by make_handoff.py>. "
                                 f"Reply with the result msg_id only."}


def doc_task(iteration, reason):
    return task("doc_agent", iteration, reason,
                constraints=["run python3 scripts/render_report.py --final, then fill the narrative placeholders only"])


def escalate(iteration, reason, ids):
    summary = f"ESCALATION: {reason} (see {', '.join(ids)})"[:380]
    return {"action": "escalate", "to": "human", "iteration": iteration, "reason": reason, "related": ids,
            "command": cmd("human", iteration, None, None, [], [], summary, typ="escalation", status="blocked")}


def main():
    acc = json.loads((H.ROOT / "spec/acceptance.json").read_text())["hub"]
    msgs = [json.loads(p.read_text()) for p in sorted(H.HANDOFF.glob("H-*.json"))]
    if not msgs:
        print(json.dumps(task("matlab_agent", 1, "start of run: golden model first"), indent=1))
        return 0

    if any(m["type"] == "escalation" for m in msgs):
        e = [m for m in msgs if m["type"] == "escalation"][-1]
        print(json.dumps({"action": "stopped", "reason": e["summary"], "msg_id": e["msg_id"]}, indent=1))
        return 0
    replied = {m.get("reply_to") for m in msgs}
    open_tasks = [m for m in msgs if m["type"] == "task" and m["msg_id"] not in replied]
    if open_tasks:
        t = open_tasks[-1]
        print(json.dumps({"action": "wait", "to": t["to"], "iteration": t["iteration"], "open_task": t["msg_id"],
                          "reason": f"{t['to']} has not replied to {t['msg_id']} yet",
                          "delegation_prompt": f"Use the {t['to'].replace('_', '-')} subagent. Task: handoff/{t['msg_id']}_hub_to_{t['to']}.json. Reply with the result msg_id only."}, indent=1))
        return 0

    results = [m for m in msgs if m["type"] == "result"]
    design = [m for m in results if m["from"] != "doc_agent"]
    if not design:
        print(json.dumps(task("matlab_agent", 1, "start of run: golden model first"), indent=1))
        return 0
    # A progress-log refresh must not hide the design step that is still pending.
    passed = design[-1]["from"] == "sim_agent" and design[-1]["status"] == "done"
    r = results[-1] if passed else design[-1]
    it, frm, st = r["iteration"], r["from"], r["status"]

    # A simulation result only speaks for the files it hashed.
    sims = [m for m in results if m["from"] == "sim_agent"]
    changed = H.changed_sources(sims[-1]) if sims and frm in ("sim_agent", "doc_agent") else []
    if changed:
        names = ", ".join(changed)
        reason = f"{names} changed after {sims[-1]['msg_id']}: that result is stale and must not be reused"
        if any(p.startswith(("data/", "matlab/")) for p in changed):
            out = task("rtl_agent", it, reason, constraints=[f"changed: {names}", "refresh the coefficient package, then report"])
        else:
            out = task("sim_agent", it, reason, constraints=[f"changed: {names}", "re-run the regression; do not touch rtl/ or data/"])
        print(json.dumps(out, indent=1))
        return 0

    issues = r.get("issues", [])
    owner = issues[0]["suspected_owner"] if issues else (r.get("metrics") or {}).get("suspected_owner")
    hint = (r.get("metrics") or {}).get("hint")
    issue_text = issues[0]["summary"] if issues else None

    def fails_by(agent):
        return [m for m in msgs if m["type"] == "result" and m["from"] == agent and m["status"] == "failed"]

    if st == "blocked" or owner == "human":
        out = escalate(it, f"{frm} is blocked or raised an issue for a human: {issue_text or r['summary']}", [r["msg_id"]])
    elif frm == "matlab_agent" and st == "done":
        out = task("rtl_agent", it, "golden model passed its gates: implement or refresh the RTL")
    elif frm == "matlab_agent":
        n = len([m for m in fails_by("matlab_agent") if m["iteration"] == it])
        if n > acc["max_retries_per_agent"]:
            out = escalate(it, f"matlab_agent failed its gates {n} times in iteration {it}", [m["msg_id"] for m in fails_by("matlab_agent")][-2:])
        else:
            gates = (r.get("metrics") or {}).get("failed_gates") or []
            out = task("matlab_agent", it, f"MATLAB gates failed (retry {n} of {acc['max_retries_per_agent']})",
                       constraints=[f"fix failed gate: {g}" for g in gates] or [f"issue: {issue_text or r['summary']}"])
    elif frm == "rtl_agent" and st == "done":
        out = task("sim_agent", it, "RTL delivered: verify against golden vectors")
    elif frm == "rtl_agent":
        n = len([m for m in fails_by("rtl_agent") if m["iteration"] == it])
        if n > acc["max_retries_per_agent"]:
            out = escalate(it, f"rtl_agent failed {n} times in iteration {it}", [r["msg_id"]])
        else:
            out = task("rtl_agent", it, f"RTL agent reported failure (retry {n})", constraints=[f"issue: {issue_text or r['summary']}"])
    elif frm == "sim_agent" and st == "done":
        out = doc_task(it, "simulation passed: render progress log and final report")
    elif frm == "sim_agent":
        sims = [m for m in msgs if m["from"] == "sim_agent" and m["status"] == "failed"]
        if len(sims) >= 2:
            a, b = sims[-1].get("metrics", {}).get("first_mismatches"), sims[-2].get("metrics", {}).get("first_mismatches")
            if a and a == b:
                out = escalate(it, "no convergence: identical first_mismatches in two consecutive sim results", [sims[-2]["msg_id"], sims[-1]["msg_id"]])
                print(json.dumps(out, indent=1)); return 0
        nxt = it + 1 if owner in ("rtl_agent", "matlab_agent") else it
        if nxt > acc["max_iterations"]:
            out = escalate(it, f"iteration {nxt} would exceed max_iterations = {acc['max_iterations']}", [r["msg_id"]])
        elif owner == "matlab_agent":
            out = task("matlab_agent", nxt, f"sim FAIL attributed to the golden model ({r['msg_id']}); downstream RTL/SIM results become stale",
                       constraints=[f"issue: {issue_text or r['summary']}"] + ([f"hint: {hint}"] if hint else []), extra_inputs=["sim/out/sim_summary.json"])
        elif owner == "sim_agent":
            out = task("sim_agent", nxt, f"sim FAIL attributed to the testbench ({r['msg_id']})",
                       constraints=[f"issue: {issue_text or r['summary']}"] + ([f"hint: {hint}"] if hint else []) + ["do not touch rtl/ or data/"])
        else:
            out = task("rtl_agent", nxt, f"sim FAIL attributed to the RTL ({r['msg_id']})",
                       constraints=[f"issue: {issue_text or r['summary']}"] + ([f"hint: {hint}"] if hint else []) + ["do not touch tb/ or data/"],
                       extra_inputs=["sim/out/sim_summary.json"])
    elif frm == "doc_agent":
        n = len([m for m in fails_by("doc_agent") if m["iteration"] == it])
        if st == "done" and (H.ROOT / "docs/final_report.md").exists():
            out = {"action": "done", "iteration": it, "reason": "final report rendered after sim PASS"}
        elif n > acc["max_retries_per_agent"]:
            out = escalate(it, f"doc_agent failed {n} times in iteration {it}", [r["msg_id"]])
        else:
            out = doc_task(it, "simulation passed but the final report is not finished")
    else:
        out = escalate(it, f"unhandled state: {frm} {st}", [r["msg_id"]])
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
