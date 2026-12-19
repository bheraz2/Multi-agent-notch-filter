#!/usr/bin/env python3
"""Check committed vectors against the integer recurrence; no simulator required.

This checks reference data, not RTL behavior. Run from any directory.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_hex(name):
    lines = (ROOT / 'data' / name).read_text().splitlines()
    assert len(lines) == 2000, f'{name}: expected 2000 samples'
    assert all(len(s) == 4 and all(c in '0123456789ABCDEF' for c in s) for s in lines)
    return [v - 65536 if v >= 32768 else v for v in map(lambda s: int(s, 16), lines)]


def filter_integer(samples, c):
    x1 = x2 = y1 = y2 = 0
    result = []
    for x in samples:
        acc = c['b0']*x + c['b1']*x1 + c['b2']*x2 - c['a1']*y1 - c['a2']*y2
        y = min(32767, max(-32768, (acc + 8192) // 16384))
        result.append(y)
        x2, x1, y2, y1 = x1, x, y1, y
    return result


def main():
    p = json.loads((ROOT / 'data/filter_params.json').read_text())
    cascade = json.loads((ROOT / 'data/cascade_params.json').read_text())
    x = read_hex('stim_noisy.hex')
    y = filter_integer(x, p['coeff_int'])
    z = filter_integer(y, cascade['stage2'])
    comparisons = {
        'single_stage': (y, read_hex('golden_out.hex')),
        'cascade_stage1': (y, read_hex('cascade_stage1_out.hex')),
        'cascade_output': (z, read_hex('cascade_golden_out.hex')),
    }
    results = {name: {'checked': len(expected),
                     'mismatches': sum(a != b for a, b in zip(expected, actual))}
               for name, (expected, actual) in comparisons.items()}
    passed = all(r['mismatches'] == 0 for r in results.values())
    print(json.dumps({'status': 'PASS' if passed else 'FAIL', 'scope': 'reference vectors only',
                      'results': results}, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
