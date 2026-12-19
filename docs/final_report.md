# 60 Hz notch filter -- agentic flow report

**Run:** `run-20261125-153854` · **Result:** PASS · **Iterations:** 3 · **Messages:** 33

_Numbers in this report are rendered by `scripts/render_report.py --final` from data/, handoff/ and logs/. The narrative paragraphs were written by the documentation agent and must cite only these numbers._

## Design

| parameter | value |
|---|---|
| fs / f0 / BW | 500 Hz / 60 Hz / 3 Hz (Q = 20) |
| formats | data Q1.15, coefficients Q2.14, accumulator 40 bit |
| rounding / overflow | floor((acc+2^13)/2^14) / saturate |
| coefficients (Q2.14) | b0=16081 b1=-23445 b2=16081 a1=-23445 a2=15778 |

## Key metrics (golden model)

| metric | value | limit |
|---|---|---|
| attenuation_at_f0_db | -73.370 | <= -40.0 |
| gain_dc_db | 0 | 0 ± 0.1 |
| bw_3db_measured_hz | 2.990 | 3 ± 0.5 |
| pole_radius | 0.981 | < 0.995 |
| hum_reduction_db | 67.841 | >= 30.0 |
| fix_vs_float_max_lsb | 5 |  |
| saturated_samples | 0 | 0 |

## Verification

| item | value |
|---|---|
| final simulation (H-030) | PASS |
| samples checked / errors / max abs error | 2000 / 0 / 0 |
| simulations run | 5 |

## Iteration history

### Iteration 1

| id | from → to | status | summary |
|---|---|---|---|
| H-001 | hub → matlab_agent | pending | Start of run: golden model first |
| H-002 | matlab_agent → hub | done | Notch designed: atten -73.4 dB, BW 2.99 Hz, hum -67.8 dB, 0 saturated; all gates PASS |
| H-003 | hub → rtl_agent | pending | Golden model passed its gates: implement or refresh the RTL |
| H-004 | rtl_agent → hub | failed | gen_coeff_pkg.py FAIL: data/filter_params.json design block has no coef_w key, only coef_frac=14 and data_w=16. Suspected owner matlab_agent: add design.coef_w=16 to params JSON. RTL not written; I cannot edit data or scripts. |
| H-005 | hub → matlab_agent | pending | Fix params JSON: missing design.coef_w |
| H-006 | matlab_agent → hub | done | Added design.coef_w=16 to filter_params.json; all gates PASS |
| H-007 | hub → rtl_agent | pending | Golden model passed its gates: implement or refresh the RTL |
| H-008 | rtl_agent → hub | failed | Wrote DF-I datapath (40-bit acc, +RND >>> 14, saturate, state gated by in_valid); static check PASS. run_xrun.sh --compile-only returned NO_RESULT twice (no COMPILE_OK/COMPILE_ERROR, no tool_errors, suspected_owner hub) - likely environment/script issue, not an RTL error I can see; compile unconfirmed. |
| H-009 | hub → sim_agent | pending | RTL written; verify compile and run regression |
| H-010 | sim_agent → hub | done | PASS: checked 2000, errors 0, max_abs_err 0. Full run_xrun.sh works in this environment (xrun.log produced), so the earlier NO_RESULT was from compile-only mode, not the TB or RTL. |
| H-011 | hub → doc_agent | pending | Simulation passed: render progress log and final report |
| H-012 | doc_agent → hub | done | Progress log rendered; final report narrative written (2 placeholders filled); Design and Key metrics sections not rendered, issue raised |
| H-013 | hub → sim_agent | pending | Rtl/notch_iir_df1.sv changed after H-010: that result is stale and must not be reused |
| H-014 | sim_agent → hub | done | PASS: checked 2000, errors 0, max_abs_err 0 after RTL change. |
| H-015 | hub → doc_agent | pending | Simulation passed: render progress log and final report |
| H-016 | doc_agent → hub | done | Progress log rendered; final report narrative written (2 placeholders filled) |

The golden model passed its gates (H-002). The RTL agent could not build the coefficient package until `design.coef_w` was added to `data/filter_params.json`, which the matlab agent did (H-004, H-006). The DF-I datapath was then written (H-008), and the first regression passed with 2000 checked and 0 errors (H-010). H-010 went stale after a later RTL change, and the re-run also passed (H-013, H-014).

### Iteration 2

| id | from → to | status | summary |
|---|---|---|---|
| H-017 | hub → rtl_agent | pending | Fix missing if (in_valid) gating (Bug C); static check FAIL valid_gating while earlier sim PASS H-014 on same RTL hash |
| H-018 | rtl_agent → hub | done | Restored if (in_valid) gating around x1,x2,y1,y2,out_data updates in always_ff; out_valid <= in_valid stays ungated (valid_gating fix). Static check PASS; compile-only 0 errors (script printed NO_RESULT, log shows errors: 0) |
| H-019 | hub → sim_agent | pending | RTL delivered: verify against golden vectors |
| H-020 | sim_agent → hub | done | PASS: checked 2000, errors 0, max_abs_err 0. |
| H-021 | hub → doc_agent | pending | Simulation passed: render progress log and final report |
| H-022 | doc_agent → hub | done | Progress log rendered; final report narrative written (3 placeholders filled); Bug C documented from H-014, H-017, H-018, H-020; compile-only NO_RESULT and RTL provenance flagged for sign-off |
| H-023 | hub → sim_agent | pending | Rtl/notch_iir_df1.sv changed after H-020: that result is stale and must not be reused |
| H-024 | sim_agent → hub | done | PASS: checked 2000, errors 0, max_abs_err 0 after rtl change. |
| H-025 | hub → doc_agent | pending | Simulation passed: render progress log and final report |
| H-026 | doc_agent → hub | done | Progress log rendered; final report narrative written (3 placeholders filled) |

The static check flagged a missing `in_valid` gating (valid_gating) on the RTL whose earlier regression had passed (H-014, H-017). The RTL agent restored the gating and the static check passed (H-018). That regression passed (H-020), went stale after a further RTL change (H-023), and the re-run also passed (H-024).

### Iteration 3

| id | from → to | status | summary |
|---|---|---|---|
| H-027 | hub → rtl_agent | pending | Static check FAIL: missing + RND before the COEF_FRAC shift |
| H-028 | rtl_agent → hub | done | Line 26 changed: acc_shr = (acc + RND) >>> COEF_FRAC (was truncating; rounding hint). Static check PASS. Compile-only returned NO_RESULT (no tool_errors, no COMPILE_ERROR) twice; COMPILE_OK not confirmed, sim agent to verify. |
| H-029 | hub → sim_agent | pending | RTL rounding fixed (H-028): full re-simulation |
| H-030 | sim_agent → hub | done | PASS checked 2000 errors 0 max_abs_err 0, bit exact TB would detect truncation |
| H-031 | hub → doc_agent | pending | Simulation passed: render progress log and final report |
| H-032 | doc_agent → hub | done | Progress log rendered; final report narrative written (4 placeholders filled); sha256 chain mismatch and compile-only NO_RESULT flagged for hub in lessons |
| H-033 | hub → doc_agent | pending | Refresh final report after rounding fix loop (H-027..H-030) |

The static check flagged a missing `+ RND` before the `COEF_FRAC` shift (H-027). The RTL agent changed line 26 to round before shifting (H-028), and the full regression passed with 2000 checked, 0 errors, max_abs_err 0 (H-030). The bench has not been shown to fail on truncation; the static check, not the bench, found this defect. Result: PASS.

## Lessons and human review notes

- The static check caught both the valid gating (H-017) and the rounding (H-027) defects, while the bit-exact regression passed on the earlier RTL. Before sign-off, run a deliberately truncated mutant to show the bench detects truncation.
- The sha256 `e70e179156…` for `rtl/notch_iir_df1.sv` is identical in H-008, H-018, H-028 and H-030, although H-018 and H-028 each describe a change to that file. The handoffs do not show whether the hash is stale or the file reverted. Hub to verify (suspected_owner: hub).
- `COMPILE_OK` is not confirmed in any message; compile-only returned NO_RESULT in H-008, H-018 and H-028. Check the compile status in `sim/out/xrun.log` before sign-off.
- H-010 and H-020 are stale (H-013, H-023). H-030 is the latest simulation, so sign-off depends on the provenance check above.

