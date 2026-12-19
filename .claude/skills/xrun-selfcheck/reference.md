# Reference testbench (level 3, loaded on demand)

The complete, verified `tb_top.sv` from the instructor solution (2000/2000 bit-exact under Icarus 13 and Xcelium).
Copy the structure; keep every `$display` format unchanged.

```systemverilog
// -----------------------------------------------------------------------------
// tb_top.sv  --  Reference output of the simulation agent (COMPE 572 lab)
//
// Self-checking testbench for notch_iir_df1:
//   * reads stimulus and bit-exact golden output exported by the MATLAB agent
//   * drives one sample per in_valid (with optional idle bubbles)
//   * compares every out_valid sample against golden, counts errors
//   * writes the RTL output for offline comparison
//   * prints ONE machine-readable line that scripts/summarize_sim.py parses:
//       SIM_RESULT: PASS|FAIL checked=<n> errors=<n> max_abs_err=<n>
//
// Plusargs (all optional):
//   +N=<samples>  +STIM=<file>  +GOLD=<file>  +OUT=<file>  +BUBBLES=<0|1>
// -----------------------------------------------------------------------------
`timescale 1ns/1ps

module tb_top;

  localparam int DATA_W     = 16;
  localparam int MAX_N      = 65536;
  localparam int MAX_REPORT = 10;

  // ---------------- configuration ----------------
  int    n_samples = 2000;
  int    bubbles   = 1;
  string stim_file = "data/stim_noisy.hex";
  string gold_file = "data/golden_out.hex";
  string out_file  = "sim/out/rtl_out.hex";

  // ---------------- DUT interface ----------------
  logic                     clk = 1'b0;
  logic                     rst_n = 1'b0;
  logic                     in_valid = 1'b0;
  logic signed [DATA_W-1:0] in_data = '0;
  logic                     out_valid;
  logic signed [DATA_W-1:0] out_data;

  logic [DATA_W-1:0] stim_mem [MAX_N];
  logic [DATA_W-1:0] gold_mem [MAX_N];

  logic signed [DATA_W-1:0] exp_v;
  int diff;

  int n_checked   = 0;
  int n_errors    = 0;
  int max_abs_err = 0;
  int fd_out;

  always #5 clk = ~clk;   // 100 MHz

  notch_iir_df1 dut (
    .clk       (clk),
    .rst_n     (rst_n),
    .in_valid  (in_valid),
    .in_data   (in_data),
    .out_valid (out_valid),
    .out_data  (out_data)
  );

  // ---------------- stimulus ----------------
  initial begin
    void'($value$plusargs("N=%d",       n_samples));
    void'($value$plusargs("BUBBLES=%d", bubbles));
    void'($value$plusargs("STIM=%s",    stim_file));
    void'($value$plusargs("GOLD=%s",    gold_file));
    void'($value$plusargs("OUT=%s",     out_file));

    for (int i = 0; i < MAX_N; i++) begin
      stim_mem[i] = 'x;
      gold_mem[i] = 'x;
    end
    $readmemh(stim_file, stim_mem, 0, n_samples-1);
    $readmemh(gold_file, gold_mem, 0, n_samples-1);
    // reduction-XOR is X if any bit is X (portable across simulators)
    if ((^stim_mem[n_samples-1]) === 1'bx || (^gold_mem[n_samples-1]) === 1'bx) begin
      $display("TB_ERROR: vector files shorter than N=%0d (%s, %s)",
               n_samples, stim_file, gold_file);
      $display("SIM_RESULT: FAIL checked=0 errors=-1 max_abs_err=-1");
      $finish;
    end

    fd_out = $fopen(out_file, "w");
    if (fd_out == 0) begin
      $display("TB_ERROR: cannot open %s for writing", out_file);
      $finish;
    end

    repeat (5) @(posedge clk);
    rst_n <= 1'b1;
    repeat (2) @(posedge clk);

    for (int i = 0; i < n_samples; i++) begin
      @(posedge clk);
      in_valid <= 1'b1;
      in_data  <= $signed(stim_mem[i]);
      if (bubbles != 0 && (i % 7) == 6) begin   // exercise in_valid gaps
        @(posedge clk);
        in_valid <= 1'b0;
      end
    end
    @(posedge clk);
    in_valid <= 1'b0;
  end

  // ---------------- checker (sample on negedge: race-free) ----------------
  always @(negedge clk) begin
    if (rst_n && out_valid) begin
      exp_v = $signed(gold_mem[n_checked]);
      diff  = int'(out_data) - int'(exp_v);
      if (diff < 0) diff = -diff;
      $fwrite(fd_out, "%04h\n", out_data);
      if (diff != 0) begin
        n_errors++;
        if (n_errors <= MAX_REPORT)
          $display("MISMATCH idx=%0d in=%0d exp=%0d got=%0d diff=%0d",
                   n_checked, $signed(stim_mem[n_checked]), exp_v, out_data, diff);
      end
      if (diff > max_abs_err) max_abs_err = diff;
      n_checked++;
    end
  end

  // ---------------- end of test ----------------
  initial begin
    fork
      wait (n_checked == n_samples);
      begin
        #(20ns * (n_samples + 100));
        $display("TB_ERROR: timeout, only %0d of %0d outputs observed",
                 n_checked, n_samples);
      end
    join_any
    disable fork;
    repeat (2) @(posedge clk);
    $fclose(fd_out);

    if (n_checked == n_samples && n_errors == 0) begin
      $display("TEST PASSED");
      $display("SIM_RESULT: PASS checked=%0d errors=0 max_abs_err=0", n_checked);
    end else begin
      $display("TEST FAILED");
      $display("SIM_RESULT: FAIL checked=%0d errors=%0d max_abs_err=%0d",
               n_checked, n_errors + (n_samples - n_checked), max_abs_err);
    end
    $finish;
  end

endmodule
```
