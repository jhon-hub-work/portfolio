#!/bin/bash
# pv.sh <05|14> [samples] : H-layer-only preview render of one frame (books B + sleeve S from the last full render), composite + grade -> hm5/s<fr>_g.jpg
cd /d/Work/Claude/portfolio/library/blender/v2
FR=$1; SP=${2:-96}
/d/Work/Claude/.venvs/sci/Scripts/python.exe -I hm5/hm6_jobs.py
/d/Apps/Blender/blender.exe -b library_v2.blend -P v2_reach_hm5.py -- --jobs hm5/jobs.json --layers H --res 1920x1080 --samples $SP --only f$FR 2>&1 | grep -E "HM5|Error|Traceback"
/d/Work/Claude/.venvs/sci/Scripts/python.exe -I hm5/comp.py hm5/s$FR hm5/s${FR}_g.jpg
