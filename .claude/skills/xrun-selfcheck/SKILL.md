---
name: xrun-selfcheck
description: How to write the self-checking SystemVerilog testbench tb/tb_top.sv for the notch filter (reads hex vectors, drives in_valid with bubbles, compares bit-exact on negedge, prints one SIM_RESULT line) and how to run Xcelium xrun or Icarus through the lab script. Use for any testbench, regression or simulation-diagnosis task.
allowed-tools: Read Write Edit Bash(./scripts/run_xrun.sh:*) Bash(SIM=iverilog ./scripts/run_xrun.sh:*) Bash(python3 scripts/summarize_sim.py:*) Bash(python3 scripts/log_excerpt.py:*) Bash(python3 scripts/check_rtl_static.py:*) Bash(python3 scripts/make_handoff.py:*)
---

# Self-checking testbench and simulation

The testbench is the judge. It is designed backwards from `scripts/summarize_sim.py`, which parses
its output: bounded log, one verdict line, structured error classes. `reference.md` has the complete
verified `tb_top.sv`; the structure below is what you must keep.

## 1. Structure of tb/tb_top.sv (reference: 148 lines)
```systemverilog
`timescale 1ns/1ps
module tb_top;
  localparam int DATA_W = 16, MAX_N = 65536, MAX_REPORT = 10;
  int n_samples = 2000, bubbles = 1;  string stim_file = "data/stim_noisy.hex", gold_file = "data/golden_out.hex", out_file = "sim/out/rtl_out.hex";
  logic clk = 0, rst_n = 0, in_valid = 0;  logic signed [DATA_W-1:0] in_data = '0;  logic out_valid;  logic signed [DATA_W-1:0] out_data;
  logic [DATA_W-1:0] stim_mem [MAX_N], gold_mem [MAX_N];
  int n_checked = 0, n_errors = 0, max_abs_err = 0, diff, fd_out;  logic signed [DATA_W-1:0] exp_v;   // module-scope temporaries (Icarus)
  always #5 clk = ~clk;                                                                                  // 100 MHz
  notch_iir_df1 dut (.clk, .rst_n, .in_valid, .in_data, .out_valid, .out_data);

  initial begin                                                   // ---- stimulus
    void'($value$plusargs("N=%d", n_samples)); void'($value$plusargs("BUBBLES=%d", bubbles));  // + STIM/GOLD/OUT
    for (int i = 0; i < MAX_N; i++) begin stim_mem[i] = 'x; gold_mem[i] = 'x; end
    $readmemh(stim_file, stim_mem, 0, n_samples-1);  $readmemh(gold_file, gold_mem, 0, n_samples-1);
    if ((^stim_mem[n_samples-1]) === 1'bx || (^gold_mem[n_samples-1]) === 1'bx) begin             // short vector file
      $display("TB_ERROR: vector files shorter than N=%0d (%s, %s)", n_samples, stim_file, gold_file);
      $display("SIM_RESULT: FAIL checked=0 errors=-1 max_abs_err=-1");  $finish;
    end
    fd_out = $fopen(out_file, "w");
    repeat (5) @(posedge clk); rst_n <= 1; repeat (2) @(posedge clk);
    for (int i = 0; i < n_samples; i++) begin
      @(posedge clk); in_valid <= 1; in_data <= $signed(stim_mem[i]);
      if (bubbles != 0 && (i % 7) == 6) begin @(posedge clk); in_valid <= 0; end                 // idle cycle after every 7th sample
    end
    @(posedge clk); in_valid <= 0;
  end

  always @(negedge clk) if (rst_n && out_valid) begin              // ---- checker, race-free on negedge
    exp_v = $signed(gold_mem[n_checked]);  diff = int'(out_data) - int'(exp_v);  if (diff < 0) diff = -diff;
    $fwrite(fd_out, "%04h\n", out_data);
    if (diff != 0) begin n_errors++;
      if (n_errors <= MAX_REPORT) $display("MISMATCH idx=%0d in=%0d exp=%0d got=%0d diff=%0d", n_checked, $signed(stim_mem[n_checked]), exp_v, out_data, diff);
    end
    if (diff > max_abs_err) max_abs_err = diff;  n_checked++;
  end

  initial begin                                                   // ---- end of test + watchdog
    fork wait (n_checked == n_samples);
         begin #(20ns * (n_samples + 100)); $display("TB_ERROR: timeout, only %0d of %0d outputs observed", n_checked, n_samples); end
    join_any  disable fork;  repeat (2) @(posedge clk);  $fclose(fd_out);
    if (n_checked == n_samples && n_errors == 0) $display("SIM_RESULT: PASS checked=%0d errors=0 max_abs_err=0", n_checked);
    else $display("SIM_RESULT: FAIL checked=%0d errors=%0d max_abs_err=%0d", n_checked, n_errors + (n_samples - n_checked), max_abs_err);
    $finish;
  end
endmodule
```
Non-negotiable: the two `SIM_RESULT:` formats and the `MISMATCH idx= in= exp= got= diff=` format
(`summarize_sim.py` parses them); at most `MAX_REPORT` mismatch lines; the bubble every 7th sample;
checker on `negedge`; watchdog; `'x` pre-fill with the last-word check.

## 2. Running (the only way)
```
./scripts/run_xrun.sh                  # xrun -64bit -sv -f sim/filelist.f -top tb_top  +N=2000
SIM=iverilog ./scripts/run_xrun.sh     # Icarus at home; identical verdict
N=500 ./scripts/run_xrun.sh            # shorter regression while debugging the TB itself
WAVES=1 ./scripts/run_xrun.sh          # SHM waves for SimVision (humans only; agents never open waves)
```
The script prints ONE JSON line and writes `sim/out/sim_summary.json`:
```
{"status":"FAIL","checked":2000,"errors":1666,"max_abs_err":8,"first_mismatches":[{"idx":4,"in":-1403,"exp":-1261,"got":-1262,"diff":1},...],
 "tool_errors":[],"tb_errors":[],"failure_class":"rounding","suspected_owner":"rtl_agent","hint":"small (few-LSB) errors ... add + 2^(COEF_FRAC-1) ..."}
```
Full log: `sim/out/xrun.log` (or `iverilog.log`). If the JSON is not enough:
`python3 scripts/log_excerpt.py sim/out/xrun.log --pattern '\*E,|TB_ERROR|MISMATCH' --max 20`.

## 3. Reading a verdict: failure_class → owner (confirm, do not just forward)
| class | evidence to confirm | owner |
|---|---|---|
| `compile_tb` | `tool_errors[0].file` in `tb/` | you -- fix, max 3 attempts |
| `compile_rtl` | `tool_errors[0].file` in `rtl/` | rtl_agent (quote file:line) |
| `vector_files` | `tb_errors` mentions the hex files | matlab_agent |
| `tb_timing` | `got` equals the golden value of the previous/next index | you -- the checker samples at the wrong edge or off by one |
| `rounding` / `sign_or_format` / `bubble_gating` / `saturation` / `unknown` | see the hint; `first_mismatches` pattern | rtl_agent (copy the hint into the issue) |
| `golden_suspect` | `data/golden_out.hex` violates the contract when recomputed from stimulus and coefficients | matlab_agent |
| `no_output` | `checked` = 0 or `TB_ERROR: timeout` | rtl_agent (out_valid) unless your driver never asserted in_valid |

Before blaming the RTL for `unknown`, run `python3 scripts/check_rtl_static.py` -- a static finding is strong evidence.

## 4. Common testbench mistakes (bug E in the lab is one of them)
- Comparing against the wrong golden index, such as index + 1 → mismatches where the output equals a neighbouring golden value (`tb_timing`).
- Sampling `out_data` on `posedge`: do not rely on it. On Icarus it can still report PASS, so that PASS says nothing about timing. Sample on `negedge`.
- Comparing against `gold_mem[i]` indexed by the driver's `i` instead of by `n_checked` → wrong after the first bubble.
- `automatic` variables inside `always` blocks → Icarus error; declare temporaries at module scope.
- Forgetting the `'x` pre-fill → a short vector file looks like real zeros and the test "passes" for the wrong reason.

## Execution rule
The LLM never types shell commands. Its ONLY executable actions are the scripts listed in `allowed-tools`
(also registered in `scripts/registry.json`). One Bash call = one script; no pipes, `;`, `&&`, redirection or `$( )`.
Read files with the Read tool; read logs with `python3 scripts/log_excerpt.py <log> --pattern '<regex>'`.
