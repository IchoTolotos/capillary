#!/usr/bin/env bash
# Builds the programs and an OCI image with only the server, named after the commit.
# Uses bpack (https://github.com/anomalyco/bpack) by default so no Docker daemon is required;
# pass extra bpack flags (e.g. `-o type=oci,dest=capillary.tar` or `--push`) as arguments, or
# set CAPILLARY_BUILDER=docker to build with Docker instead.
# Usage: ./build-image.sh [extra builder args...]
#
# Load an OCI archive into Docker or Podman if needed:
#   ./build-image.sh -o type=oci,dest=capillary.tar && docker load < capillary.tar
# Run it with the folder of the index mounted read-only and a folder for its state that user 10001 may write:
#   docker run -d --restart unless-stopped -p 127.0.0.1:2322:2322 --read-only --tmpfs /tmp --cap-drop ALL --memory 4g \
#     -v "$PWD/index:/index:ro" -v "$PWD/state:/state" capillary:<commit> /index/world.geo 4
set -euo pipefail
cd "$(dirname "$0")"; data="$(realpath -m "${CAPILLARY_DATA:-../capillary-data}")"
[[ -z $(git status --porcelain) ]] || { echo "commit first: the image is named after the commit" >&2; exit 1; }
commit=$(git rev-parse --short=10 HEAD); work=$(mktemp -d); trap 'rm -r "${work:?}"' EXIT
./build-programs.sh >&2
cp "$data/bin/capillary-server" container/serve.sh "$work/"
cp container/server.Dockerfile "$work/Dockerfile"
mkdir -p "$work/licenses/blood"
cp LICENSE "$work/licenses/"

blood_license_dir=""
if [[ "${CAPILLARY_USE_DOCKER:-0}" != "1" ]]; then
  blood_home="${BLOOD_HOME:-$HOME/.blood}"
  candidates=()
  if [[ -n "${BLOOD_TOOLCHAIN:-}" ]]; then
    candidates+=("$BLOOD_TOOLCHAIN" "$(dirname "$BLOOD_TOOLCHAIN")" "$blood_home/toolchains/$BLOOD_TOOLCHAIN" "$blood_home/toolchains/v$BLOOD_TOOLCHAIN")
  fi
  candidates+=("$blood_home/default" "$blood_home/toolchains/v0.0.30")
  if command -v blood >/dev/null 2>&1; then
    candidates+=("$(dirname "$(realpath "$(command -v blood)")")")
  fi
  for dir in "${candidates[@]}"; do
    if [[ -f "$dir/LICENSE" && -f "$dir/THIRD-PARTY-NOTICES.md" && -f "$dir/UNICODE-LICENSE.txt" ]]; then
      blood_license_dir="$dir"
      break
    fi
  done
fi

if [[ -n "$blood_license_dir" ]]; then
  cp "$blood_license_dir/LICENSE" "$blood_license_dir/THIRD-PARTY-NOTICES.md" "$blood_license_dir/UNICODE-LICENSE.txt" "$work/licenses/blood/"
else
  ./run.sh tar -C /opt/blood -cf - LICENSE THIRD-PARTY-NOTICES.md UNICODE-LICENSE.txt | tar -xf - -C "$work/licenses/blood"
fi

builder="${CAPILLARY_BUILDER:-}"
if [[ -z "$builder" ]]; then
  if command -v bpack >/dev/null 2>&1; then
    builder="bpack"
  elif command -v docker >/dev/null 2>&1; then
    builder="docker"
  else
    echo "neither bpack nor docker found; install bpack (https://github.com/anomalyco/bpack)" >&2
    exit 1
  fi
fi

case "$builder" in
  bpack)
    command -v bpack >/dev/null 2>&1 || { echo "bpack not found; install from https://github.com/anomalyco/bpack (or set CAPILLARY_BUILDER=docker)" >&2; exit 1; }
    bpack build -t "capillary:$commit" "$@" "$work" >&2
    ;;
  docker)
    command -v docker >/dev/null 2>&1 || { echo "docker not found" >&2; exit 1; }
    docker build -q -t "capillary:$commit" "$@" "$work" >&2
    ;;
  *)
    echo "unknown CAPILLARY_BUILDER='$builder' (expected bpack or docker)" >&2
    exit 1
    ;;
esac

echo "capillary:$commit"
