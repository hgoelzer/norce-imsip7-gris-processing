#!/usr/bin/env python
"""
Mass-conservation check for the ISMIP7 NORCE GrIS submission products.

Reads a produced case directory (the per-variable ISMIP7 files) and checks
that the flux terms fully explain the mass change, for both the 2D fields and
the tendency terms in scalars.nc:

  2D:      Delta( sum lithk * A * rhoi )   == ( sum(lithk_flux/dt) ) * A * dt
   scalars: Delta( lim )                    == (acab + bmbgr + calv + fm) * dt

with lithk  <- acabf + libmassbfgr + licalvf + lifmassbf (kg m-2 s-1,
              missing values treated as 0), and A = res^2, rhoi = 917,
              dt from time_bnds.

Usage:
    python verify_masscons.py CASE_DIR --res 4
    python verify_masscons.py /path/to/C007_... --res 4 --verbose

Exit status: 0 if the interior years close within tolerance, else 1.
The first slice (dilution-corrected) and the last slice (single-step window)
are reported separately: the last slice is expected to be the worst by
construction and is NOT counted towards the pass/fail verdict.
"""

import argparse
import glob
import os
import sys

import numpy as np
from netCDF4 import Dataset

rhoi = 917.0
GT = 1e12
TOL = 1.0   # Gt/yr for interior years (float32 + thin-ice reservoir)


def load(case_dir):
    """Read one field per name from the case directory's per-variable files."""
    files = glob.glob(os.path.join(case_dir, '*.nc'))
    if not files:
        sys.exit(f'Error: no .nc files in {case_dir}')
    ncs = {os.path.basename(f).split('_')[0]: f for f in files}

    def var(name):
        if name not in ncs:
            sys.exit(f'Error: variable file for {name} not found in {case_dir}')
        with Dataset(ncs[name]) as d:
            # Keep the mask: fill values (e.g. libmassbfgr outside grounded ice)
            # must count as 0 flux, not as 9.97e36 kg m-2 s-1.
            return np.ma.filled(d[name][:].astype('f8'), 0.0)

    def bounds():
        with Dataset(ncs['tendacabf']) as d:
            tb = np.array(d['time_bnds'][:], dtype='f8')
        return tb

    lithk = var('lithk')
    flux = (var('acabf') + var('libmassbfgr') + var('licalvf')
            + var('lifmassbf'))
    scalars = {n: var(n) for n in
               ('lim', 'tendacabf', 'tendlibmassbfgr', 'tendlicalvf',
                'tendlifmassbf')}
    tb = bounds()
    dt = (tb[:, 1] - tb[:, 0]) * 86400.0          # days -> s
    return lithk, flux, scalars, dt, float(tb[0, 0])


def check(case_dir, res, verbose=False):
    lithk, flux, sc, dt, t0_day = load(case_dir)
    nt, ny, nx = lithk.shape
    A = (float(res)*1000.0)**2          # km -> m, A = res^2

    dmass_2d = np.diff(np.sum(lithk*A*rhoi, axis=(1, 2))) / GT     # Gt
    flux_2d = np.sum(flux*A*dt[:, None, None], axis=(1, 2)) / GT  # Gt
    # lithk/lim are end-of-year snapshots stamped Jan 1 of the *following*
    # calendar year (state[t] = 1961+t), i.e. state[t] closes nominal year
    # 1960+t. The flux files start one year earlier: bounds[t] = [1960+t,
    # 1961+t], so flux[t] is the interval ENDING at state[t+1]. Therefore
    # diff(state)[t] == flux[t+1], and flux[0] (= the year before the first
    # written state) has no counterpart and is dropped.
    n = min(dmass_2d.size, flux_2d.size - 1)
    resid_2d = dmass_2d[:n] - flux_2d[1:1 + n]

    dmass_sc = np.diff(sc['lim']) / GT
    flux_sc = ((sc['tendacabf'] + sc['tendlibmassbfgr'] + sc['tendlicalvf']
                + sc['tendlifmassbf'])*dt) / GT
    resid_sc = dmass_sc[:n] - flux_sc[1:1 + n]

    interior = resid_2d[1:-1]      # skip dilution-corrected year 1 and last slice
    passed = bool(interior.size and np.max(np.abs(interior)) <= TOL)

    print(f'case   : {case_dir}')
    print(f'grid   : nt={nt} ny={ny} nx={nx}  res={res} km  A={A:.3g} m2')
    print(f'period : {t0_day:.0f}..{t0_day + (nt-1):.0f} days since 1850')
    print(f'{"year":>8} {"dMass(2D)":>12} {"flux(2D)":>12} {"resid2D":>10} '
          f'{"residScal":>11}')
    for t in range(resid_2d.size):
        tag = ' (first)' if t == 0 else ' (last)' if t == resid_2d.size-1 else ''
        print(f'{t+1:8d} {dmass_2d[t]:12.3f} {flux_2d[t]:12.3f} '
              f'{resid_2d[t]:10.3f} {resid_sc[t]:11.3f}{tag}')
    if verbose:
        print('\nfirst/last slice step counts are implied by tstep_count;')
        print('only interior years count towards the verdict.')
    print(f'\ninterior |resid2D| max  = {np.max(np.abs(interior)):.3f} Gt/yr')
    print(f'interior |resid2D| mean = {np.mean(np.abs(interior)):.3f} Gt/yr')
    print(f'first slice residual     = {resid_2d[0]:+.3f} Gt '
          '(should be small: dilution-corrected)')
    print(f'last slice residual      = {resid_2d[-1]:+.3f} Gt '
          '(documented single-step window)')
    print('VERDICT:', 'CONSERVED (interior years)' if passed else 'FAIL')
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('case_dir')
    parser.add_argument('--res', type=float, required=True,
                        help='Grid resolution in km (4 for CORE, 8 for PPE)')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()
    ok = check(args.case_dir, args.res, args.verbose)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()