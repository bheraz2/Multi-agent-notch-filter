# Running and reproducing the project

## Fast checks without EDA tools

From the repository root:

```bash
python3 scripts/check_matlab_outputs.py
python3 scripts/check_rtl_static.py
python3 tools/check_vectors.py
```

`make check` runs all three. The MATLAB-output gate checks file formats, stored metrics against acceptance limits, and independently recomputes the single-stage integer output. The portfolio vector checker recomputes the single-stage and cascade outputs. Neither replaces RTL simulation. The static checker is a source-pattern check, not a synthesizer or formal proof.

The committed vectors make these checks independent of a MATLAB license. Regenerating noise in another MATLAB/Octave version may change exact vector contents; regenerate related golden data and rerun simulation together.

## Xcelium

With a licensed `xrun` executable on PATH:

```bash
bash scripts/run_xrun.sh --compile-only
bash scripts/run_xrun.sh
bash scripts/run_xrun.sh --cascade
```

Outputs include `sim/out/xrun.log`, `sim_summary.json`, `xrun_cascade.log`, and `sim_summary_cascade.json`. These runtime outputs are ignored by Git. Read the JSON status; the original single-stage wrapper does not propagate every simulator failure through its shell exit status.

The default stimulus length is 2000. For the base regression, `env N=500 bash scripts/run_xrun.sh` selects a shorter run. The default benches insert a bubble after every seven input samples. A passing sample comparison does not by itself establish reset, protocol, or mutation coverage.

## Volta lab setup

The course environment used:

```bash
module load claude_eda
cd /path/to/multi-agent-notch-filter
claude-eda claude
```

Some versions of the Volta Xcelium bridge accepted only a direct source-file list followed by `-top`. The lab wrapper also uses `-compile`, `-xmlibdirpath`, `-timescale`, `-f`, `-l`, and plusargs, which that restricted bridge rejected. Loading a host Cadence module does not automatically change the bridge's allowlist inside the container.

If a run returns `NO_RESULT`, inspect the log and bridge diagnostics. Use a compatible administrator-provided environment or the licensed host environment, and retain the result in the run history. Do not treat a no-stimulus RTL-top run as the 2000-sample regression. A mixed-timescale elaboration error is also distinct from a coefficient or arithmetic error.

The archived wrapper is preserved; this repository does not modify the lab server's bridge or permission policy.

## Agent workflow versus standalone checks

`CLAUDE.md`, `AGENTS.md`, and `.claude/` describe the original agent ownership and executable allowlist. The portfolio tools in `tools/` and the Makefile are human-invoked utilities, not additions to that allowlist.

The committed `handoff/` and `logs/events.jsonl` are historical evidence. Do not rerun report generation on them expecting a fresh simulation: it summarizes recorded results. Preserve this snapshot before starting a new lab run.

## Rebuild the README chart

With NumPy and Matplotlib installed:

```bash
python3 tools/plot_results.py
```

This renders `docs/assets/filter-results.svg` from the committed coefficient JSON and vectors. The lower panel shows golden-model samples, not captured RTL waveforms.
