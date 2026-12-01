#!/usr/bin/env python
"""
ISMIP7 GrIS scalar data processing

Adapted from the AIS version (norce-ismip7-ais-processing) for the NORCE
GrIS CISM 4 km submission (CISM4).

Differences from AIS:
- domain_id 'GrIS', crs epsg:3413, ism_id from config (CISM4)
- run directory mapping (greenland_04km_v01_*_fXX, ctrl-proj, OCX)
- masks are NOT in output.nc; they live in output_mask.nc
- scalars.nc has total_gl_flux (used for tendligroundf) but no
  total_latmelt_flux and no total_bmlt_float:
  * tendlifmassbf  <- zeros (no lateral/frontal melt flux scalar)
  * tendlibmassbffl <- zeros (GrIS has no floating ice: floating_mask all 0)
  * tendlibmassbfgr <- total_bmb_flux (all basal melt is under grounded ice)
"""

# Import packages
import numpy as np
from netCDF4 import Dataset
import sys, os
import argparse

# Top-level configuration (paths, interpreter)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import (PATH_EXP, DST_PATH, ISM_ID, CONTACT_NAME, CONTACT_EMAIL,
                    DOMAIN_ID, SOURCE_ID, SET_ID)
import netCDF4
from pathlib import Path

from datetime import date, datetime


# ----------------------------------------------------------------------
# Strings for file naming convention:
# ----------------------------------------------------------------------
domain_id = DOMAIN_ID  # from config
source_id = SOURCE_ID  # from config
ism_id = ISM_ID  # from config; can be overridden with --ism_id
set_id = SET_ID  # from config

dayPerY = 365.
sPerY = 31556926.

# ----------------------------------------------------------------------
# Command line arguments (defaults reproduce the previous hard-coded run)
# ----------------------------------------------------------------------
parser = argparse.ArgumentParser(description='ISMIP7 GrIS scalar data processing')
parser.add_argument('--exp',       default='ssp585', help='Experiment name (e.g. historical, ssp126, ssp370, ssp585, ssp534-over, ctrl, ocx)')
parser.add_argument('--ESM_num',   default='m01',    help='ESM ensemble member (m01..m07); ocx run uses r01 only')
parser.add_argument('--RCM_num',   default='r01',    help='RCM/ISM configuration number')
parser.add_argument('--path_exp',  default=PATH_EXP,
                    help='Path to the proj run directory')
parser.add_argument('--dstPath',   default=DST_PATH,
                    help='Base path for output')
parser.add_argument('--ESM_id',    default=None,
                    help='ESM id for the file names (set by run_all_CORE-ESM.py)')
parser.add_argument('--ISM_member_id', default='m001',
                    help='ISM member id for the file names')
parser.add_argument('--forcing_member_id', default='f001',
                    help='Forcing member id for the file names')
parser.add_argument('--set_id',    default=SET_ID, choices=['CORE', 'ESM'],
                    help='Experiment set (CORE or ESM; default from config)')
parser.add_argument('--set_counter', default=None,
                    help='Override the counter id of the output directory/file names '
                         '(e.g. P012 for a PPE run)')
parser.add_argument('--run_dir',   default=None,
                    help='Full input run directory; overrides the path_exp lookup')
parser.add_argument('--ism_id',    default=ISM_ID,
                    help='ISM model ID for the output path/file names (default from config)')
parser.add_argument('--run_suffix', default='',
                    help='Suffix of the input run directories, e.g. _Rmed for the retreat '
                         'ensemble (input dir = run_dir_map entry + suffix)')
parser.add_argument('--lim_from_imass', action='store_true',
                    help='Use scalars.nc:imass for lim instead of the default '
                         'Sum(lithk)*A*rhoi derived from the 2D thickness')
args = parser.parse_args()

exp        = args.exp
ESM_num    = args.ESM_num
RCM_num    = args.RCM_num
path_exp   = args.path_exp
dstPath    = args.dstPath
ism_id     = args.ism_id
run_suffix = args.run_suffix
lim_from_imass = args.lim_from_imass
set_id     = args.set_id

# exp is the data-request experiment name used in the output file names
# ('ctrl', not the input directory name 'ctrl-proj'; see run_dir_map).

# ----------------------------------------------------------------------
# Derive ESM_id / ISM_member_id from the ESM ensemble member
# ----------------------------------------------------------------------
# ESM_id, ISM_member_id and forcing_member_id come from run_all_CORE-ESM.py
# (CORE_MAP / ESM_MAP / OCX_ESM). When the script is run on its own, derive
# them from the ESM_num as before.
if args.ESM_id:
    ESM_id = args.ESM_id
else:
    ESM_map = {
        'm01': ('CESM2-WACCM', 'm001'),
        'm02': ('MRI-ESM2-0',  'm001'),
        'm03': ('ACCESS-CM2',  'm001'),
        'm04': ('CanESM5',     'm001'),
        'm05': ('GFDL-ESM4',   'm001'),
        'm06': ('IPSL-CM6A-LR','m001'),
        'm07': ('MPI-ESM1-2-HR','m001'),
    }
    if exp == 'ocx':
        ESM_id = 'ERA5'                       # OCX has no ESM
    elif ESM_num in ESM_map:
        ESM_id = ESM_map[ESM_num][0]
    else:
        sys.exit(f'Error: unknown ESM_num {ESM_num}')

ISM_member_id     = args.ISM_member_id
forcing_member_id = args.forcing_member_id

# ----------------------------------------------------------------------
# Experiment lookup: set_counter for the CORE (11 runs) and ESM (12 runs) sets
# The time_range tag in the output filename is derived from the data below.
# ----------------------------------------------------------------------
if set_id == 'CORE':
    exp_map = {
        'historical': 'C001',
        'ssp370':     'C003',
        'ssp126':     'C005',
        'ssp585':     'C007',
        'ctrl':       'C009',
        'ocx':        'C011',
    }
    if exp not in exp_map:
        sys.exit(f'Error: unknown CORE experiment {exp}')
    set_counter_base = exp_map[exp]

    # m01/m02 runs get consecutive set_counters (e.g. ssp126 -> C005/C006)
    if exp == 'ocx' or ESM_num == 'm01':
        set_counter = set_counter_base
    elif ESM_num == 'm02':
        set_counter = 'C%03d' % (int(set_counter_base[1:]) + 1)
    else:
        sys.exit(f'Error: unknown CORE ESM_num {ESM_num}')

elif set_id == 'ESM':
    # ESM: E001..E012
    #   ssp534-over m01, m02 -> E001, E002
    #   historical  m03..m07 -> E003, E005, E007, E009, E011
    #   ssp370      m03..m07 -> E004, E006, E008, E010, E012
    ESM_n = int(ESM_num[1:])
    if exp == 'ssp534-over' and ESM_num in ['m01', 'm02']:
        set_counter = 'E%03d' % ESM_n
    elif exp == 'historical' and ESM_n >= 3:
        set_counter = 'E%03d' % (3 + 2*(ESM_n - 3))
    elif exp == 'ssp370' and ESM_n >= 3:
        set_counter = 'E%03d' % (4 + 2*(ESM_n - 3))
    else:
        sys.exit(f'Error: unknown ESM experiment {exp} for ESM_num {ESM_num}')

else:
    sys.exit(f'Error: unknown set_id {set_id}')

# Explicit counter (e.g. PPE counters P001, P002, ...) replaces the C/E lookup
if args.set_counter:
    set_counter = args.set_counter

# Run-directory grid tag, taken from --path_exp: 04km or 08km.
grid = '_08km' if '_08km' in path_exp else '_04km'

# ----------------------------------------------------------------------
# Input run directory mapping (GrIS proj directory layout):
#   historical -> historical_{m}_{r}
#   ssp370     -> greenland_04km_v01_{m}_{r}_f70
#   ssp126     -> greenland_04km_v01_{m}_{r}_f26
#   ssp585     -> greenland_04km_v01_{m}_{r}_f85
#   ctrl       -> ctrl-proj_{m}_{r}
#   ocx        -> OCX (uppercase, no _{ESM_num}_{RCM_num} suffix)
# ----------------------------------------------------------------------
run_dir_map = {
    'historical': f"{path_exp}/historical_{ESM_num}_{RCM_num}",
    'ssp370':     f"{path_exp}/greenland{grid}_v01_{ESM_num}_{RCM_num}_f70",
    'ssp126':     f"{path_exp}/greenland{grid}_v01_{ESM_num}_{RCM_num}_f26",
    'ssp585':     f"{path_exp}/greenland{grid}_v01_{ESM_num}_{RCM_num}_f85",
    'ssp534-over': f"{path_exp}/greenland{grid}_v01_{ESM_num}_{RCM_num}_f34",
    'ctrl':       f"{path_exp}/ctrl-proj_{ESM_num}_{RCM_num}",
    'ocx':        f"{path_exp}/OCX",
}
if exp in run_dir_map:
    run_dir = args.run_dir or (run_dir_map[exp] + run_suffix)
else:
    sys.exit(f'Error: unknown experiment {exp}')

fileScalar = f"{run_dir}/scalars.nc"


# ----------------------------------------------------------------------
# Output directory
# ----------------------------------------------------------------------
# Output folder: CORE (C001..), ESM (E001..) or PPE (P001..), by the counter id
set_dir = 'PPE' if set_counter.startswith('P') else set_id
dstDir = f"{dstPath}/{domain_id}/{source_id}/{ism_id}/{set_dir}/{set_counter}/"

if os.path.isdir(dstDir):
    print("The output directory already exists")
else:
    print("Creating output directory")
    os.makedirs(dstDir, exist_ok=True)


# ----------------------------------------------------------------------
# Open input file
# ----------------------------------------------------------------------
try:
    cismfilescalar = Dataset(fileScalar, 'r')
    print('filenameScalar =', fileScalar)
except Exception:
    print('Error: Unable to open CISM file for expt ', exp)
    sys.exit('exiting program now')


# ----------------------------------------------------------------------
# READ SCALARS (function of time only).
# ----------------------------------------------------------------------
try:
    # Keep all time entries: the first CISM output is the end of the first
    # simulation year (e.g. 1951 for historical), so nothing is dropped.
    iareafc = cismfilescalar.variables['iareaf'][:]                  # area covered by floating ice (m^2)
    iareagc = cismfilescalar.variables['iareag'][:]                  # area covered by grounded ice (m^2)
    imassc  = cismfilescalar.variables['imass'][:]                   # total ice mass (kg)
    imafc   = cismfilescalar.variables['imass_above_flotation'][:]   # total ice mass above flotation(kg)
    timeS   = cismfilescalar.variables['time'][:]

    nt = len(timeS)
    print('nt=', nt)

    # The time_range tag in the output filename is derived from the data:
    # entry t (CISM year timeS[t]) covers nominal year timeS[t]-1, so the
    # first/last nominal years are timeS[0]-1 / timeS[-1]-1. It therefore
    # adjusts automatically when a run is extended by one year.
    time_range = f"{int(timeS[0])-1}-{int(timeS[-1])-1}"
    print('time_range =', time_range)

    # Mass-consistency: the tendencies must be the YEAR-MEANS that integrate
    # to the state change, not the instantaneous end-of-year snapshots. Use
    # the *_tavg scalars (time-weighted means of the per-step log values),
    # which are the exact spatial integrals of the *_tavg 2D fields.
    tsmbfc  = cismfilescalar.variables['total_smb_flux_tavg'][:]      # SMB flux, annual mean (kg.s^-1)
    tbmbfc  = cismfilescalar.variables['total_bmb_flux_tavg'][:]      # BMB flux, annual mean (kg.s^-1)
    tcalfc  = cismfilescalar.variables['total_calving_flux_tavg'][:]  # calving flux, annual mean (kg.s^-1)
    tglfc   = cismfilescalar.variables['total_gl_flux_tavg'][:]       # grounding line flux, annual mean (kg.s^-1)
    # Frontal melt lives inside the calving bucket (calving_thck += melt_thck).
    # To split it out without double counting, take the frontal-melt term from
    # the 2D melt_rate_tavg (m/yr ice) and subtract it from the calving scalar:
    #   tendlicalvf   = total_calving_flux_tavg - tendlifmassbf
    #   tendlifmassbf = -rhoi*sum(melt_rate_tavg)*A/sPerY  (kg/s, loss < 0)
    # GrIS has no floating ice (floating_mask all zero), so all basal melt is
    # under grounded ice -> tendlibmassbfgr gets the full total_bmb_flux and
    # tendlibmassbffl stays zero.
    tbmltfc = np.zeros_like(tcalfc)     # zeros - no floating ice in GrIS
except Exception:
    sys.exit('Error: The output file is missing needed scalar(s).')

# Frontal-melt scalar from the 2D annual-mean melt_rate_tavg (m/yr ice).
# scalars.nc carries no grid/area, so derive the cell area A from the identity
# total_smb_flux_tavg == sum(sfc_mbal_flux_tavg)*A on a clean (non-first)
# slice of output_tavg.nc. melt_rate_tavg is a rate over the same grid, so the
# same A converts it to a kg/s scalar (melt_rate is positive for melt -> loss).
rhoi = 917.0
sPerY_scalar = 31536000.
_run_dir_scalar = os.path.dirname(fileScalar)
try:
    with Dataset(f'{_run_dir_scalar}/output_tavg.nc', 'r') as _t:
        _smb2d_ = np.array(_t['sfc_mbal_flux_tavg'][:], dtype='f8')
        _melt2d = np.array(_t['melt_rate_tavg'][:], dtype='f8')
    # total_smb_flux_tavg [kg/s] = sum(sfc_mbal_flux_tavg) * A   ->  A in m^2
    # The scalar and the field sum can both be negative; A is the magnitude
    # ratio, so take abs() of both. Use the first slice where neither is ~0
    # (a zero-SMB slice would give 0/0 or inf).
    _A = None
    for _k in range(nt):
        _s = float(np.sum(_smb2d_[_k]))
        if abs(_s) > 1e-6 and abs(float(tsmbfc[_k])) > 1.0:
            _A = abs(float(tsmbfc[_k]))/abs(_s)
            break
    if _A is None or not 1e6 < _A < 1e9:
        sys.exit(f'Error: derived cell area {_A} m2 is implausible')
    print(f'cell area A = {_A:.6g} m2')
    tlatmeltfc = -rhoi*np.sum(_melt2d, axis=(1, 2), dtype='f8')*_A/sPerY_scalar
except Exception:
    sys.exit('Error: cannot derive grid area for the frontal-melt scalar '
             f'(missing {_run_dir_scalar}/output_tavg.nc?)')

# ----------------------------------------------------------------------
# lim from the 2D thickness: lim[t] = Sum(lithk[t]) * A * rhoi
# ----------------------------------------------------------------------
# lithk is exactly thk from output.nc (HG grid, 4 km: 721x421), so the derived
# scalar is consistent with the 2D state by construction. A is the same cell
# area calibrated above; rhoi is the ice density used for the fluxes.
try:
    with Dataset(f'{_run_dir_scalar}/output.nc', 'r') as _o:
        _thk = np.ma.filled(_o['thk'][:].astype('f8'), 0.0)
    lithk_massc = np.sum(_thk, axis=(1, 2))*_A*rhoi
except Exception:
    sys.exit('Error: cannot read thk for the lithk-derived lim '
             f'(missing {_run_dir_scalar}/output.nc?)')


# ----------------------------------------------------------------------
# First-slice dilution correction (mass consistency)
# ----------------------------------------------------------------------
# With a hybrid restart CISM calls an initial glide_io_writeall, whose
# avg_accumulate runs before the write-interval check: the FIRST written
# _tavg slice covers nsteps+1 increments but is divided by only nsteps,
# i.e. it is nsteps/(nsteps+1) of its true mean (6/7 at 4 km, 2/3 at 8 km).
# tstep_count[t] holds the cumulative number of steps at slice t, so the
# first slice's step count is nc0 and the correction factor is (nc0+1)/nc0.
# Applied to every tavg-derived tendency; lim/limnsw/areas are snapshots and
# dlithkdt comes from output.nc, so neither is touched.
nc0 = int(cismfilescalar.variables['tstep_count'][0])
dilution_fix = (nc0 + 1.0)/nc0 if nc0 > 0 else 1.0
print(f'nc0={nc0} first-slice dilution fix={dilution_fix:.6f}')

def undilute(a):
    a = np.array(a, dtype='f8')
    a[0] *= dilution_fix
    return a

tsmbfc     = undilute(tsmbfc)
tbmbfc     = undilute(tbmbfc)
tcalfc     = undilute(tcalfc)
tglfc      = undilute(tglfc)
tlatmeltfc = undilute(tlatmeltfc)


# ----------------------------------------------------------------------
# Time conversion helper
# ----------------------------------------------------------------------
EPOCH = date(1850, 1, 1)

def days_since_1850(year, month, day):
    """Whole days from 1850-01-01 (which is day 0) to the given Gregorian date."""
    return (date(year, month, day) - EPOCH).days


# ----------------------------------------------------------------------
# Main processing loop
# ----------------------------------------------------------------------
ST_var = ['lim', 'limnsw', 'iareagr', 'iareafl']
FL_var = ['tendacabf', 'tendlibmassbfgr', 'tendlibmassbffl',
          'tendlicalvf', 'tendlifmassbf', 'tendligroundf']


outField = ['lim', 'limnsw', 'iareagr', 'iareafl', 'tendacabf', 'tendlibmassbfgr',
            'tendlibmassbffl', 'tendlicalvf', 'tendlifmassbf', 'tendligroundf']

# Fields that needs to be overwritten for their first value
fieldoverwrite = ['tendacabf', 'tendlibmassbfgr', 'tendlibmassbffl',
                  'tendlicalvf', 'tendlifmassbf', 'tendligroundf']

# CISM writes the first output at the end of the first simulation year:
# entry t (timeS[t]) is the state / year-mean of nominal year timeS[t]-1.
# ST fields are stamped Jan 1 of timeS[t] (end of the nominal year),
# FL fields (year-means) are assigned to the middle of the nominal year,
# Jul 1 of timeS[t]-1.
timeST = np.zeros(nt)
timeFL = np.zeros(nt)


for t in range(nt):
    timeST[t] = days_since_1850(int(timeS[t]), 1, 1)      # time in days

for t in range(nt):
    timeFL[t] = days_since_1850(int(timeS[t])-1, 7, 1)    # time in days


# count = 0
for field in outField:
    # Create the field output file.
    outfilenamescal = f"{dstDir}{field}_{domain_id}_{source_id}_{ism_id}_{ISM_member_id}_{ESM_id}_{forcing_member_id}_{exp}_{set_counter}_{time_range}.nc"

    # Removing the output file if it already exists.
    if os.path.isfile(outfilenamescal):
        print('yup')
        os.remove(outfilenamescal)

    print('Created field output file', outfilenamescal)

    if field in ST_var:
        ncid = Dataset(outfilenamescal, 'w')
        ncid.createDimension('time', None)
        time    = ncid.createVariable('time', 'f4', ('time'))
        time[:] = timeST[:]

        # time[:] = (timeS[:]-1850)*dayPerY # time in days

        time.units         = "days since 1850-01-01"
        time.calendar      = "standard"
        time.axis          = "T"
        time.long_name     = "time"
        time.standard_name = "time"

        if field in ['lim']:
            lim = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            lim.units         = 'kg'
            lim.long_name     = 'total ice mass'
            lim.standard_name = 'land_ice_mass'
            # Default: derive the total ice mass from the 2D thickness field
            # written to lithk, so lim and lithk are consistent by
            # construction and the mass budget closes on all ice:
            #     lim[t] = Sum(lithk[t]) * A * rhoi
            # With --lim_from_imass use scalars.nc:imass instead, which masks
            # ice thinner than ice_limit (1 m) and therefore leaves a thin-ice
            # residual in the closure check.
            if lim_from_imass:
                lim[:] = imassc[:]
                print('lim <- scalars.nc:imass')
            else:
                lim[:] = lithk_massc[:]
                print(f'lim <- Sum(lithk)*A*rhoi ({nt} slices)')

        if field in ['limnsw']:
            limnsw = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            limnsw.units         = 'kg'
            limnsw.long_name     = 'mass above flotation'
            limnsw.standard_name = 'land_ice_mass_not_displacing_sea_water'
            limnsw[:] = imafc[:]

        if field in ['iareagr']:
            iareagr = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            iareagr.units         = 'm^2'
            iareagr.long_name     = 'grounded ice area'
            iareagr.standard_name = 'grounded_ice_sheet_area'
            iareagr[:] = iareagc[:]

        if field in ['iareafl']:
            iareafl = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            iareafl.units         = 'm^2'
            iareafl.long_name     = 'floating ice area'
            iareafl.standard_name = 'floating_ice_shelf_area'
            iareafl[:] = iareafc[:]

        ncid.group = source_id
        ncid.model = ism_id
        ncid.contact_name = CONTACT_NAME
        ncid.contact_email = CONTACT_EMAIL
        ncid.crs = 'epsg:3413'
        ncid.close()


    if field in FL_var:
        ncid = Dataset(outfilenamescal, 'w')
        ncid.createDimension('time', None)
        ncid.createDimension('bnds', 2)

        time = ncid.createVariable('time', 'f4', ('time'))
        time.bounds        = 'time_bnds'
        time.units         = "days since 1850-01-01"
        time.calendar      = "standard"
        time.axis          = "T"
        time.long_name     = "time"
        time.standard_name = "time"
        # time[:] = (timeS[0:-1]-1850)*dayPerY + 182 # time in days
        time[:] = timeFL[:]

        # CF bounds variable: must be named 'time_bnds' to match time:bounds
        time_bnds = ncid.createVariable('time_bnds', 'f4', ('time', 'bnds',))
        # time_bnds[:,0] = (timeS[0:-1]-1850)*dayPerY
        # time_bnds[:,1] = (timeS[0:-1]-1850)*dayPerY + dayPerY
        time_bnds[:, 0] = np.array([days_since_1850(int(timeS[t])-1, 1, 1) for t in range(nt)])
        time_bnds[:, 1] = timeST[:]

        if field in ['tendacabf']:
            tendacabf = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendacabf.units         = 'kg s-1'
            tendacabf.long_name     = 'total SMB flux'
            tendacabf.standard_name = 'tendency_of_land_ice_mass_due_to_surface_mass_balance'
            tendacabf[:] = tsmbfc[:]

        if field in ['tendlibmassbfgr']:
            tendlibmassbfg = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendlibmassbfg.units         = 'kg s-1'
            tendlibmassbfg.long_name     = 'Total BMB flux beneath grounded ice'
            tendlibmassbfg.standard_name = 'tendency_of_land_ice_mass_due_to_basal_mass_balance'
            # GrIS has no floating ice, so the full total_bmb_flux_tavg is under
            # grounded ice (total_bmlt_float is not available / is zero).
            tendlibmassbfg[:] = tbmbfc[:] - tbmltfc[:]

        if field in ['tendlibmassbffl']:
            tendlibmassbffl = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendlibmassbffl.units         = 'kg s-1'
            tendlibmassbffl.long_name     = 'total BMB flux beneath floating ice'
            tendlibmassbffl.standard_name = 'tendency_of_land_ice_mass_due_to_basal_mass_balance'
            tendlibmassbffl[:] = tbmltfc[:]  # zeros - no floating ice in GrIS

        if field in ['tendlicalvf']:
            tendlicalvf = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendlicalvf.units         = 'kg s-1'
            tendlicalvf.long_name     = 'total calving flux'
            tendlicalvf.standard_name = 'tendency_of_land_ice_mass_due_to_calving'
            # total_calving_flux_tavg already contains frontal melt; move it
            # out so tendlicalvf + tendlifmassbf reproduces the total calving
            # flux without double counting (mass-conservation recipe).
            tendlicalvf[:] = tcalfc[:] - tlatmeltfc[:]

        if field in ['tendlifmassbf']:
            tendlifmassbf = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendlifmassbf.units         = 'kg s-1'
            tendlifmassbf.long_name     = 'total calving and ice front melting flux'
            tendlifmassbf.standard_name = 'tendency_of_land_ice_mass_due_to_calving_and_ice_front_melting'
            # Frontal melt (ice front melting), kg/s, negative = loss.
            # Zero for retreat runs (submarine_melt = 0); from melt_rate_tavg
            # otherwise, so it is fully consistent with the 2D lifmassbf.
            tendlifmassbf[:] = tlatmeltfc[:]

        if field in ['tendligroundf']:
            tendligroundf = ncid.createVariable(field, 'f4', ('time'), fill_value=netCDF4.default_fillvals['f4'])
            tendligroundf.units         = 'kg s-1'
            tendligroundf.long_name     = 'total grounding line flux'
            tendligroundf.standard_name = 'tendency_of_grounded_ice_mass'
            # annual mean; internal flux, NOT part of the mass budget
            tendligroundf[:] = tglfc[:]

        ncid.group = source_id
        ncid.model = ism_id
        ncid.contact_name = CONTACT_NAME
        ncid.contact_email = CONTACT_EMAIL
        ncid.crs = 'epsg:3413'
        ncid.close()

    # We need to overwrite the 0-default value of the tendency scalars.
    # if field in fieldoverwrite:
    #    if (exp=='ctrl')or(exp=='historical'):
    #       # Here we replace the first value by the second value.
    #       name[0] = name[1]
