"""Ensemble-wide check: does every scalar tendency equal the integral of its
2D field?

For each case: sum(field)*A vs the matching tendency, reporting max relative
error. Covers the five flux/scalar pairs and flags any mismatch.

Usage: consistency.py <root> [--limit N]

Cell area is derived from the grid: 421x721 -> 4 km (16e6 m2), 211x361 ->
8 km (1e6 m2). Delivered 248 cases: 247/248 clean at <=2.5e-7. The one flag,
P119 tendacabf 3.8e-5 on one year is accepted: the 2D acabf there is a
domain-wide +/-1e-4 kg/s field cancelling to ~182 kg/s, and float32 storage
leaves ~7 kg/s of noise (precision, not a transform bug).
"""
import glob
import os
import sys

import numpy as np
from netCDF4 import Dataset

ROOT = sys.argv[1]
LIMIT = 0
if '--limit' in sys.argv:
    LIMIT = int(sys.argv[sys.argv.index('--limit') + 1])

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
    res_km = 4.0 if nx > 300 else 8.0     # 421x721 -> 4 km, 211x361 -> 8 km
    A = (res_km * 1000.0) ** 2           # 16e6 m2 at 4 km, 1e6 m2 at 8 km
    out = []
    for f2d, fsc in PAIRS:
        p2 = glob.glob(f'{case}/{f2d}_*.nc')
        ps = glob.glob(f'{case}/{fsc}_*.nc')
        if not p2 or not ps:
            out.append((f2d, fsc, float('nan')))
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
        out.append((f2d, fsc, float(np.max(rel))))
    return out


# A case dir holds lithk_<stem>_<counter>_<period>.nc; require the counter in
# the name so a parent directory is never mistaken for a case.
cases = sorted(
    d for d in glob.glob(os.path.join(ROOT, '**', '*'), recursive=True)
    if os.path.isdir(d) and os.path.basename(d)[:1] in ('C', 'E', 'P')
    and os.path.basename(d)[1:2].isdigit()
    and glob.glob(os.path.join(d, 'lithk_*_' + os.path.basename(d)
                               + '_*.nc')))

print(f'cases found: {len(cases)}', flush=True)
if LIMIT:
    cases = cases[:LIMIT]

stats = {f2d: [] for f2d, _ in PAIRS}
bad = set()
for c in cases:
    for f2d, fsc, rel in one_case(c) or []:
        stats[f2d].append(rel)
        if rel > 1e-5:
            bad.add(c)

print(f'cases checked: {len(cases)}')
for f2d, fsc in PAIRS:
    v = np.array(stats[f2d], dtype='f8')
    v = v[np.isfinite(v)]
    top = f'{v.max():.2e}' if v.size else 'n/a'
    print(f'  {fsc:18s} max_rel={top} n={v.size}')
print(f'\ncases with any pair > 1e-5: {len(bad)}')
for c in sorted(bad):
    print(f'  {os.path.basename(c)}')
