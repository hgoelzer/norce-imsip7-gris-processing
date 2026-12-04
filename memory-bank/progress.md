# Progress Log — norce-ismip7-gris-processing

Running record of what was done, when, and what is queued next. Newest last.
Current state lives in `activeContext.md`; this file is the history.

---

## 2026-11-30 — delivered submission (248 cases)

- CORE C001–C011 + ESM E001–E012 + PPE P001–P225 produced into
  `$DST/GrIS/NORCE/CISM`, 27 files per case, 496 GB raw.
- Mass sweep **248/248 conserved** (`logs/sweep_full.log`); consistency
  **247/248 clean** (`logs/consistency_full.log`, flag P119 `tendacabf`
  3.8e-5, float32 artifact); base/topg/orog **0 violations**.
- Physics fix behind it: tendencies from `total_*_flux_tavg`, first-slice
  dilution, frontal-melt split, 2D `acabf`, `lim` from 2D thickness,
  `libmassbfgr` unmasked (`hgoelzer/masscon-fix`).

## 2026-12-04 — retreat PPE rebuilt (P116–P225)

- Rebuilt the 110 retreat products from the new `otf00` runs:
  `run_retreat_rebuild.sh` → `cases_ok=110 cases_bad=0` (`rc=0`).
- Mass sweeps 55/55 and 55/55 CONSERVED; consistency over 225 cases
  → 0 cases above 1e-5 (`tendacabf` max_rel 6.65e-06).
- `rebuild_manifest.sh` reads `ISM_member` per manifest line (4 km groups
  are `m001`, 8 km are `m002`); `build_manifest.py` derives counters from
  the wrapper's `RUNS` order.

## 2026-12-04 — compression tooling added to the repo

- Products were raw (`zlib=False`). `compress_nc.py` vendored verbatim
  from `heig/Processing/` (md5 `1c0c80d3…`); new driver
  `compress_products.sh` (`<py> <dst> [dry|real] [jobs]`).
- Dry run: 6696 files, 0 already compressed, du 41/26/431 G, rc=0 in 3 m 52 s.

## 2026-12-04 — compression run and verification

- Real run: 6556 compressed, `du` **519.9 GB → 107.9 GB (79.2%)**,
  1 h 49 m at `-j 8`.
- False alarm: 9 `ERROR: nccopy failed` lines were a `KeyboardInterrupt`
  (run interrupted); the interrupted temp files were valid and in place
  (`C005/topg` 236 MB, `C006/lithk` 113 MB).
- Driver defects found and fixed (`8c3161b`): error regex never matched
  `[i/n] ERROR: `; `rc` came from the tool (0 on per-file errors); logs
  appended across runs. Now ` ERROR: ` is counted, `rc=1` and no done flag
  on error, and each run owns its log (`<log>.prev`).
- Gate: re-dry-run → 0 would compress, all 6696 skipped; `verify_masscons`
  CONSERVED on `CORE/C001`, `PPE/P116` (4 km), `PPE/P171` (8 km).
- Recorded in `PRODUCTION.md` §11 (`f6284d4`) and workspace runbook §10.4
  item 7 → DONE.

## 2026-12-04 — repo cleanup (`ecd8d54`)

- `config.py` → live paths (mali `proj_otf4.20` input,
  `…/ISMIP7-processing/GrIS_full` output); old values archived verbatim as
  `config_otf.py`.
- README: layout completed (manifest, rebuild, consistency, compression),
  suffix flag corrected (`--suffix` wrapper vs `--run_suffix` scripts), no
  "interpreter" claim, delivered-state section refreshed.
- Deleted `rewrite_libmassbfgr.sh` and `copilot-instructions.md`; added
  `run_retreat_rebuild.sh`; `.gitignore` reduced to `__pycache__/` + `*.log`.
- Validation: `import config, config_otf` resolves intended paths;
  `bash -n` clean; no dangling references; md5-identical copies shipped to
  the NIRD repo via `tee`, deletions done with `rm -v`.

## Queued next

1. Optional: full post-compression `sweep_masscons.py` over all 248 cases
   (the user accepted the 3-case sample plus pre-compression 248/248).
2. Betzy: delete `<run>/compressed/` (~327 G 4 km, ~100 G 8 km) once the
   NIRD payload is confirmed.
3. Decide whether the NIRD repo copy should become a checkout of `main`
   (currently `hgoelzer/esm-ppe` + uncommitted work).
