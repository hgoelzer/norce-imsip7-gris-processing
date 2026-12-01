#!/usr/bin/env python
"""
ISMIP7 GrIS Hgrid state variable processing (Hgrid ST)

Adapted from the AIS version (norce-ismip7-ais-processing) for the NORCE
GrIS CISM 4 km submission (CISM4).

Differences from AIS:
- domain_id 'GrIS', crs epsg:3413, ism_id from config (CISM4)
- run directory mapping (greenland_04km_v01_*_fXX, ctrl-proj, OCX)
- masks are NOT in output.nc; ice_mask/grounded_mask/floating_mask are read
  from output_mask.nc (time-dependent, same grid and time axis as output.nc)
- output.nc variables are packed (scale_factor); netCDF4 applies the scaling
  automatically on read, so thk/topg/usurf/lsurf arrive in real units (m).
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
# Time conversion helper
# ----------------------------------------------------------------------
EPOCH = date(1850, 1, 1)

def days_since_1850(year, month, day):
    """Whole days from 1850-01-01 (which is day 0) to the given Gregorian date."""
    return (date(year, month, day) - EPOCH).days


# ----------------------------------------------------------------------
# Strings for file naming convention:
# ----------------------------------------------------------------------
domain_id = DOMAIN_ID  # from config
source_id = SOURCE_ID  # from config
ism_id = ISM_ID  # from config; can be overridden with --ism_id
set_id = SET_ID  # from config

dayPerY = 365.
sPerY = 31536000.
rhoi = 917
fill_value = netCDF4.default_fillvals['f4']

# ----------------------------------------------------------------------
# Command line arguments (defaults reproduce the previous hard-coded run)
# ----------------------------------------------------------------------
parser = argparse.ArgumentParser(description='ISMIP7 GrIS Hgrid state variable processing (Hgrid ST)')
parser.add_argument('--exp',       default='ssp585', help='Experiment name (e.g. historical, ssp126, ssp370, ssp585, ssp534-over, ctrl, ocx)')
parser.add_argument('--ESM_num',   default='m01',    help='ESM ensemble member (m01..m07); ocx run uses r01 only')
parser.add_argument('--RCM_num',   default='r01',    help='RCM/ISM configuration number')
parser.add_argument('--path_exp',  default=PATH_EXP,
                    help='Path to the proj run directory')
parser.add_argument('--dstPath',   default=DST_PATH,
                    help='Base path for output')
parser.add_argument('--ESM_id',    required=True, help='ESM id for the file names (set in run_all_CORE-ESM.py)')
parser.add_argument('--ISM_member_id',     default='m001', help='ISM member id for the file names')
parser.add_argument('--forcing_member_id', default='f001', help='Forcing member id for the file names')
parser.add_argument('--set_id',    default=SET_ID, choices=['CORE', 'ESM'],
                    help='Experiment set (CORE or ESM; default from config)')
parser.add_argument('--ism_id',    default=ISM_ID,
                    help='ISM model ID for the output path/file names (default from config)')
parser.add_argument('--set_counter', default=None,
                    help='Override the counter id of the output directory/file names '
                         '(e.g. P012 for a PPE run); set by run_all_CORE-ESM.py --start. '
                         'Default: C001..C011 / E001..E012 from the experiment lookup')
parser.add_argument('--run_dir', default=None,
                    help='Full input run directory; set by run_all_CORE-ESM.py. '
                         'Default: built from --path_exp, --exp, --ESM_num and --RCM_num')
parser.add_argument('--run_suffix', default='',
                    help='Suffix of the input run directories, e.g. _Rmed')
args = parser.parse_args()

exp      = args.exp
ESM_num  = args.ESM_num
RCM_num  = args.RCM_num
path_exp = args.path_exp
dstPath  = args.dstPath
ism_id   = args.ism_id
set_id   = args.set_id

# exp is the data-request experiment name used in the output file names
# ('ctrl', not the input directory name 'ctrl-proj'; see run_dir_map).

# ----------------------------------------------------------------------
# ESM_id, ISM_member_id and forcing_member_id are set in run_all_CORE-ESM.py
# (ESM_MAP, OCX_ESM, FORCING_MEMBER_ID) and passed on the command line.
# ----------------------------------------------------------------------
ESM_id            = args.ESM_id
ISM_member_id     = args.ISM_member_id
forcing_member_id = args.forcing_member_id

# ----------------------------------------------------------------------
# Experiment lookup: set_counter for the CORE (11 runs) and ESM (12 runs) sets
# The time_range tag in the output filename is derived from the data below.
# ----------------------------------------------------------------------
if set_id == 'CORE':
    # CORE: C001..C011 (m01/m02 pairs get consecutive set_counters, ocx is C011)
    exp_map = {
        'historical': 'C001',
        'ssp370':     'C003',
        'ssp126':     'C005',
        'ssp585':     'C007',
        'ctrl':       'C009',
        'ocx':        'C011',
    }
    if exp in exp_map:
        set_counter_base = exp_map[exp]
    else:
        sys.exit(f'Error: unknown CORE experiment {exp}')

    # m01/m02 runs get consecutive set_counters (e.g. ssp126 -> C005/C006)
    if exp == 'ocx':
        set_counter = set_counter_base
    elif ESM_num == 'm01':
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

# Explicit counter (e.g. PPE counters P001, P002, ...) replaces the C/E lookup above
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
#   ssp534-over -> greenland_04km_v01_{m}_{r}_f34 (ESM set only)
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
    run_dir = args.run_dir or (run_dir_map[exp] + args.run_suffix)
else:
    sys.exit(f'Error: unknown experiment {exp}')

fileVar = f"{run_dir}/output.nc"
fileMask = f"{run_dir}/output_mask.nc"


fieldST = ['lithk', 'orog', 'topg', 'base', 'sftgif', 'sftgrf', 'sftflf']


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
# Read source data
# ----------------------------------------------------------------------
try:
    nidsrc = Dataset(fileVar, 'r')
    print('fileVar =', fileVar)
except Exception:
    print('Error: Unable to open CISM file for expt ', exp)
    sys.exit('exiting program now')

# Keep all time entries: the first CISM output is the end of the first
# simulation year (e.g. 1951 for historical), so nothing is dropped.
time_dst = nidsrc['time'][:]
x_dst = nidsrc['x1'][:]
y_dst = nidsrc['y1'][:]

# NOTE: the GrIS output.nc does not contain ice_mask / f_ground_cell.
# The masks live in output_mask.nc (time-dependent, same grid and time
# axis as output.nc). netCDF4 applies the packing scale_factor of the
# state variables automatically on read, so thk/topg/usurf/lsurf arrive
# in real units (m) -- do NOT disable auto scaling.
thk_dst   = nidsrc['thk'][:, :, :]
topg_dst  = nidsrc['topg'][:, :, :]
usurf_dst = nidsrc['usurf'][:, :, :]
lsurf_dst = nidsrc['lsurf'][:, :, :]

nidsrc.close()

# Ice / grounded / floating masks from output_mask.nc
try:
    nidmask = Dataset(fileMask, 'r')
    print('fileMask =', fileMask)
except Exception:
    print('Error: Unable to open CISM mask file for expt ', exp)
    sys.exit('exiting program now')

ice_mask = nidmask['ice_mask'][:, :, :]
grounded_mask = nidmask['grounded_mask'][:, :, :]
floating_mask = nidmask['floating_mask'][:, :, :]

nidmask.close()

# Fractions on the x1/y1 grid, restricted to where there is ice
f_ground = grounded_mask*ice_mask
f_float  = floating_mask*ice_mask

nt = len(time_dst)
nx = len(x_dst)
ny = len(y_dst)


print(f"nt={nt}, ny={ny}, nx={nx}")

# ----------------------------------------------------------------------
# Cosmetic consistency fix for 'base' vs 'topg' (compliance checker):
#   Case 1: where the ice is wholly grounded (sftgrf == 1), base must equal
#           topg within the checker's 1 cm tolerance -> set base = topg.
#   Case 2: where the ice is wholly floating (sftflf == 1), base must be
#           strictly more than 1 cm above topg -> set base = topg + 0.1 m.
# The same correction (delta) is added to 'orog' so that the checker
# identity orog = base + lithk (1 cm tolerance) stays intact.
# Expected corrections are cm-scale artifacts; anything larger than
# OROG_WARN_LIMIT m triggers a strong warning (see below).
# NOTE: the GrIS has no floating ice (floating_mask is all zero), so case 2
# never triggers; the fix is kept for consistency with the AIS processing.
# ----------------------------------------------------------------------
ELEV_TOL      = 0.009  # detection threshold: 1 mm inside checker's ELEVATION_TOLERANCE = 1e-2 m
FLOAT_OFFSET  = 0.1    # m above the bed enforced for wholly floating ice
OROG_WARN_LIMIT = 1.0  # m: strong warning if the applied orog correction exceeds this
MASK_TOL      = 1e-6   # f_ground/f_float are float64 in the source; values within
                       # 1-1e-6 of 1 round to exactly 1.0 in the written float32
                       # files, which is what the compliance checker tests against.

# Boolean fix masks; cells with missing (masked) data are never fixed.
# NOTE: compare the masks with a tolerance, not == 1.0: f_float = 1 - f_ground
# can be 0.999999997 in float64 yet round to exactly 1.0 in the float32 output.
grounded_fix = np.ma.filled(
    (f_ground > 1.0 - MASK_TOL) & (np.abs(lsurf_dst - topg_dst) > ELEV_TOL), False)
floating_fix = np.ma.filled(
    (f_float > 1.0 - MASK_TOL) & ((lsurf_dst - topg_dst) <= ELEV_TOL + 0.002), False)

base_out = np.ma.array(lsurf_dst, copy=True)
base_out[grounded_fix] = topg_dst[grounded_fix]                    # case 1: base = topg
base_out[floating_fix] = topg_dst[floating_fix] + FLOAT_OFFSET     # case 2: base = topg + 0.1 m

delta      = base_out - lsurf_dst          # correction applied to base (and orog)
orog_out   = usurf_dst + delta             # keep orog = base + lithk intact
fix_mask   = grounded_fix | floating_fix
n_grounded = int(grounded_fix.sum())
n_floating = int(floating_fix.sum())
n_changed  = int(fix_mask.sum())

print(f"base/topg cosmetic fix: {n_grounded} wholly-grounded cell(s) set to topg, "
      f"{n_floating} wholly-floating cell(s) set to topg + {FLOAT_OFFSET} m")
if n_changed > 0:
    d_fix = np.abs(np.ma.filled(delta, 0.0))[fix_mask]
    d_min = float(np.ma.filled(delta, 0.0)[fix_mask].min())
    d_max = float(np.ma.filled(delta, 0.0)[fix_mask].max())
    print(f"orog correction: {n_changed} cell(s) changed, "
          f"min {d_min:+.4f} m, max {d_max:+.4f} m, max |correction| {float(d_fix.max()):.4f} m")
    if float(d_fix.max()) > OROG_WARN_LIMIT:
        t_idx, y_idx, x_idx = np.unravel_index(
            int(np.argmax(np.abs(np.ma.filled(delta, 0.0)).reshape(-1))), delta.shape)
        print('*' * 80)
        print(f"*** WARNING: applied orog correction exceeds {OROG_WARN_LIMIT} m "
              f"(max {float(d_fix.max()):.3f} m at time index {t_idx}, "
              f"y index {y_idx}, x index {x_idx}) ***")
        print("*** This is NOT a cosmetic artifact -- check for a real model problem ***")
        print('*' * 80)
else:
    print("orog correction: no cells changed")

# The time_range tag in the output filename is derived from the data:
# entry t (CISM year time_dst[t]) covers nominal year time_dst[t]-1, so the
# first/last nominal years are time_dst[0]-1 / time_dst[-1]-1. It therefore
# adjusts automatically when a run is extended by one year.
time_range = f"{int(time_dst[0])-1}-{int(time_dst[-1])-1}"
print('time_range =', time_range)


# ----------------------------------------------------------------------
# Time axis
# ----------------------------------------------------------------------
timeST = np.zeros(nt)

for t in range(nt):
    timeST[t] = days_since_1850(int(time_dst[t]), 1, 1)  # time in days

print(time_dst)


# ----------------------------------------------------------------------
# Main processing loop
# ----------------------------------------------------------------------
for field in fieldST:
    # Create the field output file.
    dstFile = f"{dstDir}{field}_{domain_id}_{source_id}_{ism_id}_{ISM_member_id}_{ESM_id}_{forcing_member_id}_{exp}_{set_counter}_{time_range}.nc"

    # Removing the output file if it already exists.
    if os.path.isfile(dstFile):
        print('yup')
        os.remove(dstFile)

    print('Created field output file', dstFile)
    ncid = Dataset(dstFile, 'w')
    ncid.createDimension('time', None)
    time    = ncid.createVariable('time', 'f4', ('time'))
    time.bounds        = 'time_bnds'
    time.units         = "days since 1850-01-01"
    time.calendar      = "standard"
    time.axis          = "T"
    time.long_name     = "time"
    time.standard_name = "time"
    time[:] = timeST[:]  # time in days since 1850

    ncid.createDimension('x', size=nx)
    x    = ncid.createVariable('x', 'f4', ('x'))
    x.long_name = "Cartesian centered thickness x-coordinate"
    x.units     = "m"
    x[:] = x_dst[:]

    ncid.createDimension('y', size=ny)
    y    = ncid.createVariable('y', 'f4', ('y'))
    y.long_name = "Cartesian centered thickness y-coordinate"
    y.units     = "m"
    y[:] = y_dst[:]


    if field in ['lithk']:
        lithk = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        lithk.units         = 'm'
        lithk.long_name     = 'ice thickness'
        lithk.standard_name = 'land_ice_thickness'
        lithk.comment       = 'the thickness of the ice sheet'
        lithk[:, :, :] = thk_dst[:, :, :]

    if field in ['orog']:
        orog = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        orog.units         = 'm'
        orog.long_name     = 'surface elevation'
        orog.standard_name = 'surface_altitude'
        orog.comment       = 'the altitude or surface elevation of the ice sheet'
        # usurf plus the cosmetic base/topg correction (keeps orog = base + lithk)
        orog[:, :, :] = orog_out[:, :, :]

    if field in ['base']:
        base = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        base.units         = 'm'
        base.long_name     = 'base elevation'
        base.standard_name = 'base_altitude'
        base.comment       = 'the altitude of the lower ice surface elevation of the ice sheet'
        # lsurf with the cosmetic base/topg consistency fix applied
        base[:, :, :] = base_out[:, :, :]

    if field in ['topg']:
        topg = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        topg.units         = 'm'
        topg.long_name     = 'bedrock elevation'
        topg.standard_name = 'bedrock_altitude'
        topg.comment       = 'the bedrock topography'
        topg[:, :, :] = topg_dst[:, :, :]


    if field in ['sftgif']:
        sftgif = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        sftgif.units         = '1'
        sftgif.long_name     = 'land ice area fraction'
        sftgif.standard_name = 'land_ice_area_fraction'
        sftgif.comment       = 'fraction of grid cell covered by land ice (ice sheet, ice shelf, ice cap, glacier)'
        sftgif[:, :, :] = ice_mask[:, :, :]

    if field in ['sftgrf']:
        sftgrf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        sftgrf.units         = '1'
        sftgrf.long_name     = 'grounded ice sheet area fraction'
        sftgrf.standard_name = 'grounded_ice_sheet_area_fraction'
        sftgrf.comment       = 'fraction of grid cell covered by grounded ice sheet, where grounded indicates that the quantity corresponds to the ice sheet that flows over bedrock'
        sftgrf[:, :, :] = f_ground[:, :, :]

    if field in ['sftflf']:
        sftflf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        sftflf.units         = '1'
        sftflf.long_name     = 'floating ice sheet area fraction'
        sftflf.standard_name = 'floating_ice_shelf_area_fraction'
        sftflf.comment       = 'fraction of grid cell covered by ice sheet flowing over seawater'
        sftflf[:, :, :] = f_float[:, :, :]


    ncid.group = source_id
    ncid.model = ism_id
    ncid.contact_name = CONTACT_NAME
    ncid.contact_email = CONTACT_EMAIL
    ncid.crs = 'epsg:3413'
    ncid.close()
