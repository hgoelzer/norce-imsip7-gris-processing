#!/bin/bash
# Rebuild specific PPE counters from a manifest, one at a time.
#
# Writes straight into the target tree but retries each script: the datalake
# FUSE mount intermittently raises "NetCDF: HDF error". Cases are rebuilt one
# at a time (never in parallel), and the case directory is wiped first so a
# partial file cannot be appended to.
#
# manifest lines: <counter> <set> <exp> <ESM_num> <RCM_num> <ESM_id> <forcing> <tree>
#   set is CORE or ESM (already resolved -- one counter, one case)
#
# usage: rebuild_manifest.sh <manifest> <ppepy> <repo> <proj_root> <dstPath>
set -u
MAN=$1
PY=$2
REPO=$3
B=$4
D=$5
NTRY=${NTRY:-4}

cd "$REPO" || exit 1
while read -r CNT SET EXP ES RCM ESMID FID TREE; do
    ESNUM=$ES; [ "$ESNUM" = "None" ] && ESNUM=m01
    OUT="$D/GrIS/NORCE/CISM/PPE/$CNT"
    echo "===== $CNT $SET $EXP $ESNUM ($TREE) ====="
    rm -rf "$OUT"
    ok=1
    for s in ISMIP7_variable_HgridST_processing.py \
             ISMIP7_variable_HgridFL_processing.py \
             ISMIP7_scalar_processing.py \
             ISMIP7_variable_VelogridST_processing.py; do
        n=1
        while :; do
            if "$PY" "$s" --set_id "$SET" --ESM_id "$ESMID" \
                --ISM_member_id m002 --forcing_member_id "$FID" \
                --exp "$EXP" --ESM_num "$ESNUM" --RCM_num "$RCM" \
                --path_exp "$B/$TREE" --set_counter "$CNT" --dstPath "$D"; then
                break
            fi
            n=$((n + 1))
            if [ "$n" -gt "$NTRY" ]; then
                echo "  FAILED $s after $NTRY tries"; ok=0; break
            fi
            echo "  retry $s ($n/$NTRY)"
            sleep 5
        done
        [ "$ok" -eq 1 ] || break
    done
    if [ "$ok" -eq 1 ]; then
        echo "  OK $CNT ($(ls "$OUT" | wc -l) files)"
    else
        exit 1
    fi
done < "$MAN"
echo "done"