# Multi-Agent MATLAB → RTL → Simulation

### Fixed-point ECG notch filter · SystemVerilog · Cadence Xcelium

A 60 Hz IIR notch filter taken from a MATLAB reference model to a fixed-point SystemVerilog implementation and a self-checking simulation. A hub coordinates four Claude Code agents through structured handoffs, with human review of arithmetic, tool failures, and deliberately injected bugs.

**Recorded lab result: 2,000 samples checked · 0 mismatches · 0 LSB maximum error.**

Developed by **Bryan Heraz** for COMPE 572 at San Diego State University, using the instructor-provided agent framework. Includes a **60 Hz + 120 Hz cascade extension** with reference vectors and a separate testbench.

[RTL design](rtl/notch_iir_df1.sv) · [Testbench](tb/tb_top.sv) · [Verification evidence](docs/verification.md) · [Original lab report](docs/final_report.md)

![Quantized notch response and synthetic ECG reference waveforms](docs/assets/filter-results.svg)

## Engineering highlights

- **Bit-exact arithmetic:** Q1.15 samples, Q2.14 coefficients, a signed 40-bit accumulator, round-half-up, and saturation before feedback.
- **Streaming RTL:** one accepted sample per valid clock cycle, one-cycle registered output, asynchronous active-low reset, and state held during invalid cycles.
- **Model-to-RTL verification:** compare each valid output against committed MATLAB golden vectors, including periodic input bubbles.
- **Traceable agent workflow:** JSON handoffs record tasks, ownership, results, and input/output fingerprints; the hub routes failures to the responsible agent.
- **Debugging and extension:** investigate missing valid gating and rounding, diagnose simulator-wrapper incompatibility, and compose a second notch stage at 120 Hz.

## Results

| Check | Result | Evidence |
|---|---:|---|
| 60 Hz RTL regression | 2,000 checked, 0 errors, max error 0 LSB | [H-030 simulation handoff](handoff/H-030_sim_agent_to_hub.json) |
| Response at 60 Hz | −73.37 dB | [Quantized design metrics](data/filter_params.json) |
| Measured −3 dB bandwidth | 2.99 Hz | Target: 3 ± 0.5 Hz |
| DC gain / pole radius | 0 dB / 0.98133 | Unity DC gain; poles inside unit circle |
| 60 Hz hum reduction | 67.84 dB | Golden output; first 500 samples excluded |
| Saturated samples | 0 | Recorded MATLAB metrics |
| Reference-vector checks | 2,000/2,000 per output, no mismatches | [Fresh portfolio checks](docs/portfolio_checks.json) |

The Xcelium result is preserved from the lab handoff; raw `sim/out/` logs were excluded from the submitted archive. Python checks were rerun when preparing this repository. The cascade's reference vectors pass recomputation, but **a completed cascade RTL simulation is not established by the included handoffs**. See [verification scope and limitations](docs/verification.md).

## Hardware architecture

The base design is a second-order Direct Form I filter sampled at **500 Hz**. Each accepted input computes:

```text
acc = b0*x + b1*x1 + b2*x2 - a1*y1 - a2*y2
out = saturate_int16((acc + 8192) >>> 14)
```

The saturated output updates feedback state. The four delay registers advance only when `in_valid` is high. See the [fixed-point contract](spec/fixed_point_contract.md) for exact semantics.

| Interface | Meaning |
|---|---|
| `clk`, `rst_n` | Clock and asynchronous active-low reset |
| `in_valid`, signed `in_data[15:0]` | Input sample acceptance |
| `out_valid`, signed `out_data[15:0]` | Registered valid output |

The [cascade](rtl/notch_cascade.sv) connects the existing 60 Hz stage to a 120 Hz stage through a 16-bit intermediate sample and its valid signal. Its two registered stages give two cycles of latency.

## Agent workflow

| Role | Responsibility |
|---|---|
| Hub | Route tasks, validate handoffs, log overrides, escalate blocked work |
| MATLAB agent | Design coefficients, generate synthetic ECG, export bit-exact golden vectors |
| RTL agent | Implement the fixed-point datapath and run static/compile checks |
| Simulation agent | Build the testbench, compare outputs, summarize errors |
| Documentation agent | Render the progress log and summarize recorded results |

Agents exchange work through `handoff/` rather than direct messages. The [agent definitions](.claude/agents) and [routing script](scripts/route.py) are included, along with the original [event log](logs/events.jsonl).

## Run the project

Run commands from the repository root. **Python 3** is enough to inspect and validate the committed reference data:

```bash
git clone https://github.com/bheraz2/multi-agent-notch-filter.git
cd multi-agent-notch-filter
make check
```

With a licensed **Cadence Xcelium** installation available on `PATH`:

```bash
make simulate       # Single 60 Hz notch, 2000 samples
make cascade        # 60 Hz + 120 Hz cascade
```

A successful simulation must report `SIM_RESULT: PASS checked=2000 errors=0 max_abs_err=0`. Check the summary's status as well as the process exit code. Logs and summaries are written under `sim/out/`.

To regenerate the model with **MATLAB**:

```bash
bash scripts/run_matlab.sh gen_notch_vectors
python3 scripts/gen_coeff_pkg.py
bash scripts/run_matlab.sh gen_notch_cascade
```

The lab used MATLAB R2021b and Xcelium 25.03. The wrappers contain Octave/Icarus fallback paths, but those paths have not been validated for this portfolio release. See [setup and troubleshooting](docs/running.md), particularly for the Volta container bridge.

## Repository guide

| Directory | Contents |
|---|---|
| `matlab/` | Single-stage and cascade reference models |
| `rtl/` | SystemVerilog datapaths and generated coefficient package |
| `tb/` | Self-checking testbenches |
| `data/` | Committed coefficients, input samples, and golden vectors |
| `spec/` | Design requirements, arithmetic contract, acceptance limits |
| `scripts/` | Original lab runners, gates, routing, and reporting utilities |
| `.claude/`, `interfaces/` | Agent setup, permissions, handoff schema |
| `handoff/`, `logs/` | Recorded lab tasks, results, and event history |
| `docs/`, `tools/` | Reports, portfolio verification, plotting and vector-check utilities |

## Credits and scope

This is an **AI-assisted academic engineering project**, not a claim that every file was written manually. Bryan's project work involved operating and reviewing the MATLAB-to-RTL flow, debugging integration issues, conducting bug-injection exercises, and extending the design. The starter framework, specifications, and lab utilities were supplied for COMPE 572 by **Zdravko Lukic**; Claude Code agents generated implementation and documentation artifacts under that framework.

The repository demonstrates functional simulation and fixed-point modeling. It does not claim UVM, formal verification, FPGA deployment, synthesis timing closure, or clinical validation. See [attribution and publication notes](ATTRIBUTION.md).
