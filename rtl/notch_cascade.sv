// Two-stage notch cascade: 60 Hz stage (notch_iir_df1) -> 120 Hz stage.
// Arithmetic per spec/fixed_point_contract.md: round half up, saturate to DATA_W.
module notch_cascade
 (input  logic clk, rst_n, in_valid,
  input  logic signed [15:0] in_data,
  output logic out_valid,
  output logic signed [15:0] out_data);

  logic              s1_valid;
  logic signed [15:0] s1_data;

  notch_iir_df1 u_stage60 (
    .clk(clk), .rst_n(rst_n),
    .in_valid(in_valid), .in_data(in_data),
    .out_valid(s1_valid), .out_data(s1_data));

  notch_iir_df1_120 u_stage120 (
    .clk(clk), .rst_n(rst_n),
    .in_valid(s1_valid), .in_data(s1_data),
    .out_valid(out_valid), .out_data(out_data));
endmodule

// 120 Hz notch stage, Direct Form I, 1-cycle latency.
module notch_iir_df1_120
#(parameter int DATA_W = 16, parameter int ACC_W = 40)
 (input  logic clk, rst_n, in_valid,
  input  logic signed [DATA_W-1:0] in_data,
  output logic out_valid,
  output logic signed [DATA_W-1:0] out_data);

  localparam int COEF_W2    = 16;
  localparam int COEF_FRAC2 = 14;
  localparam logic signed [COEF_W2-1:0] S2_B0 =  16'sd16081;
  localparam logic signed [COEF_W2-1:0] S2_B1 = -16'sd2019;
  localparam logic signed [COEF_W2-1:0] S2_B2 =  16'sd16081;
  localparam logic signed [COEF_W2-1:0] S2_A1 = -16'sd2019;
  localparam logic signed [COEF_W2-1:0] S2_A2 =  16'sd15778;

  localparam int PROD_W = DATA_W + COEF_W2;
  localparam logic signed [ACC_W-1:0] RND  = ACC_W'(1) <<< (COEF_FRAC2 - 1);
  localparam logic signed [ACC_W-1:0] YMAX = (2**(DATA_W-1)) - 1;
  localparam logic signed [ACC_W-1:0] YMIN = -(2**(DATA_W-1));

  logic signed [DATA_W-1:0] x1, x2, y1, y2;
  logic signed [PROD_W-1:0] p_b0, p_b1, p_b2, p_a1, p_a2;
  logic signed [ACC_W-1:0]  acc, acc_shr;
  logic signed [DATA_W-1:0] y_sat;

  always_comb begin
    p_b0 = S2_B0 * in_data;  p_b1 = S2_B1 * x1;  p_b2 = S2_B2 * x2;
    p_a1 = S2_A1 * y1;       p_a2 = S2_A2 * y2;
    acc     = ACC_W'(p_b0) + ACC_W'(p_b1) + ACC_W'(p_b2)
            - ACC_W'(p_a1) - ACC_W'(p_a2);
    acc_shr = (acc + RND) >>> COEF_FRAC2;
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
