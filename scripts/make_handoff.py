#!/usr/bin/env python3
"""Proven script: create, validate and log one handoff message.

Agents never hand-write handoff JSON (no typos, no invented hashes, no
missing fields). They call this script with flags:

  # hub -> agent task
  python3 scripts/make_handoff.py --from hub --to rtl_agent --type task --iteration 1 \
      --goal "Implement notch_iir_df1 per spec" \
      --acceptance "scripts/run_xrun.sh status PASS" \
      --constraint "do not edit tb/" --inputs data/filter_params.json spec/fixed_point_contract.md \
      --summary "Start RTL from MATLAB coefficients"

  # agent -> hub result
  python3 scripts/make_handoff.py --from sim_agent --to hub --type result --reply-to H-003 \
      --status failed --outputs sim/out/sim_summary.json --metrics @sim/out/sim_summary.json \
      --issue '{"severity":"error","suspected_owner":"rtl_agent","summary":"1-LSB errors","evidence":"sim/out/sim_summary.json"}' \
      --next rtl_agent --summary "2000 checked, 913 errors, diff<=1"

Prints: {"msg_id": "...", "path": "...", "valid": true}
"""
import argparse
import json
import sys

import handoff_lib as H


def load_json_arg(s):
    if s is None:
        return None
    if s.startswith("@"):
        return json.loads((H.ROOT / s[1:]).read_text())
    return json.loads(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, choices=H.AGENTS)
    ap.add_argument("--to", dest="dst", required=True, choices=H.AGENTS)
    ap.add_argument("--type", required=True, choices=H.TYPES)
    ap.add_argument("--status", default=None, choices=H.STATUSES)
    ap.add_argument("--iteration", type=int, default=None)
    ap.add_argument("--reply-to", default=None)
    ap.add_argument("--goal")
    ap.add_argument("--acceptance")
    ap.add_argument("--constraint", action="append", default=[])
    ap.add_argument("--inputs", nargs="*", default=[])
    ap.add_argument("--outputs", nargs="*", default=[])
    ap.add_argument("--metrics", help="inline JSON or @path/to/file.json")
    ap.add_argument("--issue", action="append", default=[], help="JSON object, repeatable")
    ap.add_argument("--next", default=None, choices=H.AGENTS)
    ap.add_argument("--summary", required=True)
    a = ap.parse_args()

    # A reply inherits iteration from the task it answers.
    iteration = a.iteration
    if iteration is None and a.reply_to:
        for f in H.HANDOFF.glob(f"{a.reply_to}_*.json"):
            iteration = json.loads(f.read_text())["iteration"]
    iteration = iteration or 1
    if a.type == "result":
        if not a.reply_to:
            print(json.dumps({"valid": False, "problems": ["a result must name the task it answers: --reply-to H-nnn"]})); return 1
        if not list(H.HANDOFF.glob(f"{a.reply_to}_*.json")):
            print(json.dumps({"valid": False, "problems": [f"--reply-to {a.reply_to}: no such task in handoff/"]})); return 1

    msg = {
        "schema_version": "1.0",
        "msg_id": H.next_msg_id(),
        "reply_to": a.reply_to,
        "run_id": H.run_id(),
        "iteration": iteration,
        "timestamp": H.now(),
        "from": a.src,
        "to": a.dst,
        "type": a.type,
        "status": a.status or ("pending" if a.type == "task" else "done"),
        "summary": a.summary,
    }
    if a.type == "task":
        msg["task"] = {"goal": a.goal or "", "constraints": a.constraint, "acceptance": a.acceptance or ""}
    try:
        msg["inputs"] = [{"path": p, "sha256": H.sha256(p)} for p in a.inputs]
        msg["outputs"] = [{"path": p, "sha256": H.sha256(p)} for p in a.outputs]
        metrics = load_json_arg(a.metrics)
        issues = [json.loads(i) for i in a.issue]
    except (OSError, json.JSONDecodeError) as e:
        print(json.dumps({"valid": False, "problems": [str(e)]}))
        return 1
    if metrics is not None:
        msg["metrics"] = metrics
    if issues:
        msg["issues"] = issues
    msg["next_suggested"] = a.next

    problems = H.validate(msg)
    if problems:
        print(json.dumps({"valid": False, "problems": problems}))
        return 1

    path = H.HANDOFF / f"{msg['msg_id']}_{a.src}_to_{a.dst}.json"
    path.write_text(json.dumps(msg, indent=2) + "\n")
    H.log_event(a.src, f"handoff_{a.type}", {"msg_id": msg["msg_id"], "to": a.dst, "status": msg["status"],
                                             "iteration": iteration, "summary": a.summary})
    print(json.dumps({"msg_id": msg["msg_id"], "path": str(path.relative_to(H.ROOT)), "valid": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
