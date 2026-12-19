#!/usr/bin/env python3
"""Proven script: append one event to logs/events.jsonl (append-only audit log).

  python3 scripts/log_event.py <actor> <event> ['{"key": "value"}']

Example:
  python3 scripts/log_event.py hub route '{"iteration":2,"to":"rtl_agent","reason":"1-LSB mismatches"}'
"""
import json
import sys

import handoff_lib as H


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    actor, event = sys.argv[1], sys.argv[2]
    if actor not in H.AGENTS:
        print(json.dumps({"ok": False, "error": f"actor must be one of {H.AGENTS}"}))
        return 2
    try:
        detail = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    except json.JSONDecodeError as e:
        print(json.dumps({"ok": False, "error": f"detail is not JSON: {e}"}))
        return 2
    rec = H.log_event(actor, event, detail)
    print(json.dumps({"ok": True, "ts": rec["ts"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
