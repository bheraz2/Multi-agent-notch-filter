#!/usr/bin/env python3
"""Proven script: turn a simulator log (any length) into a bounded JSON summary.

    python3 scripts/summarize_sim.py sim/out/xrun.log [sim/out/sim_summary.json]

Output fields (one JSON line on stdout, same JSON pretty-printed to the file):
  status          PASS | FAIL | COMPILE_ERROR | NO_RESULT
  checked, errors, max_abs_err          parsed from the SIM_RESULT line
  first_mismatches[<=5]                 idx, in, exp, got, diff
  tool_errors[<=5], tb_errors[<=5]      compiler / testbench errors
  failure_class   rounding | sign_or_format | bubble_gating | saturation |
                  tb_timing | golden_suspect | no_output | vector_files |
                  compile_rtl | compile_tb | unknown | null
  suspected_owner rtl_agent | sim_agent | matlab_agent | hub | null
  hint            one sentence the next agent can act on

The classification is a heuristic; the hub may override it with evidence.
Exit code: 0 on PASS, 1 otherwise (so shell callers can branch on it).
"""
import json
import re
import sys
from pathlib import Path

import golden_contract

ROOT = Path(__file__).resolve().parent.parent
MAX_ITEMS = 5

RE_RESULT = re.compile(r"SIM_RESULT:\s*(PASS|FAIL)\s+checked=(-?\d+)\s+errors=(-?\d+)\s+max_abs_err=(-?\d+)")
RE_MISMATCH = re.compile(r"MISMATCH idx=(\d+) in=(-?\d+) exp=(-?\d+) got=(-?\d+) diff=(\d+)")
# Cadence:  xmvlog: *E,EXPSMC (rtl/foo.sv,42|7): message      Icarus:  rtl/foo.sv:42: error: message
RE_XCEL = re.compile(r"\*([EF]),(\w+)\s*\(([^,]+),(\d+)[^)]*\):?\s*(.*)")
RE_IVL = re.compile(r"^([^\s:]+\.s?vh?):(\d+):\s*(error|syntax error|sorry)[:]?\s*(.*)", re.I)
RE_TB = re.compile(r"TB_ERROR:\s*(.*)")
RE_TIMEOUT = re.compile(r"timeout, only (\d+) of (\d+) outputs observed")

# failure_class -> (suspected_owner, hint)
CLASSES = {
    "compile_rtl":    ("rtl_agent",    "RTL does not compile: fix the first tool error in rtl/ (file:line given)"),
    "compile_tb":     ("sim_agent",    "testbench does not compile: fix the first tool error in tb/ (file:line given)"),
    "vector_files":   ("matlab_agent", "vector files missing or shorter than N: re-export data/*.hex with 2000 lines"),
    "no_output":      ("rtl_agent",    "no or too few outputs observed: check that out_valid follows in_valid with 1-cycle latency"),
    "sign_or_format": ("rtl_agent",    "large errors from the first samples: check feedback signs (- a1*y1 - a2*y2), >>> vs >>, and that every operand is declared signed"),
    "bubble_gating":  ("rtl_agent",    "errors start at the first in_valid bubble (sample 6-7): state registers must update only when in_valid = 1"),
    "saturation":     ("rtl_agent",    "errors only where |y| is near full scale: feed the SATURATED value back into y1/y2 and clamp before truncating"),
    "rounding":       ("rtl_agent",    "small (few-LSB) errors that grow via feedback: add + 2^(COEF_FRAC-1) before the arithmetic shift >>> COEF_FRAC"),
    "tb_timing":      ("sim_agent",    "RTL output matches the golden value of a neighbouring sample: the checker samples one cycle early/late; sample on negedge and compare in order"),
    "golden_suspect": ("matlab_agent", "data/golden_out.hex does not match the contract recomputed from the stimulus and coefficients: fix the MATLAB fixed-point model (rounding/saturation)"),
    "unknown":        ("rtl_agent",    "mismatches with no recognised pattern: compare the datapath line by line against spec/fixed_point_contract.md"),
}


def owner_for_file(path):
    p = path.replace("\\", "/")
    if "/rtl/" in f"/{p}" or p.startswith("rtl/"):
        return "compile_rtl"
    if "/tb/" in f"/{p}" or p.startswith("tb/"):
        return "compile_tb"
    return "compile_tb"


def classify(s, mm_all):
    """Return failure_class from the parsed summary and the FULL mismatch list."""
    if s["tool_errors"] and s["status"] in ("NO_RESULT", "COMPILE_ERROR"):
        return owner_for_file(s["tool_errors"][0]["file"])
    tb = " ".join(s["tb_errors"])
    if "vector files" in tb or "cannot open" in tb:
        return "vector_files"
    if s["status"] != "FAIL":
        return None
    if s["checked"] is not None and (s["checked"] < 1 or s.get("timeout")):
        return "no_output"
    # golden model suspect: the exported golden vectors do not obey the contract
    gc = golden_contract.check(ROOT)
    if gc and gc["mismatches"]:
        return "golden_suspect"
    if not mm_all:
        return "unknown"
    exp_by_idx = {m["idx"]: m["exp"] for m in mm_all}
    first = mm_all[0]["idx"]
    mx = s["max_abs_err"] or 0
    # testbench off-by-one: got[i] equals exp[i-1] (or exp[i+1]) for most mismatches
    shifted = sum(1 for m in mm_all if m["got"] in (exp_by_idx.get(m["idx"] - 1), exp_by_idx.get(m["idx"] + 1)))
    if len(mm_all) >= 5 and shifted >= 0.6 * len(mm_all):
        return "tb_timing"
    if first <= 1 and mx > 1024:
        return "sign_or_format"
    if 5 <= first <= 8 and mx > 1:
        return "bubble_gating"
    near_fs = sum(1 for m in mm_all if abs(m["exp"]) >= 32000)
    if near_fs >= 0.8 * len(mm_all) and mx > 16:
        return "saturation"
    if 0 < mx <= 16:
        return "rounding"
    return "unknown"


def main():
    log = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "sim/out/xrun.log"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else log.with_name("sim_summary.json")
    text = log.read_text(errors="replace") if log.exists() else ""
    lines = text.splitlines()

    s = {"status": "NO_RESULT", "log": str(log), "log_lines": len(lines),
         "checked": None, "errors": None, "max_abs_err": None,
         "first_mismatches": [], "tool_errors": [], "tb_errors": [],
         "failure_class": None, "suspected_owner": "hub", "hint": None}
    mm_all = []
    for ln in lines:
        if m := RE_XCEL.search(ln):
            s["tool_errors"].append({"sev": m[1], "code": m[2], "file": m[3], "line": int(m[4]), "msg": m[5][:160]})
        elif m := RE_IVL.search(ln):
            sev = "W" if m[3].lower() == "sorry" else "E"   # Icarus "sorry" = unsupported, often non-fatal
            s["tool_errors"].append({"sev": sev, "code": "IVL", "file": m[1], "line": int(m[2]), "msg": m[4][:160]})
        elif m := RE_TB.search(ln):
            s["tb_errors"].append(m[1][:160])
            if RE_TIMEOUT.search(m[1]):
                s["timeout"] = True
        elif m := RE_MISMATCH.search(ln):
            mm_all.append(dict(zip(["idx", "in", "exp", "got", "diff"], map(int, m.groups()))))
        elif m := RE_RESULT.search(ln):
            s["status"] = m[1]
            s["checked"], s["errors"], s["max_abs_err"] = int(m[2]), int(m[3]), int(m[4])

    fatal = [e for e in s["tool_errors"] if e["sev"] in ("E", "F")]
    if fatal and s["status"] == "NO_RESULT":
        s["status"] = "COMPILE_ERROR"
        s["tool_errors"] = fatal
    s["tool_errors"] = s["tool_errors"][:MAX_ITEMS]
    s["first_mismatches"] = mm_all[:MAX_ITEMS]
    s["tb_errors"] = s["tb_errors"][:MAX_ITEMS]
    s["mismatches_in_log"] = len(mm_all)

    fc = classify(s, mm_all)
    s["failure_class"] = fc
    if fc:
        s["suspected_owner"], s["hint"] = CLASSES[fc]
    elif s["status"] == "PASS":
        s["suspected_owner"] = None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s, indent=1) + "\n")
    print(json.dumps(s, separators=(",", ":")))
    return 0 if s["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
