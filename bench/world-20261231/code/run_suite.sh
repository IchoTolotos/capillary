#!/usr/bin/env bash
set -euo pipefail
cd /bench
run() {
  echo "=== START $(date -u +%FT%TZ): $* ==="
  python3 /bench/v3/code/trial_v014_final.py "$@"
  echo "=== DONE  $(date -u +%FT%TZ): $* ==="
}
run cap 701 quality none
run cap 701 houses none
run cap 701 peak16 none
run cap 702 peak16 none
run cap 703 peak16 none
run cap 701 ladder none
run cap 702 ladder none
run cap 703 ladder none
run cap 711 sustained none 400 180
run cap 712 sustained none 600 180
for m in 512m 1g 2g 4g; do
  run cap 701 memcap "$m"
  run cap 701 peak8 "$m"
done
echo "ALL_DONE $(date -u +%FT%TZ)" > /bench/v3/raw_v014_final/suite.done
