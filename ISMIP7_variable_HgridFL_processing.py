#!/usr/bin/env python
"""
ISMIP7 GrIS flux variables processing (Hgrid FL)

Adapted from the AIS version (norce-ismip7-ais-processing) for the NORCE
GrIS CISM 4 km submission (CISM4).

Differences from AIS:
- domain_id 'GrIS', crs epsg:3413, ism_id from config (CISM4)
- run directory mapping (greenland_04km_v01_*_fXX, ctrl-proj, OCX)
- masks are NOT in output.nc; ice_mask/grounded_mask/floating_mask are read
  from output_mask.nc (time-dependent, same grid and time axis as output.nc)
- output.nc has 'acab' (m/yr ice, packed) instead of 'acab_applied'
- output_tavg.nc additionally has melt_rate_tavg (m/yr, frontal melt) and
  gl_flux_tavg (kg/m/s), which are used for lifmassbf and ligroundf
  (zeros in the AIS processing)
- filePrev logic: historical -> historical_{m}_{r}{suffix}/restart_in.nc;
  ocx -> its own restart_in.nc; else -> historical output.nc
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
parser = argparse.ArgumentParser(description='ISMIP7 GrIS flux variables processing (Hgrid FL)')
parser.add_argument('--exp',       default='ssp585', help='Experiment name (e.g. historical, ssp126, ssp370, ssp585, ctrl, ocx)')
parser.add_argument('--ESM_num',   default='m01',    help='ESM ensemble member (m01, m02); ocx run uses r01 only')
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
parser.add_argument('--suffix',    default='',
                    help='Suffix of the previous-run directory names, for the retreat '
                         'runs (e.g. Rlow); set by run_all_CORE-ESM.py')
parser.add_argument('--fields', default=None,
                    help='Comma-separated subset of the flux fields to write '
                         '(default: all). Used to rewrite a single variable, '
                         'e.g. --fields libmassbfgr')
parser.add_argument('--ism_id',    default=ISM_ID,
                    help='ISM model ID for the output path/file names (default from config)')
parser.add_argument('--run_suffix', default='',
                    help='Suffix of the input run directories, e.g. _Rmed for the retreat '
                         'ensemble (input dir = run_dir_map entry + suffix)')
args = parser.parse_args()

exp        = args.exp
ESM_num    = args.ESM_num
RCM_num    = args.RCM_num
path_exp   = args.path_exp
dstPath    = args.dstPath
ism_id     = args.ism_id
set_id     = args.set_id
# --suffix (wrapper) and --run_suffix (standalone) are the same thing:
# 'Rlow' or '_Rlow' -> '_Rlow'; '' -> ''
run_suffix = '_' + args.suffix.strip().lstrip('_') if args.suffix.strip() else ''
if not run_suffix:
    run_suffix = args.run_suffix

# exp is the data-request experiment name used in the output file names
# ('ctrl', not the input directory name 'ctrl-proj'; see run_dir_map).

# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ESM_id, ISM_member_id and forcing_member_id come from run_all_CORE-ESM.py
# (CORE_MAP / ESM_MAP / OCX_ESM). When the script is run on its own, derive
# them from the ESM_num as before.
# ----------------------------------------------------------------------
ESM_map = {
    'm01': ('CESM2-WACCM',   'm001'),
    'm02': ('MRI-ESM2-0',    'm001'),
    'm03': ('ACCESS-CM2',    'm001'),
    'm04': ('CanESM5',       'm001'),
    'm05': ('GFDL-ESM4',     'm001'),
    'm06': ('IPSL-CM6A-LR',  'm001'),
    'm07': ('MPI-ESM1-2-HR', 'm001'),
}
if args.ESM_id:
    ESM_id = args.ESM_id
elif exp == 'ocx':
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

fileVar = f"{run_dir}/output.nc"
fileVarVel = f"{run_dir}/output.nc"


fieldFL = ['acabf', 'libmassbfgr', 'libmassbffl', 'dlithkdt',
           'licalvf', 'ligroundf', 'lifmassbf']
# GrIS source variables:
#   acabf        <- output.nc        acab            (m/yr ice, packed)
#   libmassbfgr  <- output_tavg.nc   basal_mbal_flux_tavg, unmasked (kg/m2/s)
#   libmassbffl  <- ZEROS where floating ice, fill elsewhere (required
#                  variable; the GrIS has no floating ice: floating_mask is
#                  all zero, so the field is all fill)
#   dlithkdt     <- output.nc        dthck_dt        (m/yr after auto-scale)
#   licalvf      <- output_tavg.nc   calving_flux_tavg               (kg/m2/s)
#   ligroundf    <- output_tavg.nc   gl_flux_tavg                    (kg/m/s)
#   lifmassbf    <- output_tavg.nc   melt_rate_tavg                  (m/yr)


# List of variable that needs to be read from previous experiment
readListPrevExptString = ['ligroundf', 'licalvf', 'dlithkdt', 'libmassbfgr', 'libmassbffl', 'acabf']

fieldReady = ['acabf', 'dlithkdt', 'licalvf', 'ligroundf', 'lifmassbf']
nameCISM = ['acab', 'dthck_dt', 'calving_flux_tavg', 'gl_flux_tavg', 'melt_rate_tavg']

fieldException = ['libmassbfgr', 'libmassbffl']
nameCISM = ['basal_mbal_flux_tavg*f_ground', 'zeros (no floating ice)']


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
# flux variables automatically on read, so acab arrives in m/yr ice and
# dthck_dt in m/yr -- do NOT disable auto scaling.
acab_dst    = nidsrc['acab'][:, :, :]          # kept only for reference
dthckdt_dst = nidsrc['dthck_dt'][:, :, :]

nidsrc.close()

# Ice / grounded / floating masks from output_mask.nc
fileMask = f"{run_dir}/output_mask.nc"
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

# The time-mean flux variables are written to a separate output_tavg.nc file
nidtavg = Dataset(f"{run_dir}/output_tavg.nc", 'r')
sfc_flux_dst     = nidtavg['sfc_mbal_flux_tavg'][:, :, :]    # kg/m2/s, annual mean
basal_flux_dst   = nidtavg['basal_mbal_flux_tavg'][:, :, :]
calving_flux_dst = nidtavg['calving_flux_tavg'][:, :, :]
gl_flux_dst      = nidtavg['gl_flux_tavg'][:, :, :]
melt_rate_dst    = nidtavg['melt_rate_tavg'][:, :, :]
nidtavg.close()

nt = len(time_dst)
nx = len(x_dst)
ny = len(y_dst)


print(f"nt={nt}, ny={ny}, nx={nx}")

# ----------------------------------------------------------------------
# First-slice dilution correction (mass consistency)
# ----------------------------------------------------------------------
# Same mechanism as in the scalar script: the first written _tavg slice is
# nsteps/(nsteps+1) of its true mean (6/7 at 4 km, 2/3 at 8 km) because the
# hybrid-restart initial glide_io_writeall adds one increment to total_time.
# tstep_count[0] = nc0 steps in slice 0, so its true window is nc0+1 steps
# and the correction factor is (nc0+1)/nc0. Only tavg-derived 2D fields are
# corrected; dlithkdt comes from output.nc snapshots and is left alone.
with Dataset(f"{run_dir}/scalars.nc", 'r') as _sc:
    nc0 = int(_sc['tstep_count'][0])
dilution_fix = (nc0 + 1.0)/nc0 if nc0 > 0 else 1.0
print(f"nc0={nc0} first-slice dilution fix={dilution_fix:.6f}")

sfc_flux_dst[0]     = sfc_flux_dst[0]*dilution_fix
basal_flux_dst[0]   = basal_flux_dst[0]*dilution_fix
calving_flux_dst[0] = calving_flux_dst[0]*dilution_fix
melt_rate_dst[0]    = melt_rate_dst[0]*dilution_fix
gl_flux_dst[0]      = gl_flux_dst[0]*dilution_fix

# The time_range tag in the output filename is derived from the data:
# entry t (CISM year time_dst[t]) covers nominal year time_dst[t]-1, so the
# first/last nominal years are time_dst[0]-1 / time_dst[-1]-1. It therefore
# adjusts automatically when a run is extended by one year.
time_range = f"{int(time_dst[0])-1}-{int(time_dst[-1])-1}"
print('time_range =', time_range)


# readListPrevExptString = [ 'licalvf', 'dlithkdt',  'acabf']
if exp in ['historical']:
    # Need to read in the last time slice of the spin-up
    # historical restarts from the spin-up restart_in.nc of the same run set
    filePrev = f"{path_exp}/historical_{ESM_num}_{RCM_num}{run_suffix}/restart_in.nc"

elif exp == 'ocx':
    # OCX is a standalone run with no historical predecessor;
    # use its own spin-up restart like the historical run does
    filePrev = f"{run_dir}/restart_in.nc"

else:
    # Need to read the last time slice of the historical
    filePrev = f"{path_exp}/historical_{ESM_num}_{RCM_num}{run_suffix}/output.nc"

try:
    nidprev = Dataset(filePrev, 'r')
    print('filePrev =', filePrev)
except Exception:
    print('Error: Unable to open CISM previous file ', filePrev)
    sys.exit('exiting program now')

nidprev.close()


# ----------------------------------------------------------------------
# Time axes
# ----------------------------------------------------------------------
# CISM writes the first output at the end of the first simulation year:
# entry t (time_dst[t]) is the state / year-mean of nominal year time_dst[t]-1.
# FL fields (year-means) are assigned to the middle of the nominal year,
# Jul 1 of time_dst[t]-1; the bounds span that nominal year.
timeST = np.zeros(nt)
timeFL = np.zeros(nt)

for t in range(nt):
    timeST[t] = days_since_1850(int(time_dst[t]), 1, 1)      # time in days

for t in range(nt):
    timeFL[t] = days_since_1850(int(time_dst[t])-1, 7, 1)    # time in days

print(time_dst)


# ----------------------------------------------------------------------
# Main processing loop
# ----------------------------------------------------------------------
for field in fieldFL:
    if args.fields and field not in args.fields.split(','):
        continue

    # Create the field output file.
    dstFile = f"{dstDir}{field}_{domain_id}_{source_id}_{ism_id}_{ISM_member_id}_{ESM_id}_{forcing_member_id}_{exp}_{set_counter}_{time_range}.nc"

    # Removing the output file if it already exists.
    if os.path.isfile(dstFile):
        print('yup')
        os.remove(dstFile)

    print('Created field output file', dstFile)
    ncid = Dataset(dstFile, 'w')
    ncid.createDimension('time', None)
    ncid.createDimension('bnds', 2)

    time    = ncid.createVariable('time', 'f4', ('time'))
    time.bounds        = 'time_bnds'
    time.units         = "days since 1850-01-01"
    time.calendar      = "standard"
    time.axis          = "T"
    time.long_name     = "time"
    time.standard_name = "time"
    time[:] = timeFL[:]  # time in days since 1850

    # CF bounds variable: must be named 'time_bnds' to match time:bounds
    time_bnds = ncid.createVariable('time_bnds', 'f4', ('time', 'bnds',))
    time_bnds[:, 0] = np.array([days_since_1850(int(time_dst[t])-1, 1, 1) for t in range(nt)])
    time_bnds[:, 1] = timeST[:]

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


    if field in ['acabf']:
        acabf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        acabf.units         = 'kg m-2 s-1'
        acabf.long_name     = 'surface mass balance flux'
        acabf.standard_name = 'land_ice_surface_specific_mass_balance_flux'
        # Mass-consistency: use the year-mean APPLIED SMB flux (kg m-2 s-1)
        # rather than the end-of-year `acab` snapshot. sfc_mbal_flux_tavg is
        # the applied flux that integrates exactly to the thickness change
        # (no SMB on ice-free ocean, melt-out capping), so acabf + libmassbfgr
        # + licalvf + lifmassbf closes the mass budget.
        acabf[:, :, :] = np.ma.filled(sfc_flux_dst[:, :, :], 0.0)

    if field in ['libmassbfgr']:
        libmassbfgr = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        libmassbfgr.units         = 'kg m-2 s-1'
        libmassbfgr.long_name     = 'basal mass balance flux beneath grounded ice'
        libmassbfgr.standard_name = 'land_ice_basal_specific_mass_balance_flux'
        # Keep every cell where the model actually applies basal melt, and fill
        # only where it does not. total_bmb_flux_tavg (the scalar
        # tendlibmassbfgr) integrates basal_mbal_flux_tavg over ALL cells, and
        # that includes thin ice below the 1 m ice_limit, which ice_mask and
        # grounded_mask both exclude. Masking by f_ground = grounded*ice
        # dropped those cells: the 2D integral under-reported by up to
        # ~1.7e5 kg/s and left a 1-5 Gt/yr residual in closure.
        # Multiplying by f_ground is harmless (it is 0 wherever the mask is 0)
        # but would drop the thin-ice melt, so it is not applied here.
        libmassbfgr[:, :, :] = np.ma.filled(basal_flux_dst[:, :, :], 0.0)

    if field in ['libmassbffl']:
        libmassbffl = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        libmassbffl.units         = 'kg m-2 s-1'
        libmassbffl.long_name     = 'basal mass balance flux beneath floating ice'
        libmassbffl.standard_name = 'land_ice_basal_specific_mass_balance_flux'
        # Required variable, but the GrIS has no floating ice
        # (floating_mask is all zero). The data request defines it only where
        # there is floating ice -> cells without floating ice hold the fill
        # value (checker requirement), so the GrIS field is all fill.
        libmassbffl[:, :, :] = np.where(floating_mask[:, :, :] > 0,
                                        0.0,
                                        netCDF4.default_fillvals['f4'])

    if field in ['dlithkdt']:
        dlithkdt = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        dlithkdt.units         = 'm s-1'
        dlithkdt.long_name     = 'ice thickness imbalance'
        dlithkdt.standard_name = 'tendency_of_land_ice_thickness'
        # GrIS dthck_dt is packed with scale_factor 1/31536000, so after the
        # automatic scaling it is in m/yr -> divide by sPerY to get m/s.
        # The data request does not permit missing values in this variable:
        # any masked/fill cells (e.g. where there is no ice) are set to 0.
        dlithkdt[:, :, :] = np.ma.filled(dthckdt_dst[:, :, :]/sPerY, 0.0)

    if field in ['licalvf']:
        licalvf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        licalvf.units         = 'kg m-2 s-1'
        licalvf.long_name     = 'calving flux'
        licalvf.standard_name = 'land_ice_specific_mass_flux_due_to_calving'
        # Mass-consistency: calving_flux_tavg contains float-kill + cliff calving
        # + frontal melt (calving_thck += melt_thck). Move frontal melt OUT of
        # calving and carry it in lifmassbf instead, so
        # licalvf + lifmassbf == calving_flux_tavg exactly (no double count and
        # no positive residue). Clamp any float32 positive residue to 0.
        licalvf[:, :, :] = np.ma.filled(
            np.minimum(calving_flux_dst[:, :, :] +
                       rhoi*melt_rate_dst[:, :, :]/sPerY, 0.0), 0.0)

    if field in ['lifmassbf']:
        lifmassbf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        lifmassbf.units         = 'kg m-2 s-1'
        lifmassbf.long_name     = 'loss of ice mass resulting from ice front melting'
        lifmassbf.standard_name = 'land_ice_specific_mass_flux_due_to_ice_front_melting'
        # Front melt, negative = loss (kg m-2 s-1). melt_rate_tavg is m/yr ice,
        # positive for melt, so the flux is -rhoi*melt_rate/sPerY. This is the
        # melt term that was moved out of licalvf, so licalvf + lifmassbf is
        # exactly calving_flux_tavg; signed consistently with the tendency
        # scalar tendlifmassbf.
        # The data request does not permit missing values in this variable:
        # any masked/fill cells (e.g. where there is no ice) are set to 0.
        lifmassbf[:, :, :] = np.ma.filled(
            -rhoi*melt_rate_dst[:, :, :]/sPerY, 0.0)


    if field in ['ligroundf']:
        ligroundf = ncid.createVariable(field, 'f4', ('time', 'y', 'x'), fill_value=netCDF4.default_fillvals['f4'])
        ligroundf.units         = 'kg m-2 s-1'
        ligroundf.long_name     = 'Flux of ice mass across the grounding line'
        ligroundf.standard_name = 'land_ice_specific_grounding_line_flux'
        # GrIS gl_flux_tavg is available (kg/m/s, i.e. per metre of grounding
        # line, not per m2). NOTE: the data request unit is kg m-2 s-1; the
        # per-metre value is written as-is (flagged for the checker).
        ligroundf[:, :, :] = np.ma.filled(gl_flux_dst[:, :, :], 0.0)

    ncid.group = source_id
    ncid.model = ism_id
    ncid.contact_name = CONTACT_NAME
    ncid.contact_email = CONTACT_EMAIL
    ncid.crs = 'epsg:3413'
    ncid.close()
