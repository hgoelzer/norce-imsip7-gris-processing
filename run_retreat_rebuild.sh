#!/bin/bash
# Rebuild the 110 retreat PPE products (P116-P225) from the new otf00 runs.
# Serial, wipe-first per case, retries on NetCDF: HDF error (rebuild_manifest).
#
# usage: run_retreat_rebuild.sh <repo> <py> <dst> <manifest>
set -u
REPO=$1
PY=$2
DST=$3
MAN=$4

BM=/nird/datalake/NS8002K/heig/ISMIP7-NORCE/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf00_pow/proj
B4=/nird/datalake/NS8002K/heig/ISMIP7-NORCE/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf00_pow/proj

LOG=$DST/logs/retreat_rebuild.log
mkdir -p "$DST/logs"
echo "START $(date -Is)" > "$LOG"

B4="$B4" BR="$BM" bash "$REPO/rebuild_manifest.sh" \
    "$MAN" "$PY" "$REPO" "$BM" "$DST" >> "$LOG" 2>&1
rc=$?

{
    echo "END $(date -Is) rc=$rc"
    ok=0; bad=0
    for c in $(awk '{print $1}' "$MAN"); do
        n=$(ls "$DST/GrIS/NORCE/CISM/PPE/$c" 2>/dev/null | wc -l)
        if [ "$n" -eq 27 ]; then ok=$((ok + 1)); else
            bad=$((bad + 1)); echo "BAD $c files=$n"
        fi
    done
    echo "cases_ok=$ok cases_bad=$bad"
} >> "$LOG"

echo "$rc" > "$DST/logs/retreat_rebuild.rc"
echo "REBUILD_DONE" > "$DST/logs/retreat_rebuild.done"
