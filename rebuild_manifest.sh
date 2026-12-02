#!/bin/bash
# Rebuild specific PPE counters from a manifest, one at a time.
#
# Writes straight into the target tree but retries each script: the datalake
# FUSE mount intermittently raises "NetCDF: HDF error". Cases are rebuilt one
# at a time (never in parallel), and the case directory is wiped first so a
# partial file cannot be appended to.
#
# manifest lines: <counter> <tree> <set> <exp> <ESM_num> <RCM_num>
#                 <ESM_id> <forcing> <ISM_member> <res> <suffix>
#   tree is a proj_otf* name, or RET4/RET8 for the retreat trees
#   ISM_member is m001 or m002 (4 km retreat groups use m001, 8 km m002);
#   it must come from the manifest, never be hardcoded: the 4 km PPE
#   retreat groups P116-P170 carry m001, so a fixed m002 mislabels them.
#
# usage: rebuild_manifest.sh <manifest> <ppepy> <repo> <proj8km> <dstPath>
#        (retreat trees are found from BM by replacing the ensemble path)
set -u
MAN=$1
PY=$2
REPO=$3
BM=$4
D=$5
BR=${BR:-$(echo "$BM" | sed 's/norce-ismip7-gris-ensemble-08km/norce-ismip7-gris-ensemble-08km_retreat/')}
B4=${B4:-$(echo "$BM" | sed 's/08km/04km/g')}
R4=${R4:-$(echo "$BR" | sed 's/08km/04km/g')}
NTRY=${NTRY:-4}

cd "$REPO" || exit 1
while read -r CNT TREE SET EXP ES RCM ESMID FID ISMID RES SFX; do
    ESNUM=$ES; [ "$ESNUM" = "None" ] && ESNUM=m01
    [ -n "$ISMID" ] || ISMID=m002
    OUT="$D/GrIS/NORCE/CISM/PPE/$CNT"
    case "$TREE" in
        RET4) B="$R4"; PT="$B" ;;
        RET8) B="$BR"; PT="$B" ;;
        *)    if [ "$RES" = "08" ]; then B="$BM"; else B="$B4"; fi
              PT="$B/$TREE" ;;
    esac
    echo "===== $CNT $SET $EXP $ESNUM ($TREE${SFX:+ $SFX}) ====="
    rm -rf "$OUT"
    ok=1
    for s in ISMIP7_variable_HgridST_processing.py \
             ISMIP7_variable_HgridFL_processing.py \
             ISMIP7_scalar_processing.py \
             ISMIP7_variable_VelogridST_processing.py; do
        n=1
        while :; do
            SUFFIX_ARGS=(--run_suffix "$SFX")
            if [ "$s" = "ISMIP7_variable_HgridFL_processing.py" ]; then
                SUFFIX_ARGS=(--suffix "$SFX" --run_suffix "$SFX")
            fi
            if "$PY" "$s" --set_id "$SET" --ESM_id "$ESMID" \
                --ISM_member_id "$ISMID" --forcing_member_id "$FID" \
                --exp "$EXP" --ESM_num "$ESNUM" --RCM_num "$RCM" \
                --path_exp "$PT" --set_counter "$CNT" \
                --dstPath "$D" "${SUFFIX_ARGS[@]}"; then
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