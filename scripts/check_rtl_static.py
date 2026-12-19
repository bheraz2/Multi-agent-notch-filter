#!/usr/bin/env python3
"""Proven script: static pre-check of rtl/notch_iir_df1.sv before any simulation.

    python3 scripts/check_rtl_static.py [rtl/notch_iir_df1.sv]

Costs no simulator licence and ~100 tokens, and catches the mistakes the RTL
agent makes most often BEFORE a 2000-sample regression is spent on them.
Every finding names the rule, the line, and what to do. Exit 0 only on PASS.
"""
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
PORTS = ["clk", "rst_n", "in_valid", "in_data", "out_valid", "out_data"]


def main():
    f = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "rtl/notch_iir_df1.sv"
    if not f.exists():
        print(json.dumps({"status": "FAIL", "findings": [{"rule": "exists", "msg": f"{f} not found"}]}))
        return 1
    src = f.read_text(errors="replace")
    code = re.sub(r"//.*", "", src)                      # strip comments for the checks
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    lines = code.splitlines()

    def where(pattern):
        for i, ln in enumerate(lines, 1):
            if re.search(pattern, ln):
                return i
        return None

    findings = []
    def need(cond, rule, msg, line=None):
        if not cond:
            findings.append({"rule": rule, "msg": msg, **({"line": line} if line else {})})

    need(re.search(r"\bmodule\s+notch_iir_df1\b", code), "module_name", "module must be named notch_iir_df1 (spec/design_spec.md §4)")
    need(re.search(r"import\s+notch_coeffs_pkg::\*", code), "package_import", "import notch_coeffs_pkg::* -- coefficients come from the generated package")
    for p in PORTS:
        need(re.search(rf"\b{p}\b", code), "ports", f"port {p} missing from the fixed interface")
    need(re.search(r"\bsigned\b", code), "signed", "data and products must be declared signed (silent unsigned math otherwise)")
    need(">>>" in code, "arith_shift", "use the arithmetic shift >>> COEF_FRAC, never >> (logical shift breaks negative numbers)", where(r">>[^>]"))
    need(re.search(r"\(\s*acc\s*\+\s*RND\s*\)|\+\s*\(\s*1\s*<<<?\s*\(?\s*COEF_FRAC\s*-\s*1|2\*\*\s*\(?\s*COEF_FRAC\s*-\s*1", code),
         "rounding", "round half up: add RND = 1 <<< (COEF_FRAC-1) to acc before the shift (truncation gives few-LSB errors that grow)")
    need(re.search(r"if\s*\(\s*in_valid\s*\)", code), "valid_gating", "state registers (x1,x2,y1,y2) must update only inside if (in_valid)")
    need(re.search(r"out_valid\s*<=\s*in_valid", code), "latency", "out_valid <= in_valid every cycle (exactly one cycle of latency)")
    need(re.search(r"negedge\s+rst_n", code) and re.search(r"!\s*rst_n", code), "reset", "asynchronous active-low reset: always_ff @(posedge clk or negedge rst_n) ... if (!rst_n)")
    need(re.search(r"YMAX|32767|\(2\*\*\(DATA_W-1\)\)\s*-\s*1", code) and re.search(r"YMIN|-32768|-\(2\*\*\(DATA_W-1\)\)", code),
         "saturation", "saturate to [-2^(DATA_W-1), 2^(DATA_W-1)-1] before truncating to DATA_W bits")
    # synthesizability
    for pat, rule, msg in [(r"\binitial\b", "no_initial", "no initial blocks in RTL"),
                           (r"#\s*\d", "no_delays", "no #delays in RTL"),
                           (r"\$display|\$finish|\$fopen", "no_system_tasks", "no $display/$finish in RTL (testbench only)"),
                           (r"\b16'sd\d+|\b16'd\d+|\b-?\d{4,5}\s*;", "no_literal_coeffs", "coefficient values must not be hard-coded; use B0..A2 from the package")]:
        ln = where(pat)
        need(ln is None, rule, msg, ln)
    ln = where(r"always_ff[^\n]*\n?[^\n]*<=\s*in_data")  # crude: state assigned outside in_valid guard is hard to detect statically
    status = "PASS" if not findings else "FAIL"
    out = {"status": status, "file": str(f.relative_to(ROOT)) if _is_rel(f, ROOT) else str(f),
           "lines": len(src.splitlines()), "findings": findings, "suspected_owner": None if status == "PASS" else "rtl_agent"}
    print(json.dumps(out, separators=(",", ":")))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
