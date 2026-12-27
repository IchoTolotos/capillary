#!/usr/bin/env bash
# registers.mjs for all countries of a sample, eight at a time. Usage: registers-all.sh <sample.tsv> <out folder> name=url…
set -euo pipefail
sample=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2"); shift 2; cd "$(dirname "$0")"
countries=$(cut -f1 "$sample" | sort -u)
for c in $countries; do rm -f "$out/$c.json" "$out/$c.txt"; grep -P "^$c\t" "$sample" > "$out/$c.tsv"; done
printf "%s\n" $countries | xargs -P 8 -I{} sh -c 'c=$1; out=$2; shift 2; node registers.mjs "$out/$c.tsv" "$out/$c.json" "$@" > "$out/$c.txt" 2>&1 || { echo "failed: $c, see $out/$c.txt"; exit 1; }' run {} "$out" "$@"
node -e '
const fs = require("fs"), [dir, countries, a, b] = process.argv.slice(1), sum = {}, land = {};
for (const c of countries.trim().split(/\s+/)) for (const [test, by] of Object.entries(JSON.parse(fs.readFileSync(`${dir}/${c}.json`)))) {
  for (const [k, v] of Object.entries(by.all)) (sum[test] ??= {})[k] = (sum[test][k] ?? 0) + v;
  (land[test] ??= []).push(`${c} ${by.all[a]}/${by.all[b]} of ${by.all.n}`);
}
for (const [test, r] of Object.entries(sum)) console.log(`${test.padEnd(32)} asked ${r.n}  found by one of them ${r.known}  right first: ${a} ${r[a]}  ${b} ${r[b]}\n    ${land[test].join(", ")}`);
' "$out" "$countries" "${1%%=*}" "${2%%=*}" | tee "$out/total"
grep -h refused "$out"/*.txt || true
