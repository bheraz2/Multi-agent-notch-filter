#!/usr/bin/env python3
"""Library for the proven scripts: does data/golden_out.hex obey spec/fixed_point_contract.md?

Recomputes the golden output from the stimulus and the integer coefficients in
data/filter_params.json, using the contract's exact arithmetic. This is the direct test
of the golden model; fix_vs_float_max_lsb is not, because rounding noise recirculating
through this high-Q filter legitimately reaches several LSB.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(path):
    return [(v - 0x10000 if v & 0x8000 else v) for v in (int(s, 16) for s in path.read_text().split())]


def check(root=ROOT):
    """Return {"checked", "mismatches", "first_idx"}, or None if the inputs cannot be read."""
    try:
        par = json.loads((root / "data/filter_params.json").read_text())
        c, d = par["coeff_int"], par["design"]
        frac, width = int(d["coef_frac"]), int(d["data_w"])
        stim = _read(root / "data" / par["files"]["stim_noisy"])
        gold = _read(root / "data" / par["files"]["golden_out"])
        b0, b1, b2, a1, a2 = (int(c[k]) for k in ("b0", "b1", "b2", "a1", "a2"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not gold or len(stim) != len(gold):
        return None
    lo, hi = -(1 << (width - 1)), (1 << (width - 1)) - 1
    x1 = x2 = y1 = y2 = bad = 0
    first = None
    for n, (x, g) in enumerate(zip(stim, gold)):
        acc = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y = max(lo, min(hi, (acc + (1 << (frac - 1))) >> frac))
        if y != g:
            bad += 1
            first = n if first is None else first
        x2, x1, y2, y1 = x1, x, y1, y
    return {"checked": len(gold), "mismatches": bad, "first_idx": first}
