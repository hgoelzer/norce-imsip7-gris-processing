# Active Context — norce-ismip7-gris-processing

State as of 2026-12-04. History lives in `progress.md`; the delivered-data
record also exists in the workspace `CISM_GrIS_ISMIP7_cln/memory-bank/`.

## Current state

- Repo `main` @ **`ecd8d54`**, clean, pushed to `origin`.
- All 248 products delivered and **compressed** in
  `$DST/GrIS/NORCE/CISM`: **519.9 GB → 107.9 GB (79.2%)**, 6696 files.
- Mass conservation: **248/248** (138 non-retreat cases from
  `logs/sweep_full.log`; retreat P116–P225 re-verified 110/110 after the
  `otf00` rebuild in `GrIS_full/logs/sweep_retreat_*.log`).
- Consistency: post-rebuild 225-case run → **0 cases above 1e-5**
  (`tendacabf` max_rel 6.65e-06); the old 248-case run's single flag, P119,
  is a float32 artifact.
- Base/topg/orog: **0 violations** (`verify_base_topg.py`).

## Compression (delivered, verified)

`compress_products.sh <py> <dst> [dry|real] [jobs]` drives the vendored
`compress_nc.py`: recursive, 8 parallel `nccopy -d 4`, temp file in the
same directory, NetCDF validation, atomic replace, skips zlib files.

| | before | after |
|---|---|---|
| CORE | 41 GB | 8.3 GB |
| ESM | 26 GB | 5.4 GB |
| PPE | 431 GB | 90 GB |

1 h 49 m at `-j 8`. A second pass skipped all 6696 files. Logs:
`GrIS_full/logs/compress_{dryrun,products}.log` (`<log>.prev` keeps the
previous run).

**Trap (fixed, keep in mind):** the tool exits 0 on per-file errors and
reports any worker exception as `ERROR: nccopy failed`. Nine such lines in
pass 1 were a `KeyboardInterrupt` — the interrupted temp files were valid
and already in place. The driver now counts ` ERROR: ` lines, forces
`rc=1` and withholds the done flag. Verify size on disk before believing a
failure line.

## Doc / config decisions (2026-12-04, `ecd8d54`)

- `config.py` carries the paths the delivered data came from (mali
  `proj_otf4.20`, `…/GrIS_full`); the old values are preserved verbatim in
  `config_otf.py`.
- Removed `rewrite_libmassbfgr.sh` (one-shot fix, now inside the
  processors) and `copilot-instructions.md` (CORE-only era, contradicted
  README).

## Open items

1. Re-run of the post-compression mass sweep over all 6696 files has not
   been done; evidence is 3 sampled cases (`CORE/C001`, `PPE/P116`,
   `PPE/P171`, all CONSERVED) plus the pre-compression 248/248. The user
   accepted this.
2. Preliminary submission trees predating the mass-conserving set, owned
   by `mali`: `/nird/datalake/NS5011K/ISMIP/ISMIP7/GrIS/ISMIP7_output/
   ISMIP7_submissions/` (586 G: `GrIS/`, `GrIS_trial_submission/`,
   `compliance_checker/`, `README/`). Listing only; untouched by anything
   here.
3. On Betzy, `<run>/compressed/` directories (~327 G 4 km, ~100 G 8 km)
   are still to be deleted once the NIRD payload is confirmed.
4. NIRD repo copy is not on `main` (see `projectbrief.md`); a proper
   checkout there is undecided.
5. `~/.agents/AGENTS.md` on NIRD (login-node rules, no detachment, ask
   before reading `/nird/*`) must be read first in any NIRD session.
