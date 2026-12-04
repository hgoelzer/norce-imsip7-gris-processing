# NORCE ISMIP7 GrIS Processing

Post-processing of the NORCE CISM GrIS (Greenland) runs into ISMIP7-compliant
NetCDF output — CORE (C001–C011), ESM (E001–E012) and PPE (P001–P225),
248 products — validated with the ISM_SimulationChecker (`isschecker`).

**`PRODUCTION.md`** lists the exact scripts and commands that produced the
delivered 248-case, mass-conserving submission. It is mirrored on NIRD at
`/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/`.

This repo is the Greenland (GrIS) counterpart of `norce-ismip7-ais-processing/`
and follows the same structure, naming conventions and directory layout.

## Environment setup

The processing scripts need a python environment with **netCDF4**, **numpy**
and **scipy** (no matplotlib). Any conda installation works, e.g.:

```bash
conda create -n ismip7 -c conda-forge python=3.11 netcdf4 numpy scipy
conda activate ismip7
```

All commands below assume this environment is activated, so that plain
`python` resolves to it. The compliance checker (`isschecker`) uses its own
separate environment and is not affected.

## Model / input

- Model: CISM 2.0.5 (old driver), 4 km and 8 km grids, `ism_id = CISM`
- Input trees (READONLY), all under
  `/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/`:
  - `mali/cism_storage/norce-ismip7-gris-ensemble-{04,08}km/.../proj_otf{4.20,6.40,3.20}`
    — CORE, ESM and the first five PPE groups
  - `heig/norce-ismip7-gris-ensemble-{04,08}km_retreat/.../proj`
    — the retreat PPE groups (`--suffix R05/R95/Rhigh/Rlow/Rmed`)
- Run directories:
  - `historical_{m01_r01,m02_r02,m03..m07_r03}` (1950–2014)
  - `greenland_{04,08}km_v01_{m}_{r}_{f26,f34,f70,f85}`
    (f26 = ssp126, f34 = ssp534-over, f70 = ssp370 [to 2100], f85 = ssp585)
  - `ctrl-proj_{m01_r01,m02_r02}` (2015–2300)
  - `OCX` (1960–2025)
- ESM mapping: m01 = CESM2-WACCM, m02 = MRI-ESM2-0, m03 = ACCESS-CM2,
  m04 = CanESM5, m05 = GFDL-ESM4, m06 = IPSL-CM6A-LR, m07 = MPI-ESM1-2-HR;
  OCX has no ESM → `ERA5`
- ISM member id: `m001` for all CORE/ESM runs (SDBN and GEMB-SDBN1 are one
  downscaling process), `m002` for the 8 km PPE members
- Grid: 421×721 @ 4 km, 211×361 @ 8 km (x1/y1 thickness, x0/y0 velocity),
  crs epsg:3413

## CORE experiment mapping

Experiment names (`--exp`) are the data-request names used in the output
file names; the input run directories are resolved via `run_dir_map`
(e.g. `ctrl` → `ctrl-proj_m01_r01`, `ssp126` → `greenland_04km_v01_..._f26`).

| counter | experiment | input dir | years |
|---------|-----------|-----------|-------|
| C001 | historical | historical_m01_r01 | 1950–2014 |
| C002 | historical | historical_m02_r02 | 1950–2014 |
| C003 | ssp370 | greenland_04km_v01_m01_r01_f70 | 2015–2100 |
| C004 | ssp370 | greenland_04km_v01_m02_r02_f70 | 2015–2100 |
| C005 | ssp126 | greenland_04km_v01_m01_r01_f26 | 2015–2300 |
| C006 | ssp126 | greenland_04km_v01_m02_r02_f26 | 2015–2300 |
| C007 | ssp585 | greenland_04km_v01_m01_r01_f85 | 2015–2300 |
| C008 | ssp585 | greenland_04km_v01_m02_r02_f85 | 2015–2300 |
| C009 | ctrl | ctrl-proj_m01_r01 | 2015–2300 |
| C010 | ctrl | ctrl-proj_m02_r02 | 2015–2300 |
| C011 | ocx | OCX | 1960–2025 |

ESM runs E001–E012 use the same trees (E001/E002 = `ssp534-over` f34 for
m01/m02; E003/E004... = historical/ssp370 pairs for m03..m07). PPE groups
P001–P225 are listed in `ppe_commands.sh`.

## Layout

- 4 processing scripts (module-level, no `main()`; argparse with defaults
  imported from `config.py`):
  - `ISMIP7_scalar_processing.py` — scalar time series (10 variables) from `scalars.nc`
  - `ISMIP7_variable_HgridST_processing.py` — state variables on x1/y1 grid
    (lithk, orog, base, topg, sftgif/sftgrf/sftflf)
  - `ISMIP7_variable_HgridFL_processing.py` — flux variables on x1/y1 grid
    (acabf, libmassbfgr, libmassbffl, dlithkdt, licalvf, lifmassbf, ligroundf;
    libmassbffl is all zeros — required variable, but GrIS has no floating ice)
  - `ISMIP7_variable_VelogridST_processing.py` — velocity variables interpolated
    from x0/y0 to x1/y1 (xvelmean, yvelmean, strbasemag)
- `run_all_CORE-ESM.py` — wrapper over all 4 scripts for CORE (C001–C011),
  ESM (E001–E012) and PPE (P001–P225) runs (`--set`, `--exp`, `--start`,
  `--res`, `--suffix`, `--path_exp`, `--dstPath`, `--dryrun`)
- `config.py` — live configuration (`PATH_EXP`, `DST_PATH`, metadata, `ISM_ID`).
  **Edit this, not the scripts**, to change paths. `config_otf.py` is the
  archived pre-`GrIS_full` variant (old-driver input tree) kept for
  reproducibility of the OTF-era runs.
- `CORE.csv` / `ESM.csv` — experiment tables: counter_id, experiment_id
  (lowercase: `ctrl`), start/end year, ESM_id
- `ppe_commands.sh` — the 15 PPE groups (input tree, `--start`, member ids)
- `build_manifest.py` / `rebuild_manifest.sh` — derive and apply named-counter
  rebuild manifests (PRODUCTION.md §8)
- `run_retreat_rebuild.sh` — rebuild the 110 retreat PPE products, wipe-first,
  with retries (PRODUCTION.md §6)
- `verify_masscons.py` / `sweep_masscons.py` — mass-conservation checks
- `consistency.py` — scalar-vs-2D consistency, 5 tendency pairs
- `verify_base_topg.py` — offline replication of the isschecker base/topg/orog
  consistency tests
- `compress_nc.py` / `compress_products.sh` — in-place deflate of the products
  (PRODUCTION.md §11)
- Output: `../GrIS/NORCE/{ISM_ID}/{CORE,ESM,PPE}/{counter}/` — 27 files per case

## Usage

```bash
# CORE + ESM (23 runs); two copies in parallel, one per set
python run_all_CORE-ESM.py --set CORE &
python run_all_CORE-ESM.py --set ESM &   # see ppe_commands.sh for the trees

# one case by counter id, or several
python run_all_CORE-ESM.py --exp C003 E004

# PPE: numbered consecutively from P001 (skips still consume a counter)
python run_all_CORE-ESM.py --set CORE --res 4 --start P116 --ISM_member_id m001 \
    --forcing_member_id f005 --path_exp <...>_04km_retreat/.../proj --suffix Rlow

# dry run
python run_all_CORE-ESM.py --dryrun

# mass conservation of a produced tree (resolution auto-detected)
python sweep_masscons.py <dstPath>/GrIS/NORCE/CISM

# offline consistency verification
python verify_base_topg.py [CORE_dir]   # default: the delivered tree
```

## Mass conservation (`hgoelzer/masscon-fix`)

The tendencies are built to make the flux terms fully explain the mass change
(interior years close to float32 precision; see `verify_masscons.py`):

1. **Annual-mean scalars.** `tendacabf`/`tendlibmassbfgr`/`tendlicalvf`/
   `tendligroundf` come from `total_*_flux_tavg`, not the instantaneous
   end-of-year snapshots (up to ~236 Gt/yr error in collapse years).
2. **First-slice dilution.** Every `_tavg`-derived field has slice 0 scaled by
   `(nc0+1)/nc0` (`nc0` from `scalars.nc:tstep_count`), i.e. 7/6 at 4 km,
   3/2 at 8 km.
3. **Frontal melt split.** `lifmassbf = -rhoi*melt_rate_tavg/sPerY` and
   `licalvf = calving_flux_tavg + rhoi*melt_rate_tavg/sPerY` (clamped <= 0),
   so `licalvf + lifmassbf` is exactly the calving flux with no double count.
   The scalar `tendlifmassbf` is the integral of the same 2D field, and
   `tendlicalvf = total_calving_flux_tavg - tendlifmassbf`.
4. **2D `acabf`** is `sfc_mbal_flux_tavg` (applied SMB, kg m-2 s-1), not the
   `acab` snapshot.
5. **`lim` from the 2D thickness.** Default is
   `lim[t] = Sum(lithk[t]) * A * rhoi`, so the scalar mass is the same mass
   as the 2D state and the budget closes on all ice. `--lim_from_imass`
   restores the old `scalars.nc:imass`, which masks ice thinner than
   `ice_limit` (1 m) and leaves a thin-ice residual (~0.05 Gt/yr typical,
   40+ Gt/yr in collapse years). `limnsw` still comes from
   `imass_above_flotation` in both modes (`f_flotation` needs `topg`, so it
   cannot be integrated as a simple thickness difference).
6. **`libmassbfgr` is not masked by `f_ground`.** `f_ground =
   grounded_mask*ice_mask` is 0 for ice thinner than the 1 m `ice_limit`, but
   the model still applies basal melt there and `total_bmb_flux_tavg`
   includes it. Masking dropped real loss (~1.7e5 kg/s) and left a 1-5 Gt/yr
   residual in 15 cases; the field is now `basal_mbal_flux_tavg` unmasked, so
   `Sum(libmassbfgr)*A == tendlibmassbfgr` to float32.

Retreat-ensemble input dirs carry a `_Rmed`-style suffix; pass it with
`--suffix Rmed` to the wrapper or `--run_suffix _Rmed` to the individual
scripts.

The **last** written slice is a single-step mean (upstream cumulator boundary
effect) and is kept as requested (submission period unchanged); its residual
is reported by `verify_masscons.py` and is not part of the verdict.

Integration convention: CISM's fluxes are means over **365-day years**
(`31536000 s`). `verify_masscons.py` integrates with that, not with the
calendar width of `time_bnds` (which is 366 d in leap years and would inflate
the closure error by 366/365).

```bash
python verify_masscons.py <case_dir>            # resolution auto-detected
python verify_masscons.py <case_dir> --res 8    # or force 4 / 8
python sweep_masscons.py <dstPath>/GrIS/NORCE/CISM
python consistency.py <dstPath>/GrIS/NORCE/CISM # scalar vs 2D, 5 pairs
```

`consistency.py` compares `Sum(field)*A` against each tendency and reports the
max relative error per pair and the cases over `1e-5`. Cell area comes from
the grid (`(4|8 km)^2` = 16e6 / 1e6 m2), not from a hard-coded constant.

Delivered run (248 cases, `GrIS_full/GrIS/NORCE/CISM`, NIRD
`/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/`):

- 2026-11-30, CORE + ESM + P001–P115: mass **248/248 conserved**;
  consistency **247/248 clean** (max 2.5e-7); base/topg/orog **0 violations**.
  The single flag was P119 `tendacabf`, 3.8e-5 on one year: that year's `acabf`
  is a domain-wide ±1e-4 kg/s field cancelling to 182.3 kg/s, and float32
  storage leaves ~7 kg/s of noise. Accepted — a precision artifact, not a
  transform bug.
- 2026-12-04, retreat P116–P225 rebuilt from the new `otf00` runs
  (`cases_ok=110 cases_bad=0`): mass **110/110 conserved**, consistency
  **0/225 cases above 1e-5** (`tendacabf` max_rel now 6.65e-06).
- 2026-12-04, compression (PRODUCTION.md §11): **519.9 GB → 107.9 GB
  (79.2 %)**, 6696 files, lossless; a re-dry-run skips all 6696 as already
  compressed.

## GrIS-specific differences from the AIS processing

1. **Masks live in `output_mask.nc`** — the GrIS `output.nc` has no
   `ice_mask`/`f_ground_cell` (it has `f_flotation`, which is the flotation
   function, NOT a fraction — never use it). `output_mask.nc` contains
   time-dependent (time, y1, x1) masks: `ice_mask`, `grounded_mask`,
   `floating_mask`, `calving_front_mask`, `melt_front_mask`.
2. **No floating ice** — `floating_mask` is all zero (marine_margin=1 removes
   floating ice), so `libmassbffl` is written as 0 where floating ice exists
   and `_FillValue` elsewhere (required variable; the checker requires it
   defined only where there is floating ice, so the GrIS field is all fill);
   `sftflf`/`iareafl`/`tendlibmassbffl` are zero/fill.
3. **Packed variables** — output.nc variables carry `scale_factor` (thk/topg/
   lsurf/usurf ×2000, acab ×5, dthck_dt ×1/31536000); netCDF4 applies the
   scaling automatically on read. Never use `set_auto_scale(False)`.
4. **More fluxes available than AIS** — `output_tavg.nc` has `melt_rate_tavg`
   (frontal melt, m/yr → lifmassbf) and `gl_flux_tavg` (kg/m/s → ligroundf);
   `scalars.nc` has `total_gl_flux` (→ tendligroundf). `total_bmlt_float` and
   `total_latmelt_flux` are not available (tendlifmassbf = 0; all basal melt
   is under grounded ice).
5. **Velocity units** — `uvel_mean`/`vvel_mean` in `output_g0.nc` are
   meter/year (scale_factor 500), same as AIS (scale_factor 31536000) →
   `/sPerY` conversion to m/s applies as in AIS.
6. **crs** is `epsg:3413` (north polar stereographic, Greenland), not 3031.
