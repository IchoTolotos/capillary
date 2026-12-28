#!/usr/bin/env bash
# Builds one index. Usage: ./build-index.sh <region, like planet or europe/germany, or dump.jsonl.zst in dumps/> <index name> [countries]
# Countries: `all` (the default for the planet), or codes like de,at,ch (the default for everything else: those in countries.txt).
# A region is built while it downloads: the index is ready soon after the last byte, and the download is never stored.
# The data comes from a mirror, because GraphHopper's own server is slow. The mirror cannot change anything: its version must be one
# that GraphHopper itself lists, with the same checksum. That may be the one of a week ago, as the mirror comes a few days later.
# The addresses of official registers that ./fetch-addresses.sh has left in addresses/ go in as well. Each goes through a pipe, so
# that nothing is stored unpacked.
# The old index is replaced only after the whole dump was read without an error. One build per index at a time.
set -euo pipefail
cd "$(dirname "$0")"
countries=${3:-$([[ $1 == planet ]] && echo all || cat countries.txt)}
echo "countries: $countries" >&2
mirror=https://r2.koalasec.org/public; origin=https://download1.graphhopper.com/public
if [[ $1 != *.zst ]]; then
  dir=$1/; [[ $1 == planet ]] && dir=
  file=${dir}photon-dump-${1##*/}-1.0-latest.jsonl.zst
  sum() { curl -fsSL --retry 5 -m 60 "$1/$file.md5" | cut -d' ' -f1; }
  want=$(sum "$mirror"); [[ $want =~ ^[0-9a-f]{32}$ ]] || { echo "no checksum for $file" >&2; exit 1; }
  version=
  for listed in $(curl -fsSL --retry 5 -m 60 "$origin/$dir" | grep -o "photon-dump-${1##*/}-release-[0-9]*\.jsonl\.zst" | sort -ru); do
    [[ $(file=$dir$listed sum "$origin") != "$want" ]] || { version=$listed; break; }
  done
  [[ -n $version ]] || { echo "GraphHopper lists no version of $file with the mirror's checksum" >&2; exit 1; }
  echo "map data: $version" >&2
fi
read_dump() { if [[ $1 != *.zst ]]; then ./stream-dump.sh "$mirror/$file" "$want"; fi; }
read_dump "$1" | CAPILLARY_DOCKER_ARGS="--memory=22g --memory-swap=22g" ./run.sh bash -euo pipefail -c '
  index=/data/index/$2.geo; new=$index.new
  mkdir -p /data/index; pipes=$(mktemp -d)
  exec 9> "$index.lock"
  flock -n 9 || { echo "another build of $2 is running" >&2; exit 1; }
  trap '\''for j in $(jobs -p); do kill "$j" 2>/dev/null || true; done; rm -rf "$new" "$new.part" "$new.parts" "$new.countries.tsv" "$new.joins.tsv" "$pipes"'\'' EXIT
  # Bash waits for the build before it obeys, but then the old index stays.
  trap "exit 130" INT TERM
  : > "$pipes/counts"
  for file in /data/addresses/*.tsv.zst; do
    [[ -e $file ]] || continue
    # How many addresses every register has. Without this file there is no build.
    [[ -s $pipes/counts ]] || cp /data/addresses/counts "$pipes/counts"
    pipe=$pipes/$(basename "$file" .zst); mkfifo "$pipe"
    zstdcat "$file" > "$pipe" &
  done
  # zstd compares the end of the dump with its checksum, so a damaged download fails here.
  if [[ $1 != *.zst ]]; then zstdcat; else zstdcat "/data/dumps/$1"; fi | /data/bin/capillary-build "$new" "$3" "$new" "$pipes"
  for report in countries joins; do mv "$new.$report.tsv" "/data/index/$2.$report.tsv"; done
  mv "$new" "$index"' build "$1" "$2" "$countries"
