#!/usr/bin/env python3
"""Render the README figure from committed coefficients and golden vectors.
Requires numpy and matplotlib. Does not run RTL or modify reference data.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
p = json.loads((ROOT / 'data/filter_params.json').read_text())
c = p['coeff_int']
f = np.linspace(0, 250, 50001)
z = np.exp(-2j * np.pi * f / 500)
h = (c['b0'] + c['b1']*z + c['b2']*z*z)/(16384 + c['a1']*z + c['a2']*z*z)

def samples(name):
    v = np.array([int(s, 16) for s in (ROOT/'data'/name).read_text().split()])
    return np.where(v >= 32768, v-65536, v)/32768

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none'})
fig, axs = plt.subplots(2, 1, figsize=(10, 6.6), layout='constrained')
fig.suptitle('60 Hz notch filter | committed design and reference data', fontsize=17, fontweight='bold', x=.06, ha='left')
ax = axs[0]
ax.plot(f, 20*np.log10(np.maximum(abs(h), 1e-12)), color='#086788', lw=2)
ax.axvspan(.5, 40, color='#06a77d', alpha=.1, label='ECG band: 0.5–40 Hz')
ax.plot(60, p['metrics']['attenuation_at_f0_db'], 'o', color='#d1495b')
ax.annotate('60 Hz: −73.37 dB', (60, -73.37), xytext=(78, -63), arrowprops={'arrowstyle': '->', 'color': '#d1495b'})
ax.set(xlim=(0,150), ylim=(-85, 3), xlabel='Frequency (Hz)', ylabel='Magnitude (dB)', title='Quantized Q2.14 coefficient response')
ax.legend(loc='lower right',frameon=False); ax.grid(alpha=.15)
t = np.arange(2000)/500
ax = axs[1]
ax.plot(t, samples('stim_noisy.hex'), color='#9cabb7', lw=.8, label='Noisy input')
ax.plot(t, samples('golden_out.hex'), color='#086788', lw=1.6, label='Fixed-point golden output')
ax.plot(t, samples('stim_clean.hex'), color='#06a77d', lw=1, alpha=.9, label='Clean synthetic ECG')
ax.set(xlim=(1,2), xlabel='Time (s)', ylabel='Normalized amplitude', title='Reference waveforms after startup (not an RTL capture)')
ax.grid(alpha=.15); ax.legend(loc='upper right',frameon=False,ncol=3,fontsize=9)
out = ROOT/'docs/assets/filter-results.svg'; out.parent.mkdir(parents=True,exist_ok=True)
fig.savefig(out, metadata={'Date': None})
print(out)
