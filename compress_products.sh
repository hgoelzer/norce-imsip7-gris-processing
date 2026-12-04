#!/bin/bash
# Compress the delivered products in place: CORE + ESM + PPE.
#
# Each .nc is rewritten by compress_nc.py (nccopy -d <level> into a temp
# file next to it, validated as NetCDF, then atomically replaced). Values,
# packing attributes and variable layout are unchanged; only the byte
# layout and the file size change. Already-compressed files are skipped,
# so reruns are no-ops and the job is resumable.
#
# usage: compress_products.sh <py> <dst> [mode] [jobs]
#   <py>    python from the `nc` env (netCDF4 + nccopy on PATH)
#   <dst>   product root, i.e. .../ISMIP7-processing/GrIS_full
#   mode    dry | real                              (default: dry)
#   jobs    parallel nccopy workers                (default: 8)
#
# Output: <dst>/logs/compress_dryrun.log (dry) or compress_products.log
# (real), with du before/after. compress_products.done is written only
# after a real run with rc=0.
#
# run detached: setsid nohup bash compress_products.sh ... > out 2>&1 &
set -u

PY=${1:?usage: compress_products.sh <py> <dst> [dry|real] [jobs]}
DST=${2:?usage: compress_products.sh <py> <dst> [dry|real] [jobs]}
MODE=${3:-dry}
JOBS=${4:-8}

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
TOOL=$REPO/compress_nc.py
CISM=$DST/GrIS/NORCE/CISM
LOGDIR=$DST/logs
[ -d "$CISM" ] || { echo "ERROR: no product tree at $CISM"; exit 1; }
mkdir -p "$LOGDIR"

case $MODE in
    dry)  LOG=$LOGDIR/compress_dryrun.log;  FLAGS=(--dry-run) ;;
    real) LOG=$LOGDIR/compress_products.log; FLAGS=() ;;
    *)    echo "ERROR: mode must be dry or real, got '$MODE'"; exit 1 ;;
esac

# One log per run keeps the ERRORS/SKIPPED tallies meaningful; the previous
# run is kept beside it and never summarised.
if [ -f "$LOG" ]; then mv -f "$LOG" "$LOG.prev"; fi

# nccopy sits next to the interpreter in the `nc` env.
PATH=$(dirname "$PY"):$PATH
export PATH
command -v nccopy > /dev/null || {
    echo "ERROR: nccopy not on PATH ($PATH)"; exit 1; }

{
    echo "START $(date -Is) mode=$MODE jobs=$JOBS level=4"
    echo "PY=$PY"; echo "nccopy=$(command -v nccopy)"; echo "TOOL=$TOOL"
    echo "--- du BEFORE ---"
    du -sh "$CISM"/CORE "$CISM"/ESM "$CISM"/PPE
} >> "$LOG" 2>&1

if [ "$MODE" = real ]; then rm -f "$LOGDIR/compress_products.done"; fi

"$PY" "$TOOL" -r -j "$JOBS" -l 4 "${FLAGS[@]}" \
    "$CISM"/CORE "$CISM"/ESM "$CISM"/PPE >> "$LOG" 2>&1
rc=$?

{
    echo "--- du AFTER ---"
    du -sh "$CISM"/CORE "$CISM"/ESM "$CISM"/PPE
    # The tool prints "[i/n] ERROR: ..." on its own line and exits 0, so the
    # exit code alone cannot be trusted: count the lines.
    echo "ERRORS=$(grep -c ' ERROR: ' "$LOG")"
    echo "SKIPPED=$(grep -c ' SKIP: ' "$LOG")"
    echo "END $(date -Is) rc=$rc"
} >> "$LOG" 2>&1

errors=$(grep -c ' ERROR: ' "$LOG")
if [ "$errors" -gt 0 ]; then
    rc=1
    echo "FAILED: $errors file(s) errored, no done flag written" >&2
fi

if [ "$MODE" = real ] && [ "$rc" -eq 0 ]; then
    echo "COMPRESS_DONE $(date -Is)" > "$LOGDIR/compress_products.done"
fi
exit "$rc"
