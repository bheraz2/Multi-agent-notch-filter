#!/usr/bin/env python3
"""Proven script: quality gate on the MATLAB agent's exports.

Checks that every file named in data/filter_params.json exists, has the
right length and legal 16-bit hex, and that the filter meets the spec limits
in spec/acceptance.json. Prints one JSON line; exit 0 only if all gates pass.
"""
import json
import sys
from pathlib import Path

import golden_contract

ROOT = Path(__file__).resolve().parent.parent


def read_hex(path, n_expected):
    vals = []
    for i, ln in enumerate(path.read_text().split(), 1):
        if len(ln) != 4:
            raise ValueError(f"{path.name}:{i} expected 4 hex digits, got {ln!r}")
        v = int(ln, 16)
        vals.append(v - 0x10000 if v & 0x8000 else v)
    if len(vals) != n_expected:
        raise ValueError(f"{path.name}: {len(vals)} lines, expected {n_expected}")
    return vals


def main():
    gates, fails = {}, []
    try:
        par = json.loads((ROOT / "data/filter_params.json").read_text())
        acc = json.loads((ROOT / "spec/acceptance.json").read_text())["matlab"]
        n = int(par["design"]["n_samples"])
        for key in ("stim_noisy", "stim_clean", "golden_out"):
            read_hex(ROOT / "data" / par["files"][key], n)
        gates["files"] = True
    except Exception as e:  # report, never crash: the hub needs a JSON answer
        print(json.dumps({"status": "FAIL", "gate": "files", "error": str(e)[:200]}))
        return 1

    m = par["metrics"]
    checks = {
        "attenuation_at_f0_db": m["attenuation_at_f0_db"] <= acc["max_attenuation_at_f0_db"],
        "bw_3db_measured_hz": abs(m["bw_3db_measured_hz"] - par["design"]["bw_hz"]) <= acc["bw_tolerance_hz"],
        "gain_dc_db": abs(m["gain_dc_db"]) <= acc["max_passband_deviation_db"],
        "pole_radius": m["pole_radius"] < acc["max_pole_radius"],
        "hum_reduction_db": m["hum_reduction_db"] >= acc["min_hum_reduction_db"],
        "saturated_samples": m["saturated_samples"] == 0,
    }
    gc = golden_contract.check(ROOT)
    checks["golden_contract"] = bool(gc) and gc["mismatches"] == 0
    fails = [k for k, ok in checks.items() if not ok]
    out = {"status": "PASS" if not fails else "FAIL", "failed_gates": fails,
           "metrics": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()
                       if k in checks or k == "fix_vs_float_max_lsb"},
           "coeff_int": par["coeff_int"]}
    print(json.dumps(out, separators=(",", ":")))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
