#!/usr/bin/env bash
# Starts (or restarts) a server for tests and prints its address.
# NAME=… gives the container another name. Usage: servers.sh ours <index name> [loops] [server arguments...] | servers.sh photon
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"; data="$(realpath -m "${CAPILLARY_DATA:-$root/../capillary-data}")"
what=$1; name=${NAME:-capillary-$what}; docker rm -f "$name" >/dev/null 2>&1 || true
if [[ $what == photon ]]; then
  docker run -d --name "$name" --user "$(id -u):$(id -g)" --memory=24g -v "${PHOTON_DIR:-$data/photon}:/photon" -v "$data/photon:/jar:ro" eclipse-temurin:21-jre \
    java ${PHOTON_JAVA:--Xms8g -Xmx8g} -jar /jar/photon-1.3.0.jar serve -data-dir /photon -listen-ip 0.0.0.0 >/dev/null
else
  index=$2; loops=${3:-4}
  docker run -d --name "$name" ${CAPILLARY_DOCKER_ARGS:-} --user "$(id -u):$(id -g)" --memory="${MEMORY:-8g}" -e SERVER="${SERVER:-/data/bin/capillary-server}" -v "$root:/repo:ro" -v "$data:/data:ro" \
    capillary-blood:0.0.30 /repo/container/serve.sh "/data/index/$index.geo" "$loops" "${@:4}" >/dev/null
fi
url="http://$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$name"):2322"
for _ in $(seq 1 240); do curl -fs -m 5 "$url/status" >/dev/null 2>&1 && { echo "$url"; exit 0; }; sleep 0.25; done
echo "$name does not answer" >&2; exit 1
