#!/bin/bash
# Targeted v3 benchmark re-runs fixing all audit findings (no rebuilds/downloads).
set -euo pipefail
cd /bench

run_one() {
    local eng="$1"
    shift
    if [ "$eng" = "pho" ]; then
        bash v3/code/snapshot_v3.sh pho "$@"
    else
        taskset -c 4-7 python3 v3/code/trial_v3.py "$eng" "$@"
    fi
}

echo "=== [1/6] OpenGeocode quality with --lookup-timeout-ms 10000 ==="
run_one og 311 quality none

echo "=== [2/6] Warmed-up reverse geocoding (200-pt warmup + 6,000 world pts) ==="
for eng in cap plus og pho; do
    run_one "$eng" 311 houses none
done

echo "=== [3/6] Capillary 3-min sustained at 200 req/s ==="
run_one cap 311 sustained none 200 180

echo "=== [4/6] Clean isolated peak16 (3 reps each, fresh per-worker connections, zero zombies) ==="
for rep in 311 312 313; do
    for eng in cap plus og pho; do
        run_one "$eng" "$rep" peak16 none
    done
done

echo "=== [5/6] Missing RAM-cap open-loop ladders (512m for plus/og/pho, 8g & 16g for og) ==="
for eng in plus og pho; do
    run_one "$eng" 311 memcap 512m
done
for cap in 8g 16g; do
    run_one og 311 memcap "$cap"
done

echo "=== [6/6] Clean isolated peak8 under RAM caps (zero zombie queries, fresh per-worker connections) ==="
run_one cap 311 peak8 512m
for eng in plus og pho; do
    if python3 -c "import json; d=json.load(open('v3/raw/${eng}-311-memcap-512m/outcome.json')); exit(0 if d.get('ready') and not d.get('oom_killed') else 1)"; then
        run_one "$eng" 311 peak8 512m
    fi
done
for cap in 1g 2g 4g; do
    for eng in cap plus og pho; do
        run_one "$eng" 311 peak8 "$cap"
    done
done
for cap in 8g 16g; do
    for eng in og pho; do
        run_one "$eng" 311 peak8 "$cap"
    done
done

echo "=== ALL TARGETED V3 RERUNS COMPLETE ==="
