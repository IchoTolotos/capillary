#!/usr/bin/env bash
# Runs a command inside the pinned Blood container. Usage: ./run.sh [--net] <command...>
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
data="$(realpath -m "${CAPILLARY_DATA:-$root/../capillary-data}")"
net=none
if [[ "${1:-}" == "--net" ]]; then net=bridge; shift; fi
mkdir -p "$data/home"
exec docker run --rm -i --network "$net" --user "$(id -u):$(id -g)" ${CAPILLARY_DOCKER_ARGS:-} \
  -e HOME=/home/blood -v "$data/home:/home/blood" -v "$root:/repo" -v "$data:/data" -w /repo/src \
  capillary-blood:0.0.30 "$@"
