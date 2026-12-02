#!/usr/bin/env python
"""Manifest for the 110 retreat PPE counters (P116-P225).

Counters come from the wrapper's RUNS order, never from a hand-picked
--start: build_manifest.py imports RUNS from run_all_CORE-ESM.py and walks
it once per (suffix, resolution) group, exactly as ppe_commands.sh numbers
them.

    P116-P170  4 km  m001  suffix Rlow/Rmed/Rhigh/R05/R95  forcing f005..f009
    P171-P225  8 km  m002  same suffixes                   forcing f005..f009

Output lines for rebuild_manifest.sh:
    <counter> <tree> <set> <exp> <ESM_num> <RCM_num> <ESM_id> <forcing>
    <ISM_member> <res> <suffix>

Usage: build_manifest.py > retreat.list
"""
import os
import sys
import importlib.util

spec = importlib.util.spec_from_file_location(
    'wrapper', os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'run_all_CORE-ESM.py'))
wrapper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wrapper)

CORE_RUNS = [r for r in wrapper.RUNS if r[0] == 'CORE']

GROUPS = [  # suffix, first forcing id, resolution, tree tag, ISM member
    ('Rlow', 'f005', '4', 'RET4', 'm001'),
    ('Rmed', 'f006', '4', 'RET4', 'm001'),
    ('Rhigh', 'f007', '4', 'RET4', 'm001'),
    ('R05', 'f008', '4', 'RET4', 'm001'),
    ('R95', 'f009', '4', 'RET4', 'm001'),
    ('Rlow', 'f005', '8', 'RET8', 'm002'),
    ('Rmed', 'f006', '8', 'RET8', 'm002'),
    ('Rhigh', 'f007', '8', 'RET8', 'm002'),
    ('R05', 'f008', '8', 'RET8', 'm002'),
    ('R95', 'f009', '8', 'RET8', 'm002'),
]

counter = 116
for suffix, fid, res, tree, ism in GROUPS:
    for set_id, exp, esm, rcm in CORE_RUNS:
        esm_num = esm or 'None'
        print(f"P{counter:03d} {tree} {set_id} {exp} {esm_num} {rcm} "
              f"ERA5 {fid} {ism} 0{res} {suffix}")
        counter += 1

print(f"# next free counter: P{counter:03d}", file=sys.stderr)
