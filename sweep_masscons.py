#!/usr/bin/env python
"""
Run verify_masscons.py over every case directory of a produced CORE/ESM tree.

Usage:
    python sweep_masscons.py <base>/GrIS/NORCE/CISM/CORE --res 4
Prints one summary line per case (interior mean/max |residual|, verdict) and
a final tally.
"""

import argparse
import glob
import os
import subprocess
import sys

from netCDF4 import Dataset

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    parser = argparse.ArgumentParser(description='Mass-conservation sweep')
    parser.add_argument('root', help='Directory containing C*/E*/P* case dirs')
    parser.add_argument('--res', type=float, default=None,
                        help='Grid resolution in km; default: detect from the x '
                             'dimension (421 -> 4 km, 211 -> 8 km)')
    args = parser.parse_args()

    cases = sorted(
        d for d in glob.glob(os.path.join(args.root, '**', '*'), recursive=True)
        if os.path.isdir(d)
        and os.path.basename(d)[:1] in ('C', 'E', 'P')
        and os.path.basename(d)[1:2].isdigit()
        and glob.glob(os.path.join(d, 'lithk_*.nc')))
    if not cases:
        sys.exit(f'Error: no C*/E*/P* case dirs under {args.root}')

    n_ok = 0
    for case in cases:
        res_arg = []
        if args.res is not None:
            res_arg = ['--res', str(args.res)]
        else:
            # Detect from the grid: 721x421 -> 4 km, 361x211 -> 8 km
            nx = None
            for f in glob.glob(os.path.join(case, 'lithk_*.nc')):
                with Dataset(f) as d:
                    nx = len(d['x'])
            if nx is None:
                print(f'{os.path.basename(case):6s} SKIP  (no lithk file)')
                continue
            res_arg = ['--res', '4' if nx > 300 else '8']
        out = subprocess.run(
            [sys.executable, os.path.join(HERE, 'verify_masscons.py'),
             case] + res_arg,
            capture_output=True, text=True)
        lines = [l for l in out.stdout.splitlines()
                 if l.startswith(('interior', 'VERDICT'))]
        ok = out.returncode == 0
        n_ok += ok
        print(f'{os.path.basename(case):6s} {"OK   " if ok else "FAIL "} '
              + ' | '.join(l.split('=')[-1].strip() for l in lines[:2])
              + f' | {lines[-1].split(":")[-1].strip()}')

    print(f'\n{n_ok}/{len(cases)} cases conserved (interior years)')
    sys.exit(0 if n_ok == len(cases) else 1)


if __name__ == '__main__':
    main()