#!/usr/bin/env python3
"""PreToolUse hook: the LLM may run ONLY registered proven scripts.

Policy: one Bash call = exactly one invocation of a script listed in
scripts/registry.json. No pipes, no command chaining, no redirection, no
subshells, no other programs (not even `ls` or `cat` -- reading files is done
with the agent's built-in Read tool, log excerpts with scripts/log_excerpt.py).

Claude Code sends the pending tool call as JSON on stdin. Exit code 2 BLOCKS
the call and stderr is shown to the model so it can correct itself.
The model cannot talk its way past this file: it is code, not a prompt.
"""
import json
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY = json.loads((ROOT / "scripts" / "registry.json").read_text())["scripts"]

# Shell metacharacters that would let a command escape the single-script rule.
FORBIDDEN = re.compile(r"[|;&<>`$(){}\\\n\"]|\.\.")
# Optional VAR=value prefixes that a script declares in the registry (e.g. SIM=iverilog).
ENV_ASSIGN = re.compile(r"^([A-Z_]+)=([A-Za-z0-9_.-]+)$")


def block(msg):
    print(f"BLOCKED by guard_bash.py: {msg}\n"
          f"Allowed: one call to a script in scripts/registry.json, e.g. "
          f"'./scripts/run_xrun.sh' or 'python3 scripts/hub_status.py'.", file=sys.stderr)
    return 2


def strip_quoted(cmd):
    """Blank out the contents of SINGLE-quoted strings (the shell expands
    nothing inside them) so JSON arguments such as --metrics '{"a":1}' pass.
    Double quotes are NOT exempt: "$(whoami)" would still be expanded."""
    return re.sub(r"'[^']*'", "''", cmd)


def main():
    try:
        call = json.load(sys.stdin)
    except json.JSONDecodeError:
        return block("unreadable tool call")
    if call.get("tool_name") != "Bash":
        return 0
    cmd = call.get("tool_input", {}).get("command", "").strip()

    if FORBIDDEN.search(strip_quoted(cmd)):
        return block("shell operators (| ; & > < $ ` ( ) ..) are not allowed")
    try:
        argv = shlex.split(cmd)
    except ValueError as e:
        return block(f"cannot parse command ({e})")

    env = {}
    while argv and ENV_ASSIGN.match(argv[0]):
        k, v = ENV_ASSIGN.match(argv[0]).groups()
        env[k] = v
        argv = argv[1:]
    if argv[:1] == ["python3"]:
        argv = argv[1:]
    if not argv:
        return block("empty command")

    script = argv[0][2:] if argv[0].startswith("./") else argv[0]
    entry = REGISTRY.get(script)
    if entry is None:
        return block(f"'{argv[0]}' is not a registered script")
    for k, v in env.items():
        if v not in entry.get("env", {}).get(k, []):
            return block(f"environment setting {k}={v} not allowed for {script}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
