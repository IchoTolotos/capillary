#!/usr/bin/env bash
# Checks the code and builds the programs into the data folder.
# Uses local `blood` directly when available (no Docker needed); falls back to `./run.sh`
# (or set CAPILLARY_USE_DOCKER=1 to force the compiler container).
# Optional: set PGO_PROFDATA=/path/to/merged.profdata for PGO builds.
set -euo pipefail
cd "$(dirname "$0")"
data="$(realpath -m "${CAPILLARY_DATA:-../capillary-data}")"
mkdir -p "$data/bin"

pgo_args=()
if [ -n "${PGO_PROFDATA:-}" ]; then
  pgo_args=(--pgo "use=${PGO_PROFDATA}")
fi

blood_bin=""
if [ "${CAPILLARY_USE_DOCKER:-0}" != "1" ]; then
  if command -v blood >/dev/null 2>&1; then
    blood_bin="$(command -v blood)"
  elif [ -x "${BLOOD_HOME:-$HOME/.blood}/bin/blood" ]; then
    blood_bin="${BLOOD_HOME:-$HOME/.blood}/bin/blood"
  fi
fi

if [ -n "$blood_bin" ]; then
  (
    cd src
    "$blood_bin" check
    for m in build query server verify tokens; do
      "$blood_bin" build "capillary.$m.main" --release --opt 3 --lto thin "${pgo_args[@]}" -o "$data/bin/capillary-$m"
    done
  )
else
  PGO_FLAG=""
  if [ -n "${PGO_PROFDATA:-}" ]; then
    PGO_FLAG="--pgo use=${PGO_PROFDATA}"
  fi
  ./run.sh sh -c "blood check && for m in build query server verify tokens; do blood build capillary.\$m.main --release --opt 3 --lto thin ${PGO_FLAG} -o /data/bin/capillary-\$m || exit 1; done"
fi
