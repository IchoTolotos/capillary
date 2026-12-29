#!/usr/bin/env bash
# Builds the programs and an image with only the server, named after the commit. Usage: ./build-image.sh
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
./run.sh tar -C /opt/blood -cf - LICENSE THIRD-PARTY-NOTICES.md UNICODE-LICENSE.txt | tar -xf - -C "$work/licenses/blood"
docker build -q -t "capillary:$commit" "$work" >&2
echo "capillary:$commit"
