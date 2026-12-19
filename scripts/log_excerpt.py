#!/usr/bin/env python3
"""Proven script: bounded, read-only excerpt of a tool log.

Replaces free-form `grep`/`tail` for agents. Only files under logs/ or sim/out/,
at most 40 lines returned, so a 50k-line log can never flood the context.

  python3 scripts/log_excerpt.py sim/out/xrun.log --pattern '\\*E,' --max 20
  python3 scripts/log_excerpt.py logs/matlab.log --tail 15
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _is_rel(p, base):
    # Python 3.8-compatible replacement for Path.is_relative_to (3.9+)
    try:
        p.relative_to(base)
        return True
    except ValueError:
        return False
ALLOWED_DIRS = [ROOT / "logs", ROOT / "sim" / "out"]
HARD_MAX = 40


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--pattern", help="Python regex; returns matching lines with line numbers")
    ap.add_argument("--tail", type=int, default=0)
    ap.add_argument("--max", type=int, default=20)
    a = ap.parse_args()

    f = (ROOT / a.log).resolve()
    if not any(_is_rel(f, d.resolve()) for d in ALLOWED_DIRS) or not f.is_file():
        print(json.dumps({"ok": False, "error": "log must be an existing file under logs/ or sim/out/"}))
        return 2
    n = min(a.max, HARD_MAX)
    lines = f.read_text(errors="replace").splitlines()
    if a.pattern:
        try:
            rx = re.compile(a.pattern)
        except re.error as e:
            print(json.dumps({"ok": False, "error": f"bad regex: {e}"}))
            return 2
        hits = [(i + 1, l[:200]) for i, l in enumerate(lines) if rx.search(l)]
    else:
        start = max(0, len(lines) - (a.tail or n))
        hits = [(i + 1, l[:200]) for i, l in enumerate(lines[start:], start)]
    print(json.dumps({"ok": True, "log": a.log, "total_lines": len(lines), "matches": len(hits),
                      "lines": [f"{i}: {l}" for i, l in hits[:n]]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
