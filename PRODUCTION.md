# Producing the NORCE-CISM GrIS ISMIP7 submission

Scripts and commands that produced the 248 mass-conserving products
(CORE C001–C011, ESM E001–E012, PPE P001–P225) under
`$DST/GrIS/NORCE/CISM/{CORE,ESM,PPE}/<counter>/`.

Environment — the `nc` conda env has netCDF4 + numpy + scipy; the
`ismip7-scalars` env lacks scipy and cannot run VelogridST:

```bash
PY=/nird/datapeak/NS11016K/miniforge3_26/envs/nc/bin/python
REPO=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/norce-ismip7-gris-processing
DST=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing/GrIS_full
M4=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow
M8=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-08km/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow
R4=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj
R8=/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj
```

## 1. Code

```bash
cd /nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/ISMIP7-processing
git clone <repo> norce-ismip7-gris-processing
cd norce-ismip7-gris-processing
git checkout hgoelzer/esm-ppe
```

Without GitHub credentials on NIRD, ship a bundle and fetch from it:

```bash
git fetch ../esm-ppe.bundle hgoelzer/esm-ppe:refs/tmp/x -f
git reset --hard refs/tmp/x
```

## 2. Smoke test one case

```bash
$PY run_all_CORE-ESM.py --set CORE --exp C001 \
    --path_exp $M4/proj_otf4.20 --dstPath $DST
$PY verify_masscons.py $DST/GrIS/NORCE/CISM/CORE/C001
# expect: VERDICT: CONSERVED (interior years)
```

## 3. CORE and ESM (23 cases), 4 km, `proj_otf4.20`

```bash
$PY run_all_CORE-ESM.py --set CORE --path_exp $M4/proj_otf4.20 --dstPath $DST
$PY run_all_CORE-ESM.py --set ESM  --path_exp $M4/proj_otf4.20 --dstPath $DST
```

Two copies can run in parallel (separate output trees, READONLY input).


## 4. PPE groups, 4 km: P001–P046

```bash
$PY run_all_CORE-ESM.py --res 4 --start P001 --ISM_member_id m001 \
    --forcing_member_id f003 --path_exp $M4/proj_otf6.40 --dstPath $DST
$PY run_all_CORE-ESM.py --res 4 --start P024 --ISM_member_id m001 \
    --forcing_member_id f004 --path_exp $M4/proj_otf3.20 --dstPath $DST
```

## 5. PPE groups, 8 km: P047–P115

```bash
$PY run_all_CORE-ESM.py --set CORE --res 8 --start P047 \
    --ISM_member_id m002 --path_exp $M8/proj_otf4.20 --dstPath $DST
$PY run_all_CORE-ESM.py --set ESM  --res 8 --start P058 \
    --ISM_member_id m002 --path_exp $M8/proj_otf4.20 --dstPath $DST
$PY run_all_CORE-ESM.py --res 8 --start P070 --ISM_member_id m002 \
    --forcing_member_id f003 --path_exp $M8/proj_otf6.40 --dstPath $DST
$PY run_all_CORE-ESM.py --res 8 --start P093 --ISM_member_id m002 \
    --forcing_member_id f004 --path_exp $M8/proj_otf3.20 --dstPath $DST
```

## 6. PPE retreat groups: P116–P225

`--suffix` selects the retreat run set (`Rlow`, `Rmed`, `Rhigh`, `R05`, `R95`).

```bash
# 4 km (04km_retreat tree)
for g in "P116 Rlow f005" "P127 Rmed f006" "P138 Rhigh f007" \
         "P149 R05 f008"  "P160 R95 f009"; do
    set -- $g
    $PY run_all_CORE-ESM.py --set CORE --res 4 --start $1 \
        --ISM_member_id m001 --forcing_member_id $3 \
        --path_exp $R4 --suffix $2 --dstPath $DST
done

# 8 km (08km_retreat tree)
for g in "P171 Rlow f005" "P182 Rmed f006" "P193 Rhigh f007" \
         "P204 R05 f008"  "P215 R95 f009"; do
    set -- $g
    $PY run_all_CORE-ESM.py --set CORE --res 8 --start $1 \
        --ISM_member_id m002 --forcing_member_id $3 \
        --path_exp $R8 --suffix $2 --dstPath $DST
done
```

`ppe_commands.sh` holds the same 15 groups as copy-paste lines — keep the two
in step. CORE/ESM use the `C`/`E` counters; PPE uses `--start`.

## 7. Verify the whole ensemble

Two independent checks — run both:

```bash
# (a) mass conservation: do the flux terms explain Delta lim / Delta lithk?
$PY sweep_masscons.py $DST/GrIS/NORCE/CISM
# resolution is detected per case (nx 421 -> 4 km, 211 -> 8 km)
# expected: 248/248 cases conserved (interior years)

# (b) scalar/2D consistency: is each tendency the integral of its 2D field?
$PY consistency.py $DST/GrIS/NORCE/CISM
# expected: all five pairs <= ~1e-7 (float32), no case above 1e-5
```

(a) alone is not sufficient: a case can conserve mass while its scalar and 2D
terms disagree, if the disagreement is small next to the 1 Gt/yr tolerance.
`libmassbfgr` was exactly that kind of defect.

## 8. Rebuilding individual cases

`rebuild_manifest.sh` rebuilds named counters serially and retries each script
(the datalake mount raises transient `NetCDF: HDF error`). Manifest lines:

```
<counter> <tree> <set> <exp> <ESM_num> <RCM_num> <ESM_id> <forcing> <ISM_member> <res> <suffix>
```

`ISM_member` is `m001` for the 4 km retreat groups (P116–P170) and `m002` for
the 8 km ones (P171–P225); it is read per line, never hardcoded.

Counters must be derived from the wrapper's `RUNS` order, never hand-picked —
`--start` numbers only the *selected* runs, so a wrong base silently writes a
run into the wrong counter.

```bash
./rebuild_manifest.sh fix.list $PY $REPO $M8 $DST
```

## 9. Known operational hazards

1. **`NetCDF: HDF error`.** The `/nird/datalake` FUSE mount intermittently
   fails on `Dataset.close()` when writing case files, mostly under parallel
   write load. The same code and inputs succeed on `/nird/datapeak`. Run the
   streams serially, or build on datapeak and copy the case directory in.
2. **Counter drift.** Verify after any rebuild that the case directory holds
   exactly 27 files for one run tag.
3. **`filePrev`.** HgridFL reads the previous run (historical: its own
   `restart_in.nc`; projections: historical `output.nc`). `--path_exp` must
   point at the proj directory (e.g. `$M4/proj_otf4.20`), not the tree root.
4. **Missing scipy.** VelogridST fails in `ismip7-scalars`; use `nc`.
5. **Masking flux fields.** Do not mask `libmassbfgr` or `acabf` by
   `f_ground`/`ice_mask`: thin ice below the 1 m `ice_limit` still carries
   applied melt and SMB that the scalars include, and masking it breaks the
   budget (see README § Mass conservation).

## 10. Delivered state (2026-11-30)

| | |
|---|---|
| case directories | CORE 11 + ESM 12 + PPE 225 = **248** |
| files per case | 27 |
| size | 496 GB |
| sweep (a) | **248/248 conserved**, interior \|residual\| 0.000–0.023 Gt/yr |
| consistency (b) | **247/248 clean** (5 pairs, max 2.5e-7); P119
  `tendacabf` 3.8e-5 on one year accepted (float32) |
| base/topg/orog | **0 violations** (`verify_base_topg.py`) |
| branch / HEAD | `hgoelzer/esm-ppe` @ `5981d4d` |

The last written slice of each run is a single-step window (upstream cumulator
boundary effect); its residual is reported but excluded from the verdict, and
the submission periods are unchanged.

Logs for all three checks: `$DST/logs/{sweep_full,consistency_full,
base_topg}.log`; probe scripts archived at `$DST/archive/probes_20261130/`.

## 11. Compressing the delivered products

The processors write every variable raw (`filters() {zlib: False,
complevel: 0}`), so the 248 case directories use ~496 GB. Deflate at
level 4 keeps the values and the packing attributes and cuts the tree to
roughly a third.

`compress_products.sh` drives `compress_nc.py` (both in this repo) over
**CORE + ESM + PPE**. Each file is rewritten through a temp file in the
same directory, validated as NetCDF, then atomically replaced, so a
failed or interrupted file never leaves a truncated product behind.
Files that already carry zlib are skipped: reruns are no-ops.

The preliminary `C001`/`C007` submission tree is **not** in scope, and
`$DST/GrIS_full` holds no symlinks or hardlinks, so the in-place rewrite
cannot reach delivered submission files.

```bash
# dry run first: enumerates the files, touches nothing
bash compress_products.sh $PY $DST dry 8

# real run, detached (login sessions drop)
setsid nohup bash compress_products.sh $PY $DST real 8 \
    > $DST/logs/compress_products.out 2>&1 < /dev/null &

# completion: $DST/logs/compress_products.done, log .../compress_products.log
```

Log: `du` before/after, the per-file `OK:` / `SKIP:` / `ERROR:` lines,
the tool's SUMMARY block, and `ERRORS=` / `SKIPPED=` / `END rc=`.

Verification gate after a real run:

```bash
grep -c '^\[[0-9]*/[0-9]*\] ERROR' $DST/logs/compress_products.log   # 0
bash compress_products.sh $PY $DST dry 8    # every file: SKIP already compressed
$PY verify_masscons.py $DST/GrIS/NORCE/CISM/CORE/C001               # CONSERVED
$PY verify_masscons.py $DST/GrIS/NORCE/CISM/PPE/P116 --res 4        # 4 km
$PY verify_masscons.py $DST/GrIS/NORCE/CISM/PPE/P171 --res 8        # 8 km
```

Operational notes: run it detached on the NIRD login node (sessions
drop); `nccopy` comes from the `nc` env's `bin/`, which the driver puts on
`PATH`; the datalake FUSE mount raises transient `NetCDF: HDF error`
(§9 item 1) — the file stops at the temp stage and keeps its original,
so rerun the job to pick it up.

Do not interrupt a run: `compress_nc.py` reports an interrupted worker as
`ERROR: nccopy failed for …` followed by a `KeyboardInterrupt`
traceback, even though the temp file it had already written is valid and
in place. Verify the size on disk before treating such a line as a lost
file, then rerun — completed files are skipped.

Measured 2026-12-04 on the 248 delivered cases (6696 NetCDF files):

| | before | after | saved |
|---|---|---|---|
| CORE | 41 GB | 8.3 GB | 80% |
| ESM | 26 GB | 5.4 GB | 79% |
| PPE | 431 GB | 90 GB | 79% |
| **total** | **519.9 GB** | **107.9 GB** | **79.2%** |

1 h 50 m wall at `-j 8`; the second pass skipped all 6696 files as already
compressed. `verify_masscons.py` on `CORE/C001`, `PPE/P116` (4 km) and
`PPE/P171` (8 km) reports `VERDICT: CONSERVED` after compression.
