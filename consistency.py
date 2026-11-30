"""Ensemble-wide check: does every scalar tendency equal the integral of its
2D field?

For each case: sum(field)*A vs the matching tendency, reporting max relative
error. Covers the four flux/scalar pairs and flags any mismatch.

usage: consistency.py <root> [--limit N]
"""
import glob
import os
import sys

import numpy as np
from netCDF4 import Dataset

ROOT = sys.argv[1]
LIMIT = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 0

# 2D field -> scalar tendency
PAIRS = [('acabf', 'tendacabf'),
         ('libmassbfgr', 'tendlibmassbfgr'),
         ('libmassbffl', 'tendlibmassbffl'),
         ('licalvf', 'tendlicalvf'),
         ('lifmassbf', 'tendlifmassbf')]


def one_case(case):
    lp = glob.glob(f'{case}/lithk_*.nc')
    if not lp:
        return None
    nx = len(Dataset(lp[0])['x'])
    A = 16e6 if nx > 300 else 4e6
    out = []
    for f2d, fsc in PAIRS:
        p2 = glob.glob(f'{case}/{f2d}_*.nc')
        ps = glob.glob(f'{case}/{fsc}_*.nc')
        if not p2 or not ps:
            out.append((fsc, float('nan')))
            continue
        d2 = Dataset(p2[0])
        a = np.ma.filled(d2[f2d][:].astype('f8'), 0.0)
        d1 = Dataset(ps[0])
        k = [v for v in d1.variables
             if v not in ('time', 'time_bnds', 'x', 'y')][0]
        s = np.array(d1[k][:], dtype='f8')
        integ = a.sum(axis=(1, 2)) * A
        n = min(len(integ), len(s))
        integ, s = integ[:n], s[:n]
        rel = np.abs(integ - s) / np.maximum(np.abs(s), 1.0)
        out.append((fsc, float(np.max(rel))))
    return out


cases = sorted(
    d for d in glob.glob(os.path.join(ROOT, '**', '*'), recursive=True)
    if os.path.isdir(d) and os.path.basename(d)[:1] in ('C', 'E', 'P')
    and os.path.basename(d)[1:2].isdigit()
    and glob.glob(os.path.join(d, 'lithk_*.nc')))
if LIMIT:
    cases = cases[:LIMIT]

stats = {fsc: [] for _, fsc in PAIRS}
bad = []
for c in cases:
    r = one_case(c)
    if r is None:
        continue
    worst = 0.0
    for fsc, rel in r:
        stats[fsc].append(rel)
        if rel > 1e-5:
            worst = max(worst, rel)
    if worst > 1e-5:
        bad.append((c, worst))

print(f'cases checked: {len(cases)}')
for fsc, _ in PAIRS:
    v = np.array(stats[fsc], dtype='f8')
    v = v[np.isfinite(v)]
    print(f'  {fsc:18s} max_rel={v.max():.2e} '
          f'p99={np.percentile(v, 99):.2e} n={v.size}')
print(f'\ncases with any pair > 1e-5: {len(bad)}')
for c, w in bad[:20]:
    print(f'  {os.path.basename(c):6s} {w:.2e}')