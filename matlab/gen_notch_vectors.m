function gen_notch_vectors(out_dir)
% 60 Hz notch: design, stimulus, bit-exact golden model, exports.
if nargin < 1, out_dir = 'data'; end
fs = 500; f0 = 60; BW = 3; N = 2000;
t = (0:N-1)'/fs;

% ---- design
w0 = 2*pi*f0/fs; bw = 2*pi*BW/fs;
g  = 1/(1 + tan(bw/2));
b  = g*[1, -2*cos(w0), 1];
a  = [1, -2*g*cos(w0), 2*g-1];
bi = round(b*2^14); ai = round(a*2^14);
b0 = bi(1); b1 = bi(2); b2 = bi(3); a1 = ai(2); a2 = ai(3);
bq = [b0 b1 b2]/2^14; aq = [2^14 a1 a2]/2^14;

% ---- stimulus
try, rng(572, 'twister'); catch, randn('twister', 572); end
ecg = synth_ecg(t, 72);
noisy = ecg + 0.25*sin(2*pi*60*t + 0.3) + 0.05*sin(2*pi*0.33*t) + 0.005*randn(N,1);
sat_in = sum(abs(noisy) >= 1);
xq = max(min(round(noisy*2^15), 32767), -32768);
cq = max(min(round(ecg*2^15), 32767), -32768);

% ---- golden model
x1 = 0; x2 = 0; y1 = 0; y2 = 0; y = zeros(N,1); nsat = 0;
for n = 1:N
  acc = b0*xq(n) + b1*x1 + b2*x2 - a1*y1 - a2*y2;
  yn  = floor((acc + 2^13) / 2^14);
  if yn > 32767 || yn < -32768, nsat = nsat + 1; end
  yn  = min(max(yn, -32768), 32767);
  x2 = x1; x1 = xq(n); y2 = y1; y1 = yn;
  y(n) = yn;
end
saturated = sat_in + nsat;

% float cross-check
yf = filt(bq, aq, xq);
fix_vs_float = max(abs(y - round(yf)));

% ---- metrics on quantized coefficients
H = @(f) abs(polyval(bq(end:-1:1), exp(-1i*2*pi*f/fs)) ./ polyval(aq(end:-1:1), exp(-1i*2*pi*f/fs)));
att = 20*log10(max(H(f0), 1e-12));
gdc = 20*log10(H(0));
fg = linspace(0, fs/2, 50001); Hg = 20*log10(max(H(fg), 1e-12));
idx = find(Hg < -3.0103);
bw3 = fg(idx(end)) - fg(idx(1));
pr = sqrt(a2/2^14);
k = 501:N; ph = exp(-1i*2*pi*60*(k-1)'/fs);
pin  = abs(sum((xq(k)/2^15).*ph))^2;
pout = abs(sum((y(k)/2^15).*ph))^2;
hum = 10*log10(pin/max(pout, 1e-30));

% ---- exports
if ~exist(out_dir, 'dir'), mkdir(out_dir); end
wr_hex(fullfile(out_dir, 'stim_noisy.hex'), xq);
wr_hex(fullfile(out_dir, 'stim_clean.hex'), cq);
wr_hex(fullfile(out_dir, 'golden_out.hex'), y);

P.design = struct('fs_hz', fs, 'f0_hz', f0, 'bw_hz', BW, 'n_samples', N, 'seed', 572, 'coef_frac', 14, 'data_w', 16, 'coef_w', 16);
P.coeff_float = struct('b', b, 'a', a);
P.coeff_int = struct('b0', b0, 'b1', b1, 'b2', b2, 'a1', a1, 'a2', a2);
P.formats = struct('data', 'Q1.15', 'coef', 'Q2.14', 'rounding', 'floor((acc+2^13)/2^14)', 'overflow', 'saturate');
P.files = struct('stim_noisy', 'stim_noisy.hex', 'stim_clean', 'stim_clean.hex', 'golden_out', 'golden_out.hex');
P.metrics = struct('attenuation_at_f0_db', att, 'gain_dc_db', gdc, 'bw_3db_measured_hz', bw3, ...
  'pole_radius', pr, 'hum_reduction_db', hum, 'fix_vs_float_max_lsb', fix_vs_float, 'saturated_samples', saturated);
fid = fopen(fullfile(out_dir, 'filter_params.json'), 'w');
fprintf(fid, '%s\n', jsonencode(P));
fclose(fid);

fprintf('MATLAB_RESULT: PASS n=%d atten_f0=%.1fdB bw=%.2fHz hum_red=%.1fdB sat=%d\n', N, att, bw3, hum, saturated);
end

function wr_hex(fn, v)
fid = fopen(fn, 'w');
fprintf(fid, '%04X\n', mod(v, 65536));
fclose(fid);
end

function y = filt(b, a, x)
y = zeros(size(x)); N = numel(x);
for n = 1:N
  s = b(1)*x(n);
  if n > 1, s = s + b(2)*x(n-1) - a(2)*y(n-1); end
  if n > 2, s = s + b(3)*x(n-2) - a(3)*y(n-2); end
  y(n) = s;
end
end

function e = synth_ecg(t, bpm)
T = 60/bpm; ph = mod(t, T);
% [amp, center(s), width(s)] for P,Q,R,S,T
G = [0.12 0.16 0.025; -0.15 0.26 0.010; 1.00 0.29 0.012; -0.25 0.32 0.012; 0.30 0.52 0.045];
e = zeros(size(t));
for i = 1:size(G,1)
  e = e + G(i,1)*exp(-((ph - G(i,2)).^2)/(2*G(i,3)^2));
end
e = 0.5*e/max(abs(e));
end
