# Fixed-point contract (bit-exact) — MATLAB model and RTL MUST both implement this

| Signal | Width | Format | Range |
|---|---|---|---|
| x, y (samples) | 16 | Q1.15 signed | [−1, 1 − 2⁻¹⁵] |
| b0, b1, b2, a1, a2 | 16 | Q2.14 signed | [−2, 2 − 2⁻¹⁴] |
| products | 32 | Q3.29 | |
| accumulator | 40 | Q11.29 | guard bits ≫ needed (sum |coef| < 6) |

Coefficient quantization: `c_int = round(c_float · 2^14)` (MATLAB `round`, half away from zero). `a0 = 1` is implied.

Per accepted sample n (integers throughout):
```
acc  = b0·x[n] + b1·x[n−1] + b2·x[n−2] − a1·y[n−1] − a2·y[n−2]
y[n] = sat16( floor( (acc + 2^13) / 2^14 ) )         // = (acc + 8192) >>> 14
sat16(v) = min(max(v, −32768), 32767)
```
- `y[n−1]` stores the **saturated** output.
- Initial state x[−1] = x[−2] = y[−1] = y[−2] = 0.
- State advances only on `in_valid = 1`.

Verification criterion: RTL output == `golden_out.hex` for all N samples (0 errors, 0 LSB).
