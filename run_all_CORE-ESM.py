#!/usr/bin/env python
"""
Wrapper script: run all 4 ISMIP7 NORCE GrIS processing scripts for the
11 CORE experiments and the 12 ESM experiments in the proj run directory.

CORE experiments (set_counter):
    historical m01 -> C001   (1950-2014)
    historical m02 -> C002   (1950-2014)
    ssp370     m01 -> C003   (2015-2100)
    ssp370     m02 -> C004   (2015-2100)
    ssp126     m01 -> C005   (2015-2300)
    ssp126     m02 -> C006   (2015-2300)
    ssp585     m01 -> C007   (2015-2300)
    ssp585     m02 -> C008   (2015-2300)
    ctrl       m01 -> C009   (2015-2300)
    ctrl       m02 -> C010   (2015-2300)
    ocx        r01 -> C011   (1960-2025)
ESM experiments (set_counter):
    ssp534-over m01 -> E001   (2015-2300)
    ssp534-over m02 -> E002   (2015-2300)
    historical  m03 -> E003   (1950-2014)
    ssp370      m03 -> E004   (2015-2100)
    historical  m04 -> E005   (1950-2014)
    ssp370      m04 -> E006   (2015-2100)
    historical  m05 -> E007   (1950-2014)
    ssp370      m05 -> E008   (2015-2100)
    historical  m06 -> E009   (1950-2014)
    ssp370      m06 -> E010   (2015-2100)
    historical  m07 -> E011   (1950-2014)
    ssp370      m07 -> E012   (2015-2100)
Runs whose input directory does not exist are skipped.

The scripts run in the order HgridST, HgridFL, scalar, VelogridST: the scalar
script needs the licalvf and lifmassbf files written by HgridFL. The grid
resolution (--res, in km, default 4) is passed to the scalar script.

The time_range tag in the output filenames is derived from the actual time
axis of the model output, so it adjusts automatically when a run is
extended.
Usage:
    python run_all_CORE-ESM.py                 # run everything (CORE and ESM)
    python run_all_CORE-ESM.py --set CORE      # run only the CORE set (or ESM)
                                           # CORE and ESM at the same time: start two
                                           # copies, one per set (runs inside each
                                           # copy are sequential):
                                           #   python run_all_CORE-ESM.py --set CORE &
                                           #   python run_all_CORE-ESM.py --set ESM &
    python run_all_CORE-ESM.py --exp ssp126    # run only one experiment (all members)
    python run_all_CORE-ESM.py --exp C003      # run one CORE case by counter id
    python run_all_CORE-ESM.py --exp E004      # run one ESM case by counter id
    python run_all_CORE-ESM.py --exp C003 E004 # run several cases
    python run_all_CORE-ESM.py --res 4         # grid resolution in km (default 4), used for the
                                           # cell area of the scalars tendlicalvf and tendlifmassbf;
                                           # it can be combined with the other arguments:
    python run_all_CORE-ESM.py --exp C003 --res 4
    python run_all_CORE-ESM.py --set ESM --res 4
    python run_all_CORE-ESM.py --dryrun        # only print what would be run

PPE counters (P001, P002, ...):
    By default the counter ids are C001..C011 (CORE) and E001..E012 (ESM).
    With --start P0xx the selected runs are instead numbered consecutively
    from P0xx, in the order of the RUNS list (CORE first, then ESM), so the
    counter is continuous across the CORE and ESM sets. A run that is skipped
    (missing input) still uses up its counter, so the numbering does not
    depend on what is on disk. At the end the script prints the counter to
    use for the next run (--start P0yy).
    --ISM_member_id and --forcing_member_id (default: CORE_MAP / ESM_MAP /
    OCX_ESM: m001, and f001 or f002 for ESM m03..m07) set the
    member ids written in the output file names (e.g. m002, f002 for a PPE
    member); they apply to every run of the call.
    The output goes to .../PPE/P0xx/ (the C and E counters go to .../CORE/ and
    .../ESM/).

    # PPE 1, only CORE, ISM member m002        -> P001..P011
    python run_all_CORE-ESM.py --set CORE --start P001 --ISM_member_id m002
    # PPE 2, only CORE, m001 and forcing f002  -> P012..P022
    python run_all_CORE-ESM.py --set CORE --start P012 --forcing_member_id f002
    # PPE 3, CORE and ESM (23 runs)            -> P023..P045
    python run_all_CORE-ESM.py --start P023 --ISM_member_id m003
    # (next one then starts at P046)

Input directories (retreat runs, other resolutions):
    --path_exp DIR   directory with the run directories (default: PATH_EXP
                     at the top of this script)
    --suffix Rlow    suffix of the run directory names (R05, R95, Rhigh, Rlow,
                     Rmed): historical_m01_r01_Rlow, ctrl-proj_m02_r02_Rmed,
                     greenland_08km_v01_m01_r01_f70_R05, OCX_R95, ...
    --res 8          the forced runs are looked up as greenland_08km_v01_...
                     (greenland_04km_v01_... for --res 4)
    # PPE 11, CORE retreat Rlow, 8 km
    python run_all_CORE-ESM.py --set CORE --res 8 --start P171 --ISM_member_id m002 \
        --forcing_member_id f004 --path_exp <.../08km_retreat/.../proj> --suffix Rlow
    All the PPE commands are in ppe_commands.sh.
"""

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime

# Top-level configuration (output tree default)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DST_PATH

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Directory with the model run (input) directories. It is passed to the
# processing scripts with --path_exp, so it overrides PATH_EXP in config.py.
PATH_EXP = '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf4.20'

# ISMIP7_variable_HgridFL_processing.py must run before
# ISMIP7_scalar_processing.py only if the scalar script integrates the 2D
# fields; in this branch the tendencies come from scalars.nc *_tavg, so the
# order is kept for a stable output sequence.
SCRIPTS = [
    'ISMIP7_variable_HgridST_processing.py',
    'ISMIP7_variable_HgridFL_processing.py',
    'ISMIP7_scalar_processing.py',
    'ISMIP7_variable_VelogridST_processing.py',
]

# Grid resolution in km, used by ISMIP7_scalar_processing.py for the cell area.
# It is now set with the command line argument --res (default '4', see main()).
#res = '4'

# (set_id, exp, ESM_num, RCM_num) for the 11 CORE runs and the 12 ESM runs.
# The ocx run has no ESM member; it is identified by RCM_num only.
# The order within each set matches the counters in CORE.csv / ESM.csv
# (C001 = first CORE entry, E001 = first ESM entry).
RUNS = [
    ('CORE', 'historical',  'm01', 'r01'),
    ('CORE', 'historical',  'm02', 'r02'),
    ('CORE', 'ssp370',      'm01', 'r01'),
    ('CORE', 'ssp370',      'm02', 'r02'),
    ('CORE', 'ssp126',      'm01', 'r01'),
    ('CORE', 'ssp126',      'm02', 'r02'),
    ('CORE', 'ssp585',      'm01', 'r01'),
    ('CORE', 'ssp585',      'm02', 'r02'),
    ('CORE', 'ctrl',        'm01', 'r01'),
    ('CORE', 'ctrl',        'm02', 'r02'),
    ('CORE', 'ocx',         None,  'r01'),
    ('ESM',  'ssp534-over', 'm01', 'r01'),
    ('ESM',  'ssp534-over', 'm02', 'r02'),
    ('ESM',  'historical',  'm03', 'r03'),
    ('ESM',  'ssp370',      'm03', 'r03'),
    ('ESM',  'historical',  'm04', 'r03'),
    ('ESM',  'ssp370',      'm04', 'r03'),
    ('ESM',  'historical',  'm05', 'r03'),
    ('ESM',  'ssp370',      'm05', 'r03'),
    ('ESM',  'historical',  'm06', 'r03'),
    ('ESM',  'ssp370',      'm06', 'r03'),
    ('ESM',  'historical',  'm07', 'r03'),
    ('ESM',  'ssp370',      'm07', 'r03'),
]

# ESM_id, ISM_member_id and forcing_member_id for the output file names, by
# ESM ensemble member. CORE and ESM have separate maps (run them separately:
# --set CORE and --set ESM).
CORE_MAP = {
    'm01': ('CESM2-WACCM',  'm001', 'f001'),
    'm02': ('MRI-ESM2-0',   'm001', 'f001'),
}
ESM_MAP = {
    'm01': ('CESM2-WACCM',  'm001', 'f001'),
    'm02': ('MRI-ESM2-0',   'm001', 'f001'),
    'm03': ('ACCESS-CM2',   'm001', 'f002'),
    'm04': ('CanESM5',      'm001', 'f002'),
    'm05': ('GFDL-ESM4',    'm001', 'f002'),
    'm06': ('IPSL-CM6A-LR', 'm001', 'f002'),
    'm07': ('MPI-ESM1-2-HR', 'm001', 'f002'),
}
SET_MAPS = {'CORE': CORE_MAP, 'ESM': ESM_MAP}
# The ocx run doesn't have an ESM; use ERA5
OCX_ESM = ('ERA5', 'm001', 'f001')

# Python interpreter used to run the processing scripts: the same one that
# runs this wrapper (sys.executable), so activate a conda env with netCDF4,
# numpy and scipy before calling `python run_all_CORE-ESM.py` (see README.md).

def run_dir(exp, ESM_num, RCM_num, path_exp=PATH_EXP, res='4', suffix=''):
    """Input run directory for a given experiment (GrIS proj layout).

    The forced runs are named greenland_{res:02d}km_v01_... (04km, 08km).
    suffix (e.g. '_Rlow', see norm_suffix) is appended to the directory
    name of the retreat runs: historical_m01_r01_Rlow, OCX_Rlow, ...
    """
    gr = f"greenland_{int(float(res)):02d}km_v01"
    if exp == 'ocx':
        name = "OCX"
    elif exp == 'historical':
        name = f"historical_{ESM_num}_{RCM_num}"
    elif exp == 'ctrl':
        name = f"ctrl-proj_{ESM_num}_{RCM_num}"
    elif exp == 'ssp534-over':
        name = f"{gr}_{ESM_num}_{RCM_num}_f34"
    elif exp == 'ssp370':
        name = f"{gr}_{ESM_num}_{RCM_num}_f70"
    elif exp == 'ssp126':
        name = f"{gr}_{ESM_num}_{RCM_num}_f26"
    elif exp == 'ssp585':
        name = f"{gr}_{ESM_num}_{RCM_num}_f85"
    else:
        sys.exit(f'Error: unknown experiment {exp}')
    return f"{path_exp}/{name}{suffix}"


def norm_suffix(suffix):
    """'Rlow' or '_Rlow' -> '_Rlow'; None or '' -> ''."""
    suffix = (suffix or '').strip().lstrip('_')
    return f"_{suffix}" if suffix else ''


def runs_for_exp(exp):
    """Return the RUNS entries matching an experiment name or a counter id.

    Accepts an experiment name (historical, ssp370, ssp126, ssp585,
    ssp534-over, ctrl, ocx), a CORE counter id (C001..C011) or an ESM
    counter id (E001..E012), case-insensitive. An experiment name returns
    the matching runs of both sets (e.g. historical -> CORE and ESM).
    """
    key = exp.lower()
    if key[0] in ['c', 'e'] and key[1:].isdigit():
        if key[0] == 'c':
            set_runs = [r for r in RUNS if r[0] == 'CORE']
            valid = 'C001..C011'
        else:
            set_runs = [r for r in RUNS if r[0] == 'ESM']
            valid = 'E001..E012'
        idx = int(key[1:]) - 1
        if 0 <= idx < len(set_runs):
            return [set_runs[idx]]
        sys.exit(f'Error: unknown counter {exp} (valid: {valid})')
    runs = [r for r in RUNS if r[1] == exp]
    if not runs:
        sys.exit(f'Error: unknown experiment {exp} '
                 '(valid: historical, ssp370, ssp126, ssp585, ssp534-over, '
                 'ctrl, ocx, or C001..C011, E001..E012)')
    return runs


def parse_start(start):
    """Parse a --start value such as P001 -> ('P', 1). Case-insensitive."""
    m = re.fullmatch(r'([pP])(\d+)', start.strip())
    if not m:
        sys.exit(f'Error: invalid --start {start} (expected P followed by a number, e.g. P001)')
    n = int(m.group(2))
    if n < 1:
        sys.exit(f'Error: invalid --start {start} (the number must be >= 1)')
    return m.group(1).upper(), n


def main():
    parser = argparse.ArgumentParser(description='Run ISMIP7 NORCE GrIS processing for all CORE and ESM experiments')
    parser.add_argument('--exp', nargs='+', default=None, metavar='EXP',
                        help='Only run these experiments: experiment names '
                             '(historical, ssp370, ssp126, ssp585, ssp534-over, ctrl, ocx) '
                             'and/or counter ids (C001..C011, E001..E012). '
                             'Default: all 23 runs (CORE and ESM)')
    parser.add_argument('--set', default=None, choices=['CORE', 'ESM'],
                        help='Only run this experiment set. Default: both')
    parser.add_argument('--res', default='4',
                        help='Grid resolution in km, used for the run directory names '
                             '(greenland_04km_v01, greenland_08km_v01) and file names. Default: 4')
    parser.add_argument('--path_exp', default=PATH_EXP, metavar='DIR',
                        help='Directory with the model run directories (the proj directory). '
                             'Default: PATH_EXP set at the top of this script')
    parser.add_argument('--dstPath', default=DST_PATH, metavar='DIR',
                        help='Base path for the output tree '
                             '({dstPath}/GrIS/NORCE/CISM/{CORE,ESM,PPE}/<counter>/). '
                             'Default: DST_PATH from config.py')
    parser.add_argument('--suffix', default='', metavar='Rlow',
                        help='Suffix of the run directory names, for the retreat runs: '
                             'R05, R95, Rhigh, Rlow, Rmed (historical_m01_r01_Rlow, OCX_Rlow, ...). '
                             'Default: none')
    parser.add_argument('--start', default=None, metavar='P001',
                        help='Number the selected runs consecutively from this PPE counter '
                             '(P001, P012, P023, ...) instead of C001..C011 / E001..E012. '
                             'Default: use the C/E counters')
    parser.add_argument('--ISM_member_id', default=None, metavar='m001',
                        help='ISM member id for the output file names, applied to all runs '
                             '(e.g. m002). Default: from CORE_MAP / ESM_MAP / OCX_ESM (m001)')
    parser.add_argument('--forcing_member_id', default=None, metavar='f001',
                        help='Forcing member id for the output file names, applied to all runs '
                             '(e.g. f003). Default: from CORE_MAP / ESM_MAP / OCX_ESM '
                             '(f001, or f002 for ESM m03..m07)')
    parser.add_argument('--dryrun', action='store_true',
                        help='Only print what would be run, without executing')
    parser.add_argument('--lim_from_imass', action='store_true',
                        help='Write lim from scalars.nc:imass instead of the '
                             'default Sum(lithk)*A*rhoi')
    args = parser.parse_args()

    global lim_from_imass
    lim_from_imass = args.lim_from_imass

    suffix = norm_suffix(args.suffix)

    runs = RUNS
    if args.exp is not None:
        runs = []
        for exp in args.exp:
            runs.extend(runs_for_exp(exp))

    if args.set is not None:
        runs = [r for r in runs if r[0] == args.set]

    # Remove duplicates and keep the order of RUNS, so the counters do not
    # depend on the order of the --exp arguments.
    runs = [r for r in RUNS if r in runs]

    # Counter id of every selected run: C001..C011 / E001..E012 (None: let
    # the processing scripts derive it) or, with --start, P-numbers counted
    # consecutively over the selected runs.
    if args.start is not None:
        prefix, first = parse_start(args.start)
        counters = [f"{prefix}{first + i:03d}" for i in range(len(runs))]
        next_start = f"{prefix}{first + len(runs):03d}"
    else:
        counters = [None] * len(runs)
        next_start = None

    results = []

    for (set_id, exp, ESM_num, RCM_num), counter in zip(runs, counters):
        rdir = run_dir(exp, ESM_num, RCM_num, args.path_exp, args.res, suffix)
        label = f"{set_id}_{exp}_{ESM_num or 'ocx'}_{RCM_num}"
        if counter:
            label = f"{counter} {label}"

        if not os.path.isdir(rdir):
            print(f"\n===== {label}: input directory missing, skipping =====")
            print(f"    {rdir}")
            results.append((label, 'SKIPPED (no input dir)'))
            continue

        if not os.path.isfile(f"{rdir}/output.nc"):
            print(f"\n===== {label}: output.nc missing, skipping =====")
            print(f"    {rdir}")
            results.append((label, 'SKIPPED (no output.nc)'))
            continue

        if exp == 'ocx':
            ESM_id, ISM_member_id, forcing_member_id = OCX_ESM
        elif ESM_num in SET_MAPS[set_id]:
            ESM_id, ISM_member_id, forcing_member_id = SET_MAPS[set_id][ESM_num]
        else:
            sys.exit(f'Error: unknown ESM_num {ESM_num} for the {set_id} set')

        # --ISM_member_id / --forcing_member_id replace the map values
        if args.ISM_member_id:
            ISM_member_id = args.ISM_member_id
        if args.forcing_member_id:
            forcing_member_id = args.forcing_member_id

        print(f"\n===== {label} =====")
        print(f"    {rdir}")

        status = 'OK'
        for script in SCRIPTS:
            cmd = [sys.executable, os.path.join(SCRIPT_DIR, script),
                   '--set_id', set_id,
                   '--ESM_id', ESM_id, '--ISM_member_id', ISM_member_id,
                   '--forcing_member_id', forcing_member_id, '--exp', exp, '--ESM_num', ESM_num or 'm01', '--RCM_num', RCM_num,
                   '--path_exp', args.path_exp, '--run_dir', rdir]
            # Explicit counter (PPE), otherwise each script derives C/E
            if counter:
                cmd = cmd + ['--set_counter', counter]
            # Only the HgridFL script needs the suffix (previous run directory)
            if script == 'ISMIP7_variable_HgridFL_processing.py':
                cmd = cmd + ['--suffix', suffix]
            if args.dstPath:
                cmd = cmd + ['--dstPath', args.dstPath]
            if lim_from_imass and script == 'ISMIP7_scalar_processing.py':
                cmd = cmd + ['--lim_from_imass']
            if args.dryrun:
                print('    [dryrun]', ' '.join(cmd))
                continue

            print(f"    running {script} ...")
            proc = subprocess.run(cmd)
            if proc.returncode != 0:
                print(f"    ERROR: {script} failed with return code {proc.returncode}")
                status = f'FAILED ({script})'
                break

        if not args.dryrun:
            results.append((label, status))

    if args.dryrun and next_start:
        print(f"\n[dryrun] Next free counter: {next_start}  (use --start {next_start})")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    if not args.dryrun:
        print('\n===== Summary =====')
        for label, status in results:
            print(f"  {label:30s}  {status}")
        n_fail = sum(1 for _, s in results if s.startswith('FAILED'))
        if next_start:
            print(f"\nNext free counter: {next_start}  (use --start {next_start})")
        print(f"\nFinished at {datetime.now():%Y-%m-%d %H:%M:%S}: "
              f"{len(results)} runs, {n_fail} failed")


if __name__ == '__main__':
    main()
