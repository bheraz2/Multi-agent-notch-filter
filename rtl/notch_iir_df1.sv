// Notch IIR filter, Direct Form I, 1-cycle latency.
// Arithmetic per spec/fixed_point_contract.md: round half up, saturate to DATA_W.
module notch_iir_df1
  import notch_coeffs_pkg::*;
#(parameter int DATA_W = 16, parameter int ACC_W = 40)
 (input  logic clk, rst_n, in_valid,
  input  logic signed [DATA_W-1:0] in_data,
  output logic out_valid,
  output logic signed [DATA_W-1:0] out_data);

  localparam int PROD_W = DATA_W + COEF_W;
  localparam logic signed [ACC_W-1:0] RND  = ACC_W'(1) <<< (COEF_FRAC - 1);
  localparam logic signed [ACC_W-1:0] YMAX = (2**(DATA_W-1)) - 1;
  localparam logic signed [ACC_W-1:0] YMIN = -(2**(DATA_W-1));

  logic signed [DATA_W-1:0] x1, x2, y1, y2;
  logic signed [PROD_W-1:0] p_b0, p_b1, p_b2, p_a1, p_a2;
  logic signed [ACC_W-1:0]  acc, acc_shr;
  logic signed [DATA_W-1:0] y_sat;

  always_comb begin
    p_b0 = B0 * in_data;  p_b1 = B1 * x1;  p_b2 = B2 * x2;
    p_a1 = A1 * y1;       p_a2 = A2 * y2;
    acc     = ACC_W'(p_b0) + ACC_W'(p_b1) + ACC_W'(p_b2)
            - ACC_W'(p_a1) - ACC_W'(p_a2);
    acc_shr = (acc + RND) >>> COEF_FRAC;
    if      (acc_shr > YMAX) y_sat = DATA_W'(YMAX);
    else if (acc_shr < YMIN) y_sat = DATA_W'(YMIN);
    else                     y_sat = DATA_W'(acc_shr);
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      x1 <= '0; x2 <= '0; y1 <= '0; y2 <= '0; out_data <= '0; out_valid <= 1'b0;
    end else begin
      out_valid <= in_valid;
      if (in_valid) begin
        x2 <= x1;  x1 <= in_data;
        y2 <= y1;  y1 <= y_sat;
        out_data <= y_sat;
      end
    end
endmodule
