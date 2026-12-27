#!/usr/bin/env bash
# Writes a dump to standard output while it downloads, so that nothing has to be stored. Usage: ./stream-dump.sh <url> <md5>
# The server gives every connection little, and some much less than others. So four pieces of 16 MB come at once, and up to 16
# wait in memory for a slow one before them.
# The last piece comes only if the checksum of the whole file is right. Without it the dump is cut off, and no build accepts that.
# A piece goes on where it was after a broken connection, at most 50 times, but never with another version of the file.
set -euo pipefail
piece=$((16 << 20)); at_once=4; waiting=16
head=$(curl -fsSIL --retry 5 -m 60 "$1" | tr -d '\r')
size=$(awk 'tolower($1)=="content-length:"{n=$2} END{print n}' <<< "$head")
etag=$(awk 'tolower($1)=="etag:"{e=$2} END{print e}' <<< "$head")
[[ $size =~ ^[1-9][0-9]*$ && -n $etag ]] || { echo "stream-dump: $1 does not say how long it is" >&2; exit 1; }
dir=$(mktemp -d /dev/shm/stream-dump.XXXXXX); trap 'exec 3>&-; for j in $(jobs -p); do pkill -P "$j" || true; kill "$j" 2>/dev/null || true; done; wait; rm -rf "${dir:?}"' EXIT

fetch() { # <url> <number of the piece>
  local from=$(($2 * piece)) to=$((($2 + 1) * piece < size ? ($2 + 1) * piece : size)) file=$dir/$2 code have=0 tries
  for tries in $(seq 0 50); do
    (( tries == 0 )) || sleep $((tries < 10 ? tries : 10))
    # Less than 1 KB a second for a minute counts as a broken connection. A server that sends the whole file is refused.
    curl -s --connect-timeout 30 -Y 1024 -y 60 --max-filesize "$piece" -f -H "If-Match: $etag" -r "$((from + have))-$((to - 1))" -w '%{stderr}%{http_code}' "$1" 2> "$file.code" >> "$file" || true
    code=$(tail -c 3 "$file.code")
    [[ $code == 412 ]] && { echo "stream-dump: there is a new version of $1, start again" >&2; return 1; }
    have=$(stat -c %s "$file")
    (( have == to - from )) && { mv "$file" "$file.done"; return 0; }
    (( have < to - from )) || break
    echo "stream-dump: broken at $((from + have)) of $size bytes, going on" >&2
  done
  echo "stream-dump: gave up at $((from + have)) of $size bytes" >&2; return 1
}

pieces=$(((size + piece - 1) / piece)); next=0; running=0
exec 3> >(md5sum > "$dir/md5"); sum=$!
for ((i = 0; i < pieces; i++)); do
  while [[ ! -e $dir/$i.done ]] || (( running < at_once && next < pieces && next < i + waiting )); do
    if (( running < at_once && next < pieces && next < i + waiting )); then fetch "$1" "$next" 3>&- & (( ++next, ++running ))
    else wait -n; (( running-- )) || true; fi
  done
  if (( i < pieces - 1 )); then tee /dev/fd/3 < "$dir/$i.done"
  else
    cat "$dir/$i.done" >&3; exec 3>&-; wait "$sum"
    [[ $(cut -d' ' -f1 "$dir/md5") == "$2" ]] || { echo "stream-dump: the checksum of $1 is wrong" >&2; exit 1; }
    cat "$dir/$i.done"
  fi
  rm "$dir/$i.done" "$dir/$i.code"
done
