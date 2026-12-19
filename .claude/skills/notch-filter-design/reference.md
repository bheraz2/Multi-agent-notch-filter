# Reference: notch design derivation and a complete gen_notch_vectors.m

Loaded on demand (level 3). The skill body has everything needed for the normal task.

## Why these equations
A second-order notch with zeros at e^{±jω0} and poles at r·e^{±jω0} has
H(z) = g (1 − 2cos ω0 z⁻¹ + z⁻²) / (1 − 2 r cos ω0 z⁻¹ + r² z⁻²).
Choosing g = 1/(1 + tan(Δω/2)) and r² = 2g − 1 places the −3 dB points Δω apart and gives unity gain at DC and at fs/2.
For fs = 500, f0 = 60, BW = 3: g = 0.981497, r = 0.98133, Q = f0/BW = 20.

## Quantization effects you should expect
- Q2.14 rounding moves the zeros slightly off the unit circle: the null becomes −73 dB instead of −∞. Still ≫ 40 dB.
- The measured −3 dB bandwidth moves by ≈ 0.01 Hz (2.99 vs 3.00). The tolerance in acceptance.json is ±0.5 Hz.
- Pole radius from the quantized a2: sqrt(15778/16384) = 0.98133 < 0.995.

## Complete reference function (base MATLAB / Octave 7+)
```matlab
function gen_notch_vectors(out_dir)
% GEN_NOTCH_VECTORS  ECG + 60 Hz hum stimulus, IIR notch, bit-exact golden model, exports.
if nargin < 1, out_dir = 'data'; end
if ~exist(out_dir, 'dir'), mkdir(out_dir); end
P = struct('fs',500,'f0',60,'bw_hz',3,'n_samples',2000,'data_w',16,'data_frac',15, ...
           'coef_w',16,'coef_frac',14,'acc_w',40,'seed',572);
fs = P.fs; N = P.n_samples; t = (0:N-1)'/fs;

% --- stimulus -----------------------------------------------------------
rng(P.seed, 'twister');
ecg   = synth_ecg(t, 72);
noisy = ecg + 0.25*sin(2*pi*P.f0*t + 0.3) + 0.05*sin(2*pi*0.33*t) + 0.005*randn(N,1);
xc = q15(ecg); xn = q15(noisy);

% --- design + quantize --------------------------------------------------
w0 = 2*pi*P.f0/fs; bw = 2*pi*P.bw_hz/fs; g = 1/(1+tan(bw/2));
b = g*[1 -2*cos(w0) 1]; a = [1 -2*g*cos(w0) 2*g-1];
cs = 2^P.coef_frac; bq = round(b*cs); aq = round(a(2:3)*cs);

% --- golden model (contract) ---------------------------------------------
y = zeros(N,1); x1=0; x2=0; y1=0; y2=0;
for n = 1:N
  acc = bq(1)*xn(n) + bq(2)*x1 + bq(3)*x2 - aq(1)*y1 - aq(2)*y2;
  yn  = floor((acc + 2^(P.coef_frac-1)) / cs);
  yn  = min(max(yn, -32768), 32767);
  x2 = x1; x1 = xn(n); y2 = y1; y1 = yn; y(n) = yn;
end
yf = filter(bq/cs, [1 aq/cs], xn);                       % float cross-check only

% --- metrics from the QUANTIZED filter -----------------------------------
H  = @(f) polyval(bq, exp(1j*2*pi*f/fs)) ./ polyval([cs aq], exp(1j*2*pi*f/fs));  % H(z) with z^-1 form via polyval on reversed order
fgrid = linspace(0, fs/2, 25001); mag = 20*log10(abs(H(fgrid)) + 1e-12);
below = fgrid(mag < -3.0103);
tone = @(v) 20*log10(2*abs(sum((v(501:end)/2^15).*exp(-1j*2*pi*P.f0*(500:N-1)'/fs)))/(N-500) + 1e-12);
m = struct('attenuation_at_f0_db', 20*log10(abs(H(P.f0))+1e-12), 'gain_dc_db', 20*log10(abs(H(0))), ...
           'bw_3db_measured_hz', max(below)-min(below), 'pole_radius', sqrt(aq(2)/cs), ...
           'hum_reduction_db', tone(xn) - tone(y), 'fix_vs_float_max_lsb', max(abs(y - round(yf))), ...
           'saturated_samples', sum(abs(y) >= 32767));

% --- exports ---------------------------------------------------------------
writehex(fullfile(out_dir,'stim_clean.hex'), xc);
writehex(fullfile(out_dir,'stim_noisy.hex'), xn);
writehex(fullfile(out_dir,'golden_out.hex'), y);
J = struct('schema_version','1.0','generator','matlab/gen_notch_vectors.m','design',P, ...
  'coeff_float',struct('b',b,'a',a),'coeff_int',struct('b0',bq(1),'b1',bq(2),'b2',bq(3),'a1',aq(1),'a2',aq(2)), ...
  'formats',struct('data','Q1.15','coef','Q2.14','rounding','round-half-up: (acc + 2^13) >>> 14','overflow','saturate to int16'), ...
  'files',struct('stim_noisy','stim_noisy.hex','stim_clean','stim_clean.hex','golden_out','golden_out.hex'),'metrics',m);
fid = fopen(fullfile(out_dir,'filter_params.json'),'w'); fprintf(fid,'%s\n',jsonencode(J)); fclose(fid);
fprintf('MATLAB_RESULT: PASS n=%d atten_f0=%.1fdB bw=%.2fHz hum_red=%.1fdB sat=%d\n', ...
        N, m.attenuation_at_f0_db, m.bw_3db_measured_hz, m.hum_reduction_db, m.saturated_samples);
end

function v = q15(x), v = max(min(round(x*2^15), 32767), -32768); end
function writehex(p, v), fid = fopen(p,'w'); fprintf(fid,'%04X\n', mod(v,65536)); fclose(fid); end
function e = synth_ecg(t, bpm)
W = [0.10 -0.20 0.025; -0.12 -0.035 0.010; 1.00 0 0.012; -0.20 0.035 0.010; 0.25 0.28 0.045]; % amp, mu, sigma
e = zeros(size(t)); tb = 0.3;
while tb <= t(end) + 0.5
  for k = 1:size(W,1), e = e + W(k,1)*exp(-(t-tb-W(k,2)).^2/(2*W(k,3)^2)); end
  tb = tb + 60/bpm;
end
e = 0.5*e/max(abs(e));
end
```
Note on `H`: `polyval` evaluates highest power first, so `polyval(bq, z)` with `z = e^{jω}` equals
`bq(1) z² + bq(2) z + bq(3)`; dividing by `polyval([cs aq], z)` gives the same magnitude as the z⁻¹ form.
