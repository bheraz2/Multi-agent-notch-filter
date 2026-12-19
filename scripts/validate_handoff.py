#!/usr/bin/env python3
"""Proven script: validate handoff messages against interfaces/handoff.schema.json.

  python3 scripts/validate_handoff.py handoff/H-004_sim_agent_to_hub.json
  python3 scripts/validate_handoff.py --all            # every message in handoff/
  python3 scripts/validate_handoff.py --all --no-hash  # skip stale-artifact check

The stale-hash check matters: if the RTL agent edits rtl/ after the simulation
agent reported PASS, the old PASS message no longer validates.
"""
import json
import sys

import handoff_lib as H


def main():
    args = sys.argv[1:]
    check_hashes = "--no-hash" not in args
    files = sorted(H.HANDOFF.glob("H-*.json")) if "--all" in args else \
        [H.ROOT / a for a in args if not a.startswith("--")]
    report, ok = {}, True
    for f in files:
        try:
            probs = H.validate(json.loads(f.read_text()), check_hashes)
        except (OSError, json.JSONDecodeError) as e:
            probs = [str(e)]
        report[f.name] = probs or "ok"
        ok &= not probs
    print(json.dumps({"valid": ok, "checked": len(files), "results": report}, separators=(",", ":")))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
