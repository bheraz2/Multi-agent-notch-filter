# Verification evidence and scope

## What the recorded run establishes

[H-030](../handoff/H-030_sim_agent_to_hub.json) records a **PASS** for the single-stage 60 Hz RTL: 2000 checked samples, zero errors, and maximum absolute error of zero. It identifies the RTL, golden data, and testbench by file fingerprints. The raw simulator logs and summary under `sim/out/` were not included in the submitted archive, so the handoff is the retained simulation evidence.

The original [final report](final_report.md) and [progress log](progress_log.md) are preserved as generated. They describe three iterations, tool integration issues, and bug-injection exercises. They are historical documents, not a newly executed sign-off report.

## Fresh portfolio checks

The checks in [portfolio_checks.json](portfolio_checks.json) were executed on the published source/data snapshot while preparing the repository:

- The original MATLAB-output gate passes, including its independently recomputed integer golden-model check.
- The original static checker passes for `rtl/notch_iir_df1.sv`.
- `tools/check_vectors.py` reproduces all 2000 single-stage samples, all 2000 cascade stage-one samples, and all 2000 cascade output samples without mismatches.
- The current RTL, golden file, and testbench match their H-030 fingerprints. This supports identification of the archived snapshot; it does not substitute for rerunning the simulator.

MATLAB and Xcelium were not available in the portfolio-preparation environment. No fresh RTL simulation, synthesis, timing analysis, or hardware measurement is claimed.

## Cascade extension

[H-038](../handoff/H-038_rtl_agent_to_hub.json) records creation of the cascade RTL. [H-039](../handoff/H-039_sim_agent_to_hub.json) explicitly says its testbench was **not simulated**. [H-040](../handoff/H-040_matlab_agent_to_hub.json) records successful cascade golden-model generation. The portfolio checks confirm its vector arithmetic, but a cascade RTL PASS should only be claimed after running `make cascade` and retaining its output.

## Bug-injection lessons

| Injected defect | Detection recorded in the archive | Recovery |
|---|---|---|
| Missing `in_valid` state gating | Static check `valid_gating` (H-017); preceding regression had reported PASS | Gating restored in H-018; regression PASS in H-020 |
| Missing rounding bias before shift | Static check (H-027); preceding regression had reported PASS | Rounding restored in H-028; regression PASS in H-030 |

These records do **not** demonstrate that the dynamic testbench detected the injected mutants. That distinction matters: a passing regression on good RTL is different from evidence that the bench rejects bad RTL. A useful next step is to retain failing mutant runs and add explicit protocol/reset checks, unknown-value checks, and coverage for bubbles and saturation.

Some generated report notes questioned repeated RTL fingerprints. Restoring the same original source after separate deliberate mutations can legitimately produce the same fingerprint. The current file matches H-030; the archive does not retain every mutant source version to reconstruct all intermediate states.

## Metric interpretation

`data/filter_params.json` contains metrics computed from quantized coefficients and the synthetic ECG stimulus. The reported 67.84 dB hum reduction uses tone projection after a 500-sample startup interval. The 5 LSB fixed-versus-floating-point difference is informational and is distinct from the **zero-error RTL-versus-fixed-point** result.

The passband gate in the supplied Python checker tests the stored **DC gain**, not every point of the ECG band. The plotted response is useful context, but the repository does not claim a separately measured full-band ripple limit or clinical performance.
