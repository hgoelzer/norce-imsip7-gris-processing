#!/bin/bash
# Rewrite libmassbfgr for existing case directories.
#
# Only that one variable is regenerated: the run identity and the file-name
# labels come from the delivered case itself (rewrite_all.list), so the new
# file lands on top of the old one instead of alongside it.
#
# manifest: <case_dir> <cnt> <set> <exp> <ESM_num> <RCM_num> <ESM_id>
#           <forcing> <ism_member> <res> <suffix|-> <tree>
#
# usage: rewrite_libmassbfgr.sh <manifest> <ppepy> <repo> <M4> <M8> <R4> <R8>
set -u
MAN=$1
PY=$2
REPO=$3
M4=$4
M8=$5
R4=$6
R8=$7
NTRY=${NTRY:-4}

cd "$REPO" || exit 1
n_ok=0
n_fail=0
while read -r CASE CNT SET EXP ES RCM ESMID FM ISMMEM RES SFX TREE; do
    [ "$SFX" = "-" ] && SFX=""
    PT=""
    case "$TREE" in
        RET4) PT="$R4";  SFXARG=(--suffix "$SFX" --run_suffix "$SFX") ;;
        RET8) PT="$R8";  SFXARG=(--suffix "$SFX" --run_suffix "$SFX") ;;
        *)    if [ "$RES" = "4" ]; then PT="$M4/$TREE"; else PT="$M8/$TREE"; fi
              SFXARG=(--run_suffix "") ;;
    esac
    ESNUM=$ES; [ "$ESNUM" = "None" ] && ESNUM=m01
    # <dst>/GrIS/NORCE/CISM/<setdir>/<cnt>  ->  dst = four levels up
    DST=$(cd "$CASE/../../../../.." && pwd)

    try=1
    while :; do
        if "$PY" ISMIP7_variable_HgridFL_processing.py \
            --exp "$EXP" --ESM_num "$ESNUM" --RCM_num "$RCM" \
            --ESM_id "$ESMID" --ISM_member_id "$ISMMEM" \
            --forcing_member_id "$FM" --set_id "$SET" --set_counter "$CNT" \
            --path_exp "$PT" --fields libmassbfgr \
            --dstPath "$DST" \
            "${SFXARG[@]}" 2>/dev/null; then
            n_ok=$((n_ok + 1))
            printf 'OK   %s\n' "$CNT"
            break
        fi
        try=$((try + 1))
        if [ "$try" -gt "$NTRY" ]; then
            n_fail=$((n_fail + 1))
            printf 'FAIL %s (after %s tries)\n' "$CNT" "$NTRY"
            break
        fi
        sleep 3
    done
done < "$MAN"

printf '\nrewritten=%s failed=%s\n' "$n_ok" "$n_fail"
[ "$n_fail" -eq 0 ]