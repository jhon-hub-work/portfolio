#!/bin/bash
cd /d/Work/Claude/portfolio/library/blender/v2
/d/Work/Claude/.venvs/sci/Scripts/python.exe -I hand_track/hm6_collide.py "$@"
/d/Apps/Blender/blender.exe -b library_v2.blend -P hm5/inside_books.py -- "$@" 2>&1 | grep COL
