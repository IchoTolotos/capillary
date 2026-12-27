#!/usr/bin/env bash
# Checks the code and builds the programs into the data folder.
set -euo pipefail
cd "$(dirname "$0")"
./run.sh sh -c 'blood check && for m in build query server verify tokens; do blood build capillary.$m.main --release -o /data/bin/capillary-$m || exit 1; done'
