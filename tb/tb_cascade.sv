`timescale 1ns/1ps
module tb_cascade;
  localparam int DATA_W = 16, MAX_N = 65536, MAX_REPORT = 10;
  int n_samples = 2000, bubbles = 1;
  string stim_file = "data/stim_noisy.hex", gold_file = "data/cascade_golden_out.hex", out_file = "sim/out/rtl_cascade_out.hex";
  logic clk = 0, rst_n = 0, in_valid = 0;
  logic signed [DATA_W-1:0] in_data = '0;
  logic out_valid;
  logic signed [DATA_W-1:0] out_data;
  logic [DATA_W-1:0] stim_mem [MAX_N], gold_mem [MAX_N];
  int n_checked = 0, n_errors = 0, max_abs_err = 0, diff, fd_out;
  logic signed [DATA_W-1:0] exp_v;

  always #5 clk = ~clk;

  notch_cascade dut (.clk, .rst_n, .in_valid, .in_data, .out_valid, .out_data);

  initial begin
    void'($value$plusargs("N=%d", n_samples));
    void'($value$plusargs("BUBBLES=%d", bubbles));
    void'($value$plusargs("STIM=%s", stim_file));
    void'($value$plusargs("GOLD=%s", gold_file));
    void'($value$plusargs("OUT=%s", out_file));
    for (int i = 0; i < MAX_N; i++) begin stim_mem[i] = 'x; gold_mem[i] = 'x; end
    $readmemh(stim_file, stim_mem, 0, n_samples-1);
    $readmemh(gold_file, gold_mem, 0, n_samples-1);
    if ((^stim_mem[n_samples-1]) === 1'bx || (^gold_mem[n_samples-1]) === 1'bx) begin
      $display("TB_ERROR: vector files shorter than N=%0d (%s, %s)", n_samples, stim_file, gold_file);
      $display("SIM_RESULT: FAIL checked=0 errors=-1 max_abs_err=-1");
      $finish;
    end
    fd_out = $fopen(out_file, "w");
    repeat (5) @(posedge clk);
    rst_n <= 1;
    repeat (2) @(posedge clk);
    for (int i = 0; i < n_samples; i++) begin
      @(posedge clk); in_valid <= 1; in_data <= $signed(stim_mem[i]);
      if (bubbles != 0 && (i % 7) == 6) begin
        @(posedge clk); in_valid <= 0;
      end
    end
    @(posedge clk); in_valid <= 0;
  end

  always @(negedge clk) if (rst_n && out_valid) begin
    exp_v = $signed(gold_mem[n_checked]);
    diff = int'(out_data) - int'(exp_v);
    if (diff < 0) diff = -diff;
    $fwrite(fd_out, "%04h\n", out_data);
    if (diff != 0) begin
      n_errors++;
      if (n_errors <= MAX_REPORT)
        $display("MISMATCH idx=%0d in=%0d exp=%0d got=%0d diff=%0d", n_checked, $signed(stim_mem[n_checked]), exp_v, out_data, diff);
    end
    if (diff > max_abs_err) max_abs_err = diff;
    n_checked++;
  end

  initial begin
    fork
      wait (n_checked == n_samples);
      begin #(20ns * (n_samples + 100)); $display("TB_ERROR: timeout, only %0d of %0d outputs observed", n_checked, n_samples); end
    join_any
    disable fork;
    repeat (2) @(posedge clk);
    $fclose(fd_out);
    if (n_checked == n_samples && n_errors == 0)
      $display("SIM_RESULT: PASS checked=%0d errors=0 max_abs_err=0", n_checked);
    else
      $display("SIM_RESULT: FAIL checked=%0d errors=%0d max_abs_err=%0d", n_checked, n_errors + (n_samples - n_checked), max_abs_err);
    $finish;
  end
endmodule
