#!/usr/bin/env bash
# Two server processes on one port, each restarted when it ends. For tests; on a real host the
# service manager does this. Usage: serve.sh INDEX LOOPS [extra server arguments]
index=$1; loops=$2; shift 2; server=${SERVER:-/data/bin/capillary-server}
export MALLOC_MMAP_THRESHOLD_=${MALLOC_MMAP_THRESHOLD_:-131072}
export MALLOC_TRIM_THRESHOLD_=${MALLOC_TRIM_THRESHOLD_:-131072}
state=${STATE_DIR:-/tmp/capillary-state}; mkdir -p "$state"; rm -f "$state/stop"
run() {
  while [[ ! -e $state/stop ]]; do
    "$server" "$index" 2322 "$loops" "$state" "$1" "${@:2}"
    echo "server $1 ended with $?" >&2
    sleep 0.2
  done
}
# A process may be just starting when the signal comes, so repeat it until all are gone.
trap 'touch "$state/stop"; while [[ -n $(jobs -rp) ]]; do for job in $(jobs -rp); do pkill -TERM -P "$job"; done; sleep 0.1; done' TERM INT
run a "$@" & run b "$@" & wait
