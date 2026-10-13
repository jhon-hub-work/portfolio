#!/bin/bash
# official still: still_v2.sh <N> [samples]  -> renders/v2_look_v<N>.jpg + renders/v2_compare_v<N>.jpg  (rebuild the blend first with run_dev.sh / build_v2.py)
cd D:/Work/Claude/portfolio/library/blender/v2
N=$1; S=${2:-256}
R=D:/Work/Claude/portfolio/library/renders
"D:/Apps/Blender/blender.exe" -b library_v2.blend -P render_v2.py -- --res 1920x1080 --samples $S --out $R/_v2_raw_v$N.png 2>&1 | grep -E "STILL|rror|Traceback"
PY=D:/Work/Claude/.venvs/sci/Scripts/python.exe
$PY grade_v2.py $R/_v2_raw_v$N.png $R/v2_look_v$N.jpg $GRADE_ARGS
$PY compare_v2.py $R/v2_look_v$N.jpg $R/v2_compare_v$N.jpg 1 side
