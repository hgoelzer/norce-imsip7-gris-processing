#!/bin/bash
# Rebuild a PPE case, retrying each script up to N times.
#
# The /nird/datalake FUSE mount intermittently raises
# "RuntimeError: NetCDF: HDF error" on Dataset.close() -- verified not to
# happen on /nird/datapeak with the same code and input. Rather than move the
# 500 GB output tree, retry the failed script; the case directory is wiped
# first so a partially written file cannot be appended to.
#
# usage: rebuild_ppe.sh <ppepy> <repo> <tree8km> <dstPath>
set -u
PY=$1
REPO=$2
B=$3
D=$4
NTRY=${NTRY:-5}

# counter  tree       run dir                       exp      ESM  RCM  ESM_id        forcing
ROWS=(
"P111 proj_otf3.20 greenland_08km_v01_m05_r03_f70 ssp370 m05 r03 GFDL-ESM4     f004"
"P115 proj_otf3.20 greenland_08km_v01_m07_r03_f70 ssp370 m07 r03 MPI-ESM1-2-HR f004"
)

cd "$REPO" || exit 1
for row in "${ROWS[@]}"; do
    read -r CNT TREE RUN EXP ESM RCM ESMID FID <<< "$row"
    OUT="$D/GrIS/NORCE/CISM/PPE/$CNT"
    echo "===== $CNT $EXP $ESM ($TREE) ====="
    rm -rf "$OUT"
    ok=1
    for s in ISMIP7_variable_HgridST_processing.py \
             ISMIP7_variable_HgridFL_processing.py \
             ISMIP7_scalar_processing.py \
             ISMIP7_variable_VelogridST_processing.py; do
        n=1
        while :; do
            echo "  $s (try $n)"
            if "$PY" "$s" --set_id ESM --ESM_id "$ESMID" \
                --ISM_member_id m002 --forcing_member_id "$FID" \
                --exp "$EXP" --ESM_num "$ESM" --RCM_num "$RCM" \
                --path_exp "$B/$TREE" --run_dir "$B/$TREE/$RUN" \
                --set_counter "$CNT" --dstPath "$D"; then
                break
            fi
            n=$((n + 1))
            if [ "$n" -gt "$NTRY" ]; then
                echo "  FAILED $s after $NTRY tries"
                ok=0
                break
            fi
            sleep 5
        done
        [ "$ok" -eq 1 ] || break
    done
    if [ "$ok" -eq 1 ]; then
        echo "  OK $CNT ($(ls "$OUT" | wc -l) files)"
    else
        echo "  FAILED $CNT"
        exit 1
    fi
done
echo "done"

# counter  tree       run dir                       exp      ESM  RCM  ESM_id        forcing
ROWS=(
"P069 proj_otf4.20 greenland_08km_v01_m07_r03_f70 ssp370 m07 r03 MPI-ESM1-2-HR f001"
"P088 proj_otf6.40 greenland_08km_v01_m05_r03_f70 ssp370 m05 r03 GFDL-ESM4    f003"
"P092 proj_otf6.40 greenland_08km_v01_m07_r03_f70 ssp370 m07 r03 MPI-ESM1-2-HR f003"
"P111 proj_otf3.20 greenland_08km_v01_m05_r03_f70 ssp370 m05 r03 GFDL-ESM4    f004"
"P115 proj_otf3.20 greenland_08km_v01_m07_r03_f70 ssp370 m07 r03 MPI-ESM1-2-HR f004"
)

cd "$REPO" || exit 1
for row in "${ROWS[@]}"; do
    read -r CNT TREE RUN EXP ESM RCM ESMID FID <<< "$row"
    echo "===== $CNT $EXP $ESM ($TREE) ====="
    for s in ISMIP7_variable_HgridST_processing.py \
             ISMIP7_variable_HgridFL_processing.py \
             ISMIP7_scalar_processing.py \
             ISMIP7_variable_VelogridST_processing.py; do
        echo "  $s"
        "$PY" "$s" --set_id ESM --ESM_id "$ESMID" \
            --ISM_member_id m002 --forcing_member_id "$FID" \
            --exp "$EXP" --ESM_num "$ESM" --RCM_num "$RCM" \
            --path_exp "$B/$TREE" --run_dir "$B/$TREE/$RUN" \
            --set_counter "$CNT" --dstPath "$D" || exit 1
    done
done
echo "done"