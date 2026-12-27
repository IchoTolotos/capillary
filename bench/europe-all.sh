#!/usr/bin/env bash
# Runs europe.mjs for all countries, eight at a time, and adds the results up.
# Usage: europe-all.sh <sample.tsv> <houses per country> <out folder> name=url…
set -euo pipefail
sample=$(realpath "$1"); per=$2; mkdir -p "$3"; out=$(realpath "$3"); shift 3
cd "$(dirname "$0")"
countries=$(cat ../countries.txt)
for cc in ${countries//,/ }; do rm -f "$out/$cc.json" "$out/$cc.txt"; done
tr ',' '\n' <<< "$countries" | xargs -P 8 -I{} sh -c 'cc=$1; sample=$2; per=$3; out=$4; shift 4
  COUNTRIES=$cc node europe.mjs "$sample" "$per" "$out/$cc.json" "$@" > "$out/$cc.txt" 2>&1 || { echo "failed: $cc, see $out/$cc.txt"; exit 1; }' run {} "$sample" "$per" "$out" "$@"
node -e '
const fs = require("fs"), [dir, countries, a, b] = process.argv.slice(1), all = {};
for (const c of countries.split(",")) for (const [test, by] of Object.entries(JSON.parse(fs.readFileSync(`${dir}/${c}.json`)))) for (const [cc, row] of Object.entries(by)) (all[test] ??= {})[cc] = row;
for (const [test, by] of Object.entries(all)) {
  const sum = {}; for (const row of Object.values(by)) for (const [k, v] of Object.entries(row)) sum[k] = (sum[k] ?? 0) + v;
  const fewer = test.startsWith("letters") ? 1 : -1, worse = Object.entries(by).filter(([, r]) => (r[a] - r[b]) * fewer > 0);
  const home = {}; for (const cc of ["de", "at", "ch"]) for (const [k, v] of Object.entries(by[cc] ?? {})) home[k] = (home[k] ?? 0) + v;
  const say = (o) => Object.entries(o).map(([k, v]) => `${k} ${v}`).join("  ");
  console.log(test.padEnd(36), say(sum), "| DE+AT+CH", say(home), worse.length ? `\n    ${a} behind in ` + worse.map(([cc, r]) => `${cc} ${r[a]}/${r[b]} of ${r.n}`).join(", ") : "");
}' "$out" "$countries" "${1%%=*}" "${2%%=*}" | tee "$out/total"
grep -h "refused and asked" "$out"/*.txt || true
