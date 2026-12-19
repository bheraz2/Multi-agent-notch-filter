# AGENTS.md — same content as CLAUDE.md for other agent tools (Codex, Gemini CLI, Cursor, Copilot)

This file is loaded into EVERY session. Keep it short; details live in skills.

## What this repo does
MATLAB golden model → fixed-point RTL → self-checking simulation → documentation,
orchestrated by the **VLSI hub** (the main session) and four subagents.

## Roles (hub-and-spoke — subagents never talk to each other directly)
| Agent | Owns (may write) | Reads | Proven scripts it runs |
|---|---|---|---|
| hub (you, main session) | `handoff/` (via script) | result messages, summaries | `hub_status.py`, `route.py`, `make_handoff.py`, `validate_handoff.py`, `log_event.py` |
| matlab-agent | `matlab/`, `data/` | `spec/` | `run_matlab.sh`, `check_matlab_outputs.py` |
| rtl-agent | `rtl/` | `spec/`, `data/filter_params.json` | `gen_coeff_pkg.py`, `check_rtl_static.py`, `run_xrun.sh --compile-only` |
| sim-agent | `tb/`, `sim/` | `spec/`, `data/`, `rtl/` (read-only) | `run_xrun.sh`, `summarize_sim.py`, `log_excerpt.py` |
| doc-agent | `docs/` | `logs/`, `handoff/` | `render_report.py` |

## Hard rules
1. Agents exchange work ONLY through `handoff/H-xxx_*.json`, created with
   `python3 scripts/make_handoff.py` (schema: `interfaces/handoff.schema.json`).
2. Run tools ONLY through `scripts/`. Never paste full logs into context — read the
   JSON summary the script prints. Full logs stay on disk for humans.
   Do not list folders (`ls` and `find` are blocked): Read the path you expect, and call scripts by repo-relative path.
3. `spec/`, `interfaces/`, `scripts/`, `.claude/` are read-only for agents (hook + permissions).
4. Never edit a file another agent owns. If you think it is wrong, raise an `issue`
   with `suspected_owner` in your result message.
5. The bit-exact contract is `spec/fixed_point_contract.md`. Golden output must match RTL with 0 errors.
6. The hub routes with `python3 scripts/route.py` (the routing table as code) and may
   override it only with a logged reason. It stops when route.py says `escalate` or `done`.

## Start a run
`/vlsi-hub` (skill in `.claude/skills/vlsi-hub/`).
