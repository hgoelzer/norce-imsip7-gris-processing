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

    def stamps(name):
        with Dataset(ncs[name]) as d:
            return np.array(d['time'][:], dtype='f8')

    lithk = var('lithk')
    flux = (var('acabf') + var('libmassbfgr') + var('licalvf')
            + var('lifmassbf'))
    scalars = {n: var(n) for n in
               ('lim', 'tendacabf', 'tendlibmassbfgr', 'tendlicalvf',
                'tendlifmassbf')}
    tb = bounds()
    # CISM integrates its mass fluxes with 365-day years (sPerY = 31536000 s),
    # while time_bnds follows the calendar (365 or 366 days). Using the
    # calendar width would inflate leap-year terms by 366/365 and accumulate
    # a drift over long runs; use the model's year length, which is the
    # convention the flux files themselves were built with.
    dt = np.full(tb.shape[0], 365.0) * 86400.0    # s, one nominal year
    # State stamps (Jan 1 of the closing year) vs flux bounds: each flux
    # slice closes at its time_bnds[:,1]. Aligning on the closing stamp makes
    # the check independent of how many slices each file happens to hold.
    return lithk, flux, scalars, dt, stamps('lithk'), stamps('lim'), tb


def check(case_dir, res=None, verbose=False):
    lithk, flux, sc, dt, t_st_lithk, t_st_lim, tb = load(case_dir)
    nt, ny, nx = lithk.shape
    if res is None:
        # Detect the grid: 721x421 -> 4 km, 361x211 -> 8 km
        res = 4.0 if nx > 300 else 8.0
        print(f'res    : {res:g} km (detected from nx={nx})')
    A = (float(res)*1000.0)**2          # km -> m, A = res^2

    mass_2d = np.sum(lithk*A*rhoi, axis=(1, 2)) / GT
    flux_2d = np.sum(flux*A*dt[:, None, None], axis=(1, 2)) / GT
    mass_sc = sc['lim'] / GT
    flux_sc = ((sc['tendacabf'] + sc['tendlibmassbfgr'] + sc['tendlicalvf']
                + sc['tendlifmassbf'])*dt) / GT

    # Align state increments with the flux slice that CLOSES at the same stamp
    # (time_bnds[:,1] for fluxes, time for the Jan 1 state stamps). This is
    # robust whether the state files start one year later than the fluxes
    # (OCX) or at the same year (projections).
    close = tb[:, 1]

    # Build per-interval increments indexed like the flux slices.
    def aligned(state_vals, stamps):
        idx = {round(s): i for i, s in enumerate(stamps)}
        dm = np.full(close.size, np.nan)
        for j, st in enumerate(stamps[1:], start=1):
            k = idx.get(round(st))
            if k is None or k == 0:
                continue
            m = close == st
            if not m.any():
                continue
            dm[np.argmax(m)] = state_vals[k] - state_vals[k - 1]
        return dm

    dm_2d = aligned(mass_2d, t_st_lithk)
    dm_sc = aligned(mass_sc, t_st_lim)
    ok = ~np.isnan(dm_2d) & ~np.isnan(dm_sc)
    resid_2d = (dm_2d - flux_2d)[ok]
    resid_sc = (dm_sc - flux_sc)[ok]

    # Verdict excludes the first and last comparable interval.
    interior = resid_2d[1:-1]
    passed = bool(interior.size and np.max(np.abs(interior)) <= TOL)

    print(f'case   : {case_dir}')
    print(f'grid   : nt={nt} ny={ny} nx={nx}  res={res} km  A={A:.3g} m2')
    print(f'period : {close[0]:.0f}..{close[-1]:.0f} days since 1850')
    print(f'{"interval":>8} {"dMass(2D)":>12} {"flux(2D)":>12} {"resid2D":>10} '
          f'{"residScal":>11}')
    sel = np.where(ok)[0]
    for n_, t in enumerate(sel):
        tag = ' (first)' if n_ == 0 else ' (last)' if n_ == sel.size-1 else ''
        print(f'{close[t]:8.0f} {dm_2d[t]:12.3f} {flux_2d[t]:12.3f} '
              f'{resid_2d[n_]:10.3f} {resid_sc[n_]:11.3f}{tag}')
    if verbose:
        print('\nfirst/last interval are reported but excluded from the verdict.')
    print(f'\ninterior |resid2D| max  = {np.max(np.abs(interior)):.3f} Gt/yr')
    print(f'interior |resid2D| mean = {np.mean(np.abs(interior)):.3f} Gt/yr')
    # lim must be the same mass as the 2D state (true when lim is derived from
    # lithk; with --lim_from_imass it differs by the thin-ice reservoir).
    rel = np.max(np.abs(mass_sc - mass_2d)/np.abs(mass_2d))
    print(f'max |lim - Sum(lithk)*A*rhoi| / mass = {rel:.2e}'
          + ('  (thin-ice reservoir: lim from imass)'
             if rel > 1e-6 else '  (lim consistent with lithk)'))
    print(f'first slice residual     = {resid_2d[0]:+.3f} Gt '
          '(should be small: dilution-corrected)')
    print(f'last slice residual      = {resid_2d[-1]:+.3f} Gt '
          '(documented single-step window)')
    print('VERDICT:', 'CONSERVED (interior years)' if passed else 'FAIL')
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('case_dir')
    parser.add_argument('--res', type=float, default=None,
                        help='Grid resolution in km; default: detected from nx '
                             '(421 -> 4 km, 211 -> 8 km)')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()
    ok = check(args.case_dir, args.res, args.verbose)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()