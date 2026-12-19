---
name: fixed-point-rtl
description: SystemVerilog rules and a verified skeleton for bit-exact fixed-point DSP datapaths (signed multiply, sign extension, round-half-up, saturation, valid-gated state). Use when writing or fixing rtl/notch_iir_df1.sv, or when a simulation failure was routed to the RTL agent with a failure_class.
allowed-tools: Read Write Edit Bash(python3 scripts/gen_coeff_pkg.py:*) Bash(python3 scripts/check_rtl_static.py:*) Bash(./scripts/run_xrun.sh:*) Bash(python3 scripts/log_excerpt.py:*) Bash(python3 scripts/make_handoff.py:*)
---

# Fixed-point RTL for the notch filter

## 1. The interface is fixed (spec/design_spec.md §4) -- copy it, do not redesign it
```systemverilog
module notch_iir_df1
  import notch_coeffs_pkg::*;                       // B0,B1,B2,A1,A2, COEF_W, COEF_FRAC -- generated, never typed
#(parameter int DATA_W = 16, parameter int ACC_W = 40)
 (input  logic clk, rst_n, in_valid,
  input  logic signed [DATA_W-1:0] in_data,
  output logic out_valid,
  output logic signed [DATA_W-1:0] out_data);
```

## 2. The datapath, line by line (Direct Form I, 1-cycle latency)
```systemverilog
  localparam int PROD_W = DATA_W + COEF_W;                           // 32
  localparam logic signed [ACC_W-1:0] RND  = ACC_W'(1) <<< (COEF_FRAC - 1);   // 2^13
  localparam logic signed [ACC_W-1:0] YMAX = (2**(DATA_W-1)) - 1;    //  32767
  localparam logic signed [ACC_W-1:0] YMIN = -(2**(DATA_W-1));       // -32768
  logic signed [DATA_W-1:0] x1, x2, y1, y2;                          // state
  logic signed [PROD_W-1:0] p_b0, p_b1, p_b2, p_a1, p_a2;
  logic signed [ACC_W-1:0]  acc, acc_shr;
  logic signed [DATA_W-1:0] y_sat;

  always_comb begin
    p_b0 = B0 * in_data;  p_b1 = B1 * x1;  p_b2 = B2 * x2;           // signed x signed -> signed
    p_a1 = A1 * y1;       p_a2 = A2 * y2;
    acc     = ACC_W'(p_b0) + ACC_W'(p_b1) + ACC_W'(p_b2)
            - ACC_W'(p_a1) - ACC_W'(p_a2);                           // minus on the feedback terms
    acc_shr = (acc + RND) >>> COEF_FRAC;                             // round half up, ARITHMETIC shift
    if      (acc_shr > YMAX) y_sat = DATA_W'(YMAX);                  // saturate before truncating
    else if (acc_shr < YMIN) y_sat = DATA_W'(YMIN);
    else                     y_sat = DATA_W'(acc_shr);
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin x1 <= '0; x2 <= '0; y1 <= '0; y2 <= '0; out_data <= '0; out_valid <= 1'b0; end
    else begin
      out_valid <= in_valid;                                         // latency = exactly 1
      if (in_valid) begin                                            // state moves ONLY on a valid sample
        x2 <= x1;  x1 <= in_data;
        y2 <= y1;  y1 <= y_sat;                                      // feed back the SATURATED value
        out_data <= y_sat;
      end
    end
endmodule
```
This skeleton is the instructor's verified reference: 2000/2000 bit-exact under Icarus and Xcelium.
Change it only where the task tells you to.

## 3. Before you simulate: `python3 scripts/check_rtl_static.py`
It checks the module name, the package import, all six ports, `signed`, `>>>`, the `+ RND`, the `if (in_valid)` gate,
`out_valid <= in_valid`, the async reset, saturation, and that there are no `initial`/`#`/`$display`/literal coefficients.
Fix every finding; the rule name tells you which line of section 2 to compare against.

## 4. When a failure comes back from the sim agent: failure_class → the line that is usually wrong
| failure_class in the task constraints | symptom | look at |
|---|---|---|
| `rounding` | errors of 1-16 LSB, count grows along the run | the `+ RND` before `>>> COEF_FRAC` -- is it missing, or `>>` instead of `>>>`? |
| `sign_or_format` | large errors from sample 0-1, saturation | signs of `p_a1`, `p_a2` (must be subtracted); an operand declared `logic` without `signed`; `>>` |
| `bubble_gating` | first error at sample 6-7 (the first `in_valid` bubble) | the `if (in_valid)` guard around the state update |
| `saturation` | errors only where `|y|` ≈ 32767 | `y1 <= y_sat` (not the unsaturated `acc_shr`); clamp before `DATA_W'()` |
| `no_output` | `checked` = 0 or a timeout | `out_valid <= in_valid` present? reset polarity? |
| `unknown` | none of the above | compare every line of section 2 against your file; widths of `p_*` and `acc` |

Worked example (dry run, H-006 → H-008): class `rounding`, max 8 LSB. The file had `acc_shr = acc >>> COEF_FRAC;`.
Fix: `acc_shr = (acc + RND) >>> COEF_FRAC;`. Summary written: `Added + RND before >>> COEF_FRAC (H-006 hint: rounding)`.

## 5. Style and synthesizability
`always_comb` for the datapath, `always_ff` for state; no latches, no `initial`, no `#delays`, no `$display`,
no hard-coded coefficient literals (`16'sd16081` is a bug, use `B0`). Header comment cites `spec/fixed_point_contract.md`.
Widths: data 16, products 32, accumulator 40 (sum |coef| < 6 → 3 integer bits suffice; 40 is conservative and free).

## Execution rule
The LLM never types shell commands. Its ONLY executable actions are the scripts listed in `allowed-tools`
(also registered in `scripts/registry.json`). One Bash call = one script; no pipes, `;`, `&&`, redirection or `$( )`.
Read files with the Read tool; read logs with `python3 scripts/log_excerpt.py sim/out/xrun.log --pattern '<regex>'`.
