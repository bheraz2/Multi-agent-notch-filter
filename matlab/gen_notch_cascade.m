function gen_notch_cascade(out_dir)
% Cascade golden model: 60 Hz stage (coeffs from filter_params.json) -> 120 Hz stage.
% Reads data/stim_noisy.hex; writes only cascade_* files.
if nargin < 1, out_dir = 'data'; end
N = 2000;

txt = fileread(fullfile(out_dir, 'filter_params.json'));
c1 = [get_int(txt,'b0') get_int(txt,'b1') get_int(txt,'b2') get_int(txt,'a1') get_int(txt,'a2')];
c2 = [16081 -2019 16081 -2019 15778];

xq = rd_hex(fullfile(out_dir, 'stim_noisy.hex'));
if numel(xq) ~= N, error('stim_noisy.hex has %d lines, expected %d', numel(xq), N); end

[y1s, s1] = biquad(c1, xq);
[y2s, s2] = biquad(c2, y1s);

g = rd_hex(fullfile(out_dir, 'golden_out.hex'));
match = isequal(g, y1s);
if ~match, error('stage1 differs from golden_out.hex'); end

wr_hex(fullfile(out_dir, 'cascade_stage1_out.hex'), y1s);
wr_hex(fullfile(out_dir, 'cascade_golden_out.hex'), y2s);

fid = fopen(fullfile(out_dir, 'cascade_params.json'), 'w');
fprintf(fid, ['{"stage1":{"f0_hz":60,"b0":%d,"b1":%d,"b2":%d,"a1":%d,"a2":%d},' ...
  '"stage2":{"f0_hz":120,"b0":%d,"b1":%d,"b2":%d,"a1":%d,"a2":%d},' ...
  '"formats":{"data":"Q1.15","coef":"Q2.14","rounding":"floor((acc+2^13)/2^14)","overflow":"saturate"},' ...
  '"n_samples":%d,"stage1_matches_golden":%d,"saturated_stage1":%d,"saturated_stage2":%d,' ...
  '"files":{"stage1":"cascade_stage1_out.hex","out":"cascade_golden_out.hex"}}\n'], ...
  c1, c2, N, match, s1, s2);
fclose(fid);
fprintf('MATLAB_RESULT: PASS cascade n=%d stage1_match=%d sat1=%d sat2=%d\n', N, match, s1, s2);
end

function [y, nsat] = biquad(c, xq)
b0=c(1); b1=c(2); b2=c(3); a1=c(4); a2=c(5);
N = numel(xq); y = zeros(N,1); nsat = 0;
x1 = 0; x2 = 0; y1 = 0; y2 = 0;
for n = 1:N
  acc = b0*xq(n) + b1*x1 + b2*x2 - a1*y1 - a2*y2;
  yn  = floor((acc + 2^13) / 2^14);
  if yn > 32767 || yn < -32768, nsat = nsat + 1; end
  yn  = min(max(yn, -32768), 32767);
  x2 = x1; x1 = xq(n); y2 = y1; y1 = yn;
  y(n) = yn;
end
end

function v = get_int(txt, name)
tok = regexp(txt, ['"' name '":(-?\d+)'], 'tokens', 'once');
v = str2double(tok{1});
end

function v = rd_hex(fn)
fid = fopen(fn, 'r');
c = textscan(fid, '%s');
fclose(fid);
w = hex2dec(c{1});
v = w; v(w >= 32768) = w(w >= 32768) - 65536;
v = double(v(:));
end

function wr_hex(fn, v)
fid = fopen(fn, 'w');
fprintf(fid, '%04X\n', mod(v, 65536));
fclose(fid);
end
