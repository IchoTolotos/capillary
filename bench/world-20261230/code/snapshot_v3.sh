#!/bin/bash
# Keep OpenSearch's startup changes in a new private overlay for each start.
set -euo pipefail
cd /bench
test "$1" = pho
dir=$(mktemp -d /bench/build/snapshot.XXXXXX)
mkdir "$dir"/{work,changes,view}
mount -t overlay overlay -o "lowerdir=/bench/data/pho,upperdir=$dir/changes,workdir=$dir/work" "$dir/view"
trap 'umount "$dir/view" && rm -rf -- "${dir:?}"' EXIT
find "$dir/view" -type f -name "*.lock" -exec touch -c {} +
PHOTON_DATA="$dir/view" taskset -c 4-7 python3 v3/code/trial_v3.py "$@"
