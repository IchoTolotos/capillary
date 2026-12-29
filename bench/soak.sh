#!/usr/bin/env bash
# Usage: soak.sh <minutes> <requests per second or max> <out folder> [de or eu]
# MEMORY=2g limits the test container. Run on a dedicated test host.
set -euo pipefail
minutes=$1; rate=$2; out=$(realpath -m "$3"); index=${4:-de}
cd "$(dirname "$0")"
mkdir -p "$out"
export NAME="${NAME:-capillary-ours}"
queries="queries-$index.json"
test -r "$queries" || { echo "Missing $queries" >&2; exit 1; }
sha256sum "${CAPILLARY_DATA:-../../capillary-data}/bin/capillary-server" | tee "$out/binary.txt"
url=$(./servers.sh ours "$index" 4)
cleanup() {
  if [[ -n ${load:-} ]]; then kill "$load" 2>/dev/null || true; fi
  docker logs "$NAME" > "$out/server.log" 2>&1
  docker rm -f "$NAME" >/dev/null
}
trap cleanup EXIT
end=$(( $(date +%s) + minutes * 60 ))
node soak.mjs "$url" "$queries" "$rate" "$end" > "$out/load.jsonl" 2>&1 & load=$!
echo "time pid rss_kB pss_kB anon_kB starts" > "$out/memory.txt"
while kill -0 "$load" 2>/dev/null; do
  # The full executable name is longer than Linux's 15-byte process name.
  sample=$(docker exec -i "$NAME" sh -e <<'SAMPLE'
for p in /proc/[0-9]*; do
  [ "$(readlink "$p/exe")" = "$SERVER" ] || continue
  awk -v pid="${p##*/}" '
    $1=="Rss:" {rss=$2}
    $1=="Pss:" {pss=$2}
    $1=="Pss_Anon:" {anon=$2}
    END {if (!rss || !pss || anon=="") exit 1; print pid,rss,pss,anon}
  ' "$p/smaps_rollup"
done
SAMPLE
)
  [[ -n $sample ]] || { echo "No server memory samples" >&2; exit 1; }
  starts=$(docker logs "$NAME" 2>&1 | grep -c 'on port')
  while read -r row; do
    echo "$(date -u +%FT%TZ) $row $starts" >> "$out/memory.txt"
  done <<< "$sample"
  sleep 20 & timer=$!
  if wait -n -p finished "$timer" "$load"; then status=0; else status=$?; fi
  if [[ $finished == "$load" ]]; then
    unset load
    kill "$timer" 2>/dev/null || true
    if (( status != 0 )); then cat "$out/load.jsonl" >&2; exit "$status"; fi
    break
  fi
done
if [[ $(date +%s) -lt $end ]]; then echo "The load ended too early" >&2; exit 1; fi
tail -1 "$out/load.jsonl"
