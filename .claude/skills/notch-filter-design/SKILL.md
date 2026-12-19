---
name: notch-filter-design
description: How to design the 2nd-order IIR 60 Hz notch, build its bit-exact fixed-point golden model and export test vectors + filter_params.json from base MATLAB/Octave (no toolboxes). Use when writing or fixing matlab/gen_notch_vectors.m or when a simulation failure is attributed to the golden model.
allowed-tools: Read Write Edit Bash(./scripts/run_matlab.sh:*) Bash(python3 scripts/check_matlab_outputs.py:*) Bash(python3 scripts/log_excerpt.py:*) Bash(python3 scripts/make_handoff.py:*)
---

# Notch filter design and golden model

Everything the MATLAB agent produces is consumed by a script or another agent, so the
formats below are contracts, not suggestions. `reference.md` in this folder has the derivation
and the full reference implementation; read it only if the skeleton below is not enough.

## 1. Design equations (bilinear notch; same result as `iirnotch`, no toolbox needed)
```matlab
w0 = 2*pi*f0/fs;   bw = 2*pi*BW/fs;         % f0 = 60, BW = 3, fs = 500  (spec §2)
g  = 1/(1 + tan(bw/2));                      % g = 0.98150
b  = g*[1, -2*cos(w0), 1];                   % zeros on the unit circle at ±w0 -> exact null
a  = [1, -2*g*cos(w0), 2*g-1];               % poles at radius sqrt(2g-1) = 0.9813 -> BW
```
Quantize once: `c_int = round(c * 2^14)` (MATLAB `round` = half away from zero). Expected integers:
`b0 = 16081, b1 = -23445, b2 = 16081, a1 = -23445, a2 = 15778`. If you get different numbers, your
`fs`, `f0` or `BW` is wrong -- do not "adjust" them to match.

## 2. Stimulus (spec §3) -- deterministic, so every tool reproduces the same vectors
```matlab
rng(572, 'twister');  N = 2000;  t = (0:N-1)'/fs;
ecg   = synth_ecg(t, 72);                             % sum of Gaussians P,Q,R,S,T; peak scaled to 0.5
noisy = ecg + 0.25*sin(2*pi*60*t + 0.3) + 0.05*sin(2*pi*0.33*t) + 0.005*randn(N,1);
```
Keep `max(abs(noisy)) < 1` so nothing saturates at the input (check it; report `saturated_samples`).

## 3. Bit-exact golden model -- MUST implement spec/fixed_point_contract.md literally
```matlab
xq = max(min(round(x * 2^15), 32767), -32768);        % Q1.15 input
x1 = 0; x2 = 0; y1 = 0; y2 = 0;  y = zeros(N,1);
for n = 1:N
  acc  = b0*xq(n) + b1*x1 + b2*x2 - a1*y1 - a2*y2;    % integers in doubles (exact below 2^53)
  yn   = floor((acc + 2^13) / 2^14);                   % round half up == (acc + 8192) >>> 14
  yn   = min(max(yn, -32768), 32767);                  % saturate ...
  x2 = x1; x1 = xq(n); y2 = y1; y1 = yn;               % ... and feed back the SATURATED value
  y(n) = yn;
end
```
Do not use `filter()` for the golden output; use it only as the floating-point cross-check and
report `fix_vs_float_max_lsb = max(abs(y - round(filter(b,a,xq))))`. It is informational: rounding noise recirculates through this high-Q filter, so a correct model reaches several LSB (about 6 here). `check_matlab_outputs.py` proves the golden output by recomputing it from the contract (gate `golden_contract`).

## 4. Exports (all in `out_dir`, i.e. `data/`)
| file | content | format |
|---|---|---|
| `stim_noisy.hex` | DUT input | one `%04X` two's-complement word per line: `fprintf(fid,'%04X\n', mod(v,65536))` |
| `stim_clean.hex` | clean ECG | same (for plots and the report) |
| `golden_out.hex` | model output | same |
| `filter_params.json` | `design`, `coeff_float{b,a}`, `coeff_int{b0,b1,b2,a1,a2}`, `formats{data,coef,rounding,overflow}`, `files`, `metrics` | `jsonencode` + `fprintf` |

`metrics` must contain, computed from the **quantized** coefficients:
`attenuation_at_f0_db` (|H(60)| via `freqz`-style evaluation on `c_int/2^14`), `gain_dc_db`,
`bw_3db_measured_hz` (width of the band where |H| < -3.0103 dB on a fine grid), `pole_radius` (`sqrt(a2_int/2^14)`),
`hum_reduction_db` (60 Hz tone power in vs out, after 500 samples), `fix_vs_float_max_lsb`, `saturated_samples`.
Last stdout line, exactly: `MATLAB_RESULT: PASS n=2000 atten_f0=-73.4dB bw=2.99Hz hum_red=68.2dB sat=0`

## 5. Gate check (what the hub judges you on)
`python3 scripts/check_matlab_outputs.py` reads `spec/acceptance.json` and prints
`{"status":"PASS"|"FAIL","failed_gates":[...],"metrics":{...}}`. Typical failures and causes:
| failed gate | usual cause |
|---|---|
| `bw_3db_measured_hz` | grid too coarse (use ≥ 20 000 points on 0..fs/2), or BW used in rad/s |
| `attenuation_at_f0_db` | evaluated the float coefficients instead of the quantized ones (float gives -inf) |
| `files` | hex lines not 4 uppercase digits, negative values not wrapped with `mod(v,65536)`, wrong length |
| `saturated_samples` | input amplitude > 1 after adding hum; scale the ECG, not the hum |

## Gotchas
- MATLAB indexes from 1; the state update order is `x2←x1, x1←x, y2←y1, y1←y` **after** computing `acc`.
- `round()` in MATLAB is half-away-from-zero; Python's is half-even. The contract uses `floor(v + 0.5)` semantics for
  the model output (`floor((acc + 2^13)/2^14)`), so never replace that line with `round(acc/2^14)`.
- `jsonencode` exists in MATLAB R2016b+ and Octave 7+. Open files with `'w'` and close them; the script checks lengths.

## Execution rule
The LLM never types shell commands. Its ONLY executable actions are the scripts listed in `allowed-tools`
(also registered in `scripts/registry.json`). One Bash call = one script; no pipes, `;`, `&&`, redirection or `$( )`.
Read files with the Read tool; read logs with `python3 scripts/log_excerpt.py logs/matlab.log --pattern '<regex>'`.
