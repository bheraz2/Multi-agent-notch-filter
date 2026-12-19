---
title: 60 Hz notch filter for ECG front-end
version: 1.0
owner: instructor (read-only for agents)
---

# Design specification

## 1. Purpose
Remove 60 Hz mains interference from a single-lead ECG sampled at 500 Hz,
while leaving the clinically relevant band (0.5–40 Hz) untouched.

## 2. Algorithm requirements
| Parameter | Value | Note |
|---|---|---|
| Sample rate `fs` | 500 Hz | |
| Notch frequency `f0` | 60 Hz | North America mains |
| −3 dB bandwidth `BW` | 3 Hz (Q = 20) | tolerance ±0.5 Hz |
| Attenuation at f0 | ≤ −40 dB | with quantized coefficients |
| DC / passband gain | 0 dB ± 0.1 dB | |
| Pole radius | < 0.995 | stability margin |
| Filter type | 2nd-order IIR, Direct Form I | |

## 3. Stimulus requirements
- Length N = 2000 samples (4 s).
- **Clean** signal: synthetic ECG (P-QRS-T, 72 bpm), peak 0.5 FS.
- **Polluted** signal = clean + 0.25·sin(2π·60t + 0.3) + 0.05·sin(2π·0.33t) + 0.005·N(0,1), seed 572.
- Hum reduction measured after a 500-sample start-up: ≥ 30 dB.

## 4. Hardware interface (fixed)
```
module notch_iir_df1 #(DATA_W=16, ACC_W=40)
  (input clk, rst_n, in_valid, input signed [15:0] in_data,
   output out_valid, output signed [15:0] out_data);
```
- One sample accepted per cycle where `in_valid=1`; `in_valid` may drop (bubbles).
- Latency exactly 1 clock: `out_valid` is `in_valid` delayed by one cycle.
- Asynchronous active-low reset clears all state to 0.
- Coefficients come from the generated package `notch_coeffs_pkg` (see §5).

## 5. Data contract between agents
| File | Producer | Consumer | Format |
|---|---|---|---|
| `data/stim_noisy.hex` | matlab_agent | sim_agent (DUT input) | 2000 lines, `%04X` two's complement Q1.15 |
| `data/golden_out.hex` | matlab_agent | sim_agent (expected) | same |
| `data/filter_params.json` | matlab_agent | rtl_agent, hub, doc_agent | see skill `notch-filter-design` |
| `rtl/notch_coeffs_pkg.sv` | `scripts/gen_coeff_pkg.py` | rtl_agent, sim | generated, never hand-edited |
| `sim/out/sim_summary.json` | `scripts/summarize_sim.py` | sim_agent, hub | JSON |

Bit-exact arithmetic is defined in `spec/fixed_point_contract.md`.
Acceptance limits (machine-readable) are in `spec/acceptance.json`.
