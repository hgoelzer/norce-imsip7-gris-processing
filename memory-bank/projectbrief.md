# Project Brief — norce-ismip7-gris-processing

## What this is

Producer of the NORCE CISM GrIS ISMIP7 submission files: reads CISM run
directories and writes 248 ISMIP7-compliant case directories
(**CORE C001–C011, ESM E001–E012, PPE P001–P225**, 27 files each) under
`$DST/GrIS/NORCE/CISM/{CORE,ESM,PPE}/<counter>/`.

Upstream: `git@github.com:hgoelzer/norce-imsip7-gris-processing.git`
(note the upstream `imsip7` typo — only the local clone directory is
corrected). GrIS counterpart of `norce-ismip7-ais-processing/`.

## Local clone state

`main` @ `ecd8d54` (2026-12-04), clean, pushed. Session commits:

| Commit | Effect |
|---|---|
| `cd1ce76` | add `compress_products.sh` + vendored `compress_nc.py` |
| `8c3161b` | count ` ERROR: ` lines, rc=1 and no done flag on errors |
| `f6284d4` | PRODUCTION.md §11 result table + interrupt trap |
| `ecd8d54` | live `config.py`, archived `config_otf.py`, README refresh, delete `rewrite_libmassbfgr.sh` + `copilot-instructions.md`, add `run_retreat_rebuild.sh` |

## NIRD copy (the one that produced the data)

`/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/norce-ismip7-gris-processing`
— branch `hgoelzer/esm-ppe` @ `4366a08` **with uncommitted work**
(`build_manifest.py`, `rebuild_manifest.sh`, `PRODUCTION.md`, `retreat.list`,
`compress_nc.py`, `compress_products.sh`, `run_retreat_rebuild.sh`,
`config_otf.py`). It is *not* a checkout of `main`; ship files with `tee`,
never `git pull` into it.

## Environment / paths

```
PY   = /nird/datapeak/NS11016K/miniforge3_26/envs/nc/bin/python   (netCDF4, numpy, scipy)
DST  = /nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/GrIS_full
CHECKER = /nird/datapeak/NS11016K/miniforge3_26/envs/isschecker (isschecker 0.5.1)
```

Input trees (read-only, all under `/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/`):
mali `norce-ismip7-gris-ensemble-{04,08}km/…/proj_otf{4.20,6.40,3.20}` for
CORE/ESM/P001–P115; heig `norce-ismip7-gris-ensemble-{04,08}km_retreat/…/proj`
for the retreat PPE groups.

## Layout

| File | Role |
|---|---|
| `config.py` | live `PATH_EXP`, `DST_PATH`, metadata (`ISM_ID`, contacts) |
| `config_otf.py` | archived pre-`GrIS_full` config (old-driver input) |
| `ISMIP7_scalar_processing.py` | 10 scalars from `scalars.nc` |
| `ISMIP7_variable_HgridST_processing.py` | lithk/orog/base/topg/sft* on x1/y1 |
| `ISMIP7_variable_HgridFL_processing.py` | acabf/libmassbf*/dlithkdt/licalvf/lifmassbf/ligroundf |
| `ISMIP7_variable_VelogridST_processing.py` | xvelmean/yvelmean/strbasemag, x0→x1 |
| `run_all_CORE-ESM.py` | wrapper (`--set`, `--exp`, `--start`, `--res`, `--suffix`, `--path_exp`, `--dstPath`, `--dryrun`) |
| `CORE.csv`, `ESM.csv` | experiment tables |
| `ppe_commands.sh` | the 15 PPE groups |
| `build_manifest.py`, `rebuild_manifest.sh` | named-counter rebuild manifests |
| `run_retreat_rebuild.sh` | rebuild P116–P225, wipe-first + retries |
| `verify_masscons.py`, `sweep_masscons.py` | mass conservation |
| `consistency.py` | scalar vs 2D, 5 tendency pairs |
| `verify_base_topg.py` | offline base/topg/orog checks |
| `compress_nc.py`, `compress_products.sh` | in-place deflate |
| `PRODUCTION.md` | the scripts and commands behind the delivered submission |

## Invariants (do not break)

Masks from `output_mask.nc` only (`f_flotation` is not a fraction); no
floating ice on GrIS so `libmassbffl` is fill; packed variables rely on
netCDF4 auto-scaling (`scale_factor`) — never `set_auto_scale(False)`;
`time_bnds` naming; fluxes integrated over 365-day years (31536000 s);
`libmassbfgr` must **not** be masked by `f_ground`; tendencies come from
`total_*_flux_tavg`, not end-of-year snapshots.
