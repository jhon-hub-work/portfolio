#!/bin/bash
# quick dev loop: build + 640x360 preview + compare sheet.  usage: run_dev.sh <tag> [samples] [extra build args...]
cd D:/Work/Claude/portfolio/library/blender/v2
TAG=$1; S=${2:-48}; shift; shift
"D:/Apps/Blender/blender.exe" -b -P build_v2.py -- --samples $S --render still --out D:/Work/Claude/portfolio/library/blender/v2/tmp/dev_$TAG.png "$@" 2>&1 | grep -E "RENDER|Error|Traceback|rror:|BUILD|File " 
PY=D:/Work/Claude/.venvs/sci/Scripts/python.exe
$PY grade_v2.py tmp/dev_$TAG.png tmp/dev_${TAG}_g.jpg >/dev/null
$PY compare_v2.py tmp/dev_${TAG}_g.jpg tmp/cmp_$TAG.jpg 1 side
