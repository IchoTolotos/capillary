#!/usr/bin/env bash
# Photon against ours on the same requests: the first pass after a start with an empty file cache ("cold"; a start reads a
# little itself), then warm with 1, 8 and 16 in parallel.
# Only one of the two runs at a time, in the order photon, ours, ours, photon. Usage: compare.sh <index> <queries.json> [folder with photon_data]
set -euo pipefail
queries=$(realpath "$2"); cd "$(dirname "$0")"; data="$(realpath -m "${CAPILLARY_DATA:-../../capillary-data}")"
index=$1; export PHOTON_DIR="${3:-$data/photon}" MEMORY=20g PHOTON_JAVA="-Xms14g -Xmx14g -XX:G1ReservePercent=25 -XX:InitiatingHeapOccupancyPercent=30"
echo "$(date -u +%FT%TZ) load $(cut -d' ' -f1-3 /proc/loadavg)"
round=0
for what in photon ours ours photon; do
  round=$((round + 1))
  docker rm -f capillary-cmp-photon capillary-cmp-ours >/dev/null 2>&1 || true; export NAME=capillary-cmp-$what
  if [[ $what == photon ]]; then python3 drop-cache.py "$PHOTON_DIR/photon_data"; else python3 drop-cache.py "$data/index/$index.geo"; fi
  if [[ $what == photon ]]; then url=$(./servers.sh photon); else url=$(./servers.sh ours "$index" 4); fi
  cold=$(node run.mjs "$url" "$queries" 1); echo "round $round $what cold   $cold"
  for _ in 1 2; do node run.mjs "$url" "$queries" 8 2 >/dev/null; done
  for p in 1 8 16; do warm=$(node run.mjs "$url" "$queries" $p 3); echo "round $round $what warm   $warm"; done
  # Own memory, and memory with the parts of its files that are cached.
  echo "round $round $what memory $(docker stats --no-stream --format '{{.MemUsage}}' "$NAME")  anon and file: $(docker exec "$NAME" cat /sys/fs/cgroup/memory.stat | grep -E '^(anon|file) ' | tr '\n' ' ')"
done
