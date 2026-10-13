#!/bin/bash
# wrapper: wait while dye-busy lock was modified < 60 s ago, then run ffmpeg
L="D:/Work/Claude/.locks/dye-busy"
while [ -e "$L" ]; do
  age=$(( $(date +%s) - $(stat -c %Y "$L") ))
  [ $age -ge 60 ] && break
  echo "dye-busy active (age ${age}s), waiting..." >&2; sleep 10
done
exec ffmpeg "$@"
