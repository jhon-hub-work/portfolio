#!/bin/bash
# run_mode.sh <green|blue|red>  : full V2 grab build for one mode -> library_v2_<mode>.blend (+ cache_v2). Log: tmp/build_<mode>.log
# SEARCH=1 re-runs the grip search (slow, writes cache_v2); default reuses cache_v2.
cd /d/Work/Claude/portfolio/library/blender/v2
M=$1
export PYTHONUNBUFFERED=1
unset PHYS_SEARCH
if [ "$SEARCH" = "1" ]; then export PHYS_SEARCH=1; fi
"D:/Apps/Blender/blender.exe" -b library_v2.blend -P v2_grab.py -- --mode $M > tmp/build_$M.log 2>&1
echo EXIT $? >> tmp/build_$M.log
