#!/bin/bash
# ffmpeg behind the client-work gate: waits while D:\Work\Claude\.locks\dye-busy was touched less than 60 s ago.
L=/d/Work/Claude/.locks/dye-busy
while [ -f "$L" ] && [ $(( $(date +%s) - $(stat -c %Y "$L") )) -lt 60 ]; do
  echo "dye-busy is fresh, waiting 10 s"; sleep 10
done
exec ffmpeg "$@"
