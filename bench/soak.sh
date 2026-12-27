#!/usr/bin/env bash
# Mixed and random requests, memory of both server processes noted regularly. A leak shows by the number of requests, not by
# the hours (own memory only: a process counts shared pages of the index once per worker), so five minutes at full speed tell more than a night at a gentle rate.
# Usage: soak.sh <minutes> <requests per second or max> <out folder> [de or eu]; MEMORY=2g limits the memory
# Start a longer run as a service, or it ends with the session that started it:
#   systemd-run --user --unit=capillary-soak --setenv=PATH="$PATH" "$PWD/bench/soak.sh" 60 500 <out folder>
set -euo pipefail
cd "$(dirname "$0")"; minutes=$1; rate=$2; out=$3; index=${4:-de}; mkdir -p "$out"; export NAME="${NAME:-capillary-ours}"
url=$(./servers.sh ours "$index" 4); end=$(( $(date +%s) + minutes * 60 ))
sha256sum "${CAPILLARY_DATA:-../../capillary-data}/bin/capillary-server" | tee "$out/binary.txt"
node soak.mjs "$url" "queries-$index.json" "$rate" "$end" > "$out/load.jsonl" 2>&1 & load=$!
echo "time pid own_kB starts" > "$out/memory.txt"
while kill -0 $load 2>/dev/null; do
  docker exec "$NAME" sh -c 'for p in $(pgrep -x capillary-server); do echo $p $(awk "/RssAnon/{print \$2}" /proc/$p/status); done' | while read -r pid own; do
    echo "$(date -u +%FT%TZ) $pid $own $(docker logs "$NAME" 2>&1 | grep -c 'on port')" >> "$out/memory.txt"; done
  sleep 20 & wait -n $! $load || true
done
docker logs "$NAME" > "$out/server.log" 2>&1
if [[ $(date +%s) -lt $end ]]; then echo "The load ended too early at $(date -u +%FT%TZ)" | tee -a "$out/run.log"; exit 1; fi
tail -1 "$out/load.jsonl"
