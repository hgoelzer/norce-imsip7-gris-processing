#!/bin/bash
# PPE runs of run_all_CORE-ESM.py. Run the lines one at a time (copy/paste),
# or add --dryrun to check first.
#
# Counter allocation (248 products in total):
#   CORE C001-C011 + ESM E001-E012        -> the C and E counters (no --start)
#   PPE  P001-P225                        -> --start Pnnn, 15 groups below
# PPE 15 starts at P215: an earlier list used P214, which would overlap
# PPE 14 (P204-P214).
#
# Member ids default to CORE_MAP / ESM_MAP in the script (ESM m03..m07 use
# f002); --forcing_member_id replaces the forcing id of every run of that call.
#
# Add --dstPath <dir> to any line to redirect the output tree
# (default: DST_PATH from config.py).

# CORE proj_otf4.20 (default PATH_EXP in the script), C001..C011
python run_all_CORE-ESM.py --set CORE --res 4 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf4.20'

# ESM. proj_otf4.20 (default PATH_EXP in the script), E001..E012
python run_all_CORE-ESM.py --set ESM --res 4 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf4.20'

# PPE 1. CORE and ESM. proj_otf6.40. P001-P023
python run_all_CORE-ESM.py --res 4 --start P001 --ISM_member_id m001 --forcing_member_id f003 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf6.40'

# PPE 2. CORE and ESM. proj_otf3.20. P024-P046
python run_all_CORE-ESM.py --res 4 --start P024 --ISM_member_id m001 --forcing_member_id f004 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-04km/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf3.20'

# PPE 3. CORE. proj_otf4.20. res 8 km. P047-P057
python run_all_CORE-ESM.py --set CORE --res 8 --start P047 --ISM_member_id m002 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-08km/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf4.20'
# PPE 3. ESM. proj_otf4.20. res 8 km. P058-P069
python run_all_CORE-ESM.py --set ESM --res 8 --start P058 --ISM_member_id m002 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-08km/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf4.20'

# PPE 4. CORE and ESM. proj_otf6.40. res 8 km. P070-P092
python run_all_CORE-ESM.py --res 8 --start P070 --ISM_member_id m002 --forcing_member_id f003 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-08km/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf6.40'

# PPE 5. CORE and ESM. proj_otf3.20. res 8 km. P093-P115
python run_all_CORE-ESM.py --res 8 --start P093 --ISM_member_id m002 --forcing_member_id f004 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/mali/cism_storage/norce-ismip7-gris-ensemble-08km/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj_otf3.20'

# PPE 6. CORE. proj retreat Rlow. res 4 km. P116-P126
python run_all_CORE-ESM.py --set CORE --res 4 --start P116 --ISM_member_id m001 --forcing_member_id f005 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rlow

# PPE 7. CORE. proj retreat Rmed. res 4 km. P127-P137
python run_all_CORE-ESM.py --set CORE --res 4 --start P127 --ISM_member_id m001 --forcing_member_id f006 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rmed

# PPE 8. CORE. proj retreat Rhigh. res 4 km. P138-P148
python run_all_CORE-ESM.py --set CORE --res 4 --start P138 --ISM_member_id m001 --forcing_member_id f007 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rhigh

# PPE 9. CORE. proj retreat R05. res 4 km. P149-P159
python run_all_CORE-ESM.py --set CORE --res 4 --start P149 --ISM_member_id m001 --forcing_member_id f008 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix R05

# PPE 10. CORE. proj retreat R95. res 4 km. P160-P170
python run_all_CORE-ESM.py --set CORE --res 4 --start P160 --ISM_member_id m001 --forcing_member_id f009 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-04km_retreat/GrIS_04km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix R95

# PPE 11. CORE. proj retreat Rlow. res 8 km. P171-P181
python run_all_CORE-ESM.py --set CORE --res 8 --start P171 --ISM_member_id m002 --forcing_member_id f005 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rlow

# PPE 12. CORE. proj retreat Rmed. res 8 km. P182-P192
python run_all_CORE-ESM.py --set CORE --res 8 --start P182 --ISM_member_id m002 --forcing_member_id f006 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rmed

# PPE 13. CORE. proj retreat Rhigh. res 8 km. P193-P203
python run_all_CORE-ESM.py --set CORE --res 8 --start P193 --ISM_member_id m002 --forcing_member_id f007 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix Rhigh

# PPE 14. CORE. proj retreat R05. res 8 km. P204-P214
python run_all_CORE-ESM.py --set CORE --res 8 --start P204 --ISM_member_id m002 --forcing_member_id f008 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix R05

# PPE 15. CORE. proj retreat R95. res 8 km. P215-P225
python run_all_CORE-ESM.py --set CORE --res 8 --start P215 --ISM_member_id m002 --forcing_member_id f009 \
    --path_exp '/nird/datalake/NS5011K/MIPs/ISMIP7/GrIS/heig/norce-ismip7-gris-ensemble-08km_retreat/GrIS_08km_v01_geo01_ghf01_smb01_otf01_pow/proj' --suffix R95
