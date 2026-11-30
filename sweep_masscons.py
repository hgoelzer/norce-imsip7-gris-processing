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

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    parser = argparse.ArgumentParser(description='Mass-conservation sweep')
    parser.add_argument('root', help='Directory containing C001.. case dirs')
    parser.add_argument('--res', type=float, default=4.0)
    args = parser.parse_args()

    cases = sorted(d for d in glob.glob(os.path.join(args.root, 'C*'))
                   if os.path.isdir(d))
    if not cases:
        sys.exit(f'Error: no case dirs under {args.root}')

    n_ok = 0
    for case in cases:
        out = subprocess.run(
            [sys.executable, os.path.join(HERE, 'verify_masscons.py'),
             case, '--res', str(args.res)],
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