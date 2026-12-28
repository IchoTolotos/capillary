#!/usr/bin/env bash
# Gets the addresses of official registers for the countries in countries.txt, or those given, from Overture Maps, and those of
# Bavaria, which Overture lacks, from basemap.de. Usage: ./fetch-addresses.sh <release, like 2026-12-16.0> [countries, or all]
# Leaves one file per country in <data folder>/addresses: latitude, longitude, number, street, postcode, town, district; the last
# line says how many there are. Every source and its licence: https://docs.overturemaps.org/attribution/
# Needs `duckdb` (https://duckdb.org) and node.
set -euo pipefail
cd "$(dirname "$0")"
release=$1; countries=${2:-$(cat countries.txt)}
[[ $countries != all ]] || countries=at,au,be,br,ca,ch,cl,cn,co,cz,de,dk,ee,es,fi,fo,fr,gl,hr,is,it,jp,li,lt,lu,lv,mx,nl,no,nz,pl,pt,rs,sg,si,sk,tw,us,uy
data=$(realpath "${CAPILLARY_DATA:-../capillary-data}"); out=$data/addresses; mkdir -p "$out"
work=$(mktemp -d "$out/new.XXXXXX"); trap 'rm -rf "${work:?}"' EXIT
overture=s3://overturemaps-us-west-2/release/$release
# The map counts Hong Kong as China, New Caledonia and French Polynesia as France.
members() { case $1 in cn) echo hk;; fr) echo fr nc pf;; *) echo "$1";; esac; }
list=$(for land in ${countries//,/ }; do members "$land"; done | xargs | tr a-z A-Z | sed "s/[^A-Z ]//g; s/ /','/g")
sql() { duckdb -no-agent -bail "$@"; }
remote="LOAD httpfs; CREATE SECRET o (TYPE s3, PROVIDER config, REGION 'us-west-2');"

echo "downloading $release" >&2
bavaria=
if [[ ,$countries, == *,de,* ]]; then
  sql -list -noheader > "$work/by.geojson" <<EOF
INSTALL httpfs; $remote INSTALL spatial; LOAD spatial;
SELECT ST_AsGeoJSON(ST_Buffer(ST_SimplifyPreserveTopology(geometry, 0.002), 0.004)) FROM read_parquet('$overture/theme=divisions/type=division_area/*.parquet')
WHERE country = 'DE' AND region = 'DE-BY' AND subtype = 'region' AND bbox.xmin > 8 AND bbox.xmax < 15 AND bbox.ymin > 46 AND bbox.ymax < 52
ORDER BY ST_Area(geometry) DESC LIMIT 1;
EOF
  tools/fetch-basemap.mjs BY <(grep '^{' "$work/by.geojson") > "$work/by.tsv" & bavaria=$!
fi
sql <<EOF
INSTALL httpfs; $remote SET memory_limit = '8GB'; SET preserve_insertion_order = false; SET temp_directory = '$work/tmp';
COPY (SELECT country, street, number, unit, postcode, postal_city, [x.value FOR x IN address_levels] AS levels, bbox.xmin AS lon, bbox.ymin AS lat
  FROM read_parquet('$overture/theme=addresses/type=address/*.parquet') WHERE country IN ('$list') AND number <> '')
TO '$work/raw' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (country));
EOF
[[ -z $bavaria ]] || wait "$bavaria"

for land in ${countries//,/ }; do
  echo "$land" >&2
  parts=
  for member in $(members "$land"); do
    folder=$work/raw/country=${member^^}
    [[ -d $folder ]] || { echo "Overture has no addresses of $member" >&2; continue; }
    parts+="${parts:+ UNION ALL }SELECT * FROM addresses('$member', '$folder/*.parquet')"
  done
  [[ -n $parts ]] || continue
  [[ $land != de ]] || parts+=" UNION ALL SELECT * FROM read_csv('$work/by.tsv', delim = '\t', quote = '', escape = '', header = false, all_varchar = true,
    names = ['lat', 'lon', 'number', 'street', 'postcode', 'town', 'district'])"
  { cat tools/addresses.sql; cat <<EOF
COPY (SELECT min(lat::DOUBLE)::DECIMAL(10, 7), arg_min(lon::DOUBLE, (lat::DOUBLE, lon::DOUBLE))::DECIMAL(10, 7), number, street, postcode, town, district
  FROM ($parts)
  WHERE regexp_matches(number, '^[0-9]') AND street <> ''
  -- One house has one line, however many flats and doors it has.
  GROUP BY street, number, postcode, town, district, round(lat::DOUBLE, 2), round(lon::DOUBLE, 2) ORDER BY street, town, number, postcode, district, 1, 2)
TO '$work/$land.tsv.zst' (FORMAT csv, DELIMITER '\t', QUOTE '', ESCAPE '', HEADER false, COMPRESSION zstd);
EOF
  } | sql -cmd "SET memory_limit = '8GB'" -cmd "SET temp_directory = '$work/tmp'"
  count=$(zstdcat "$work/$land.tsv.zst" | wc -l)
  printf 'end\t%s\n' "$count" | zstd -q >> "$work/$land.tsv.zst"
  # The builder has to know how many there are before it reads them.
  touch "$out/counts"; { grep -v "^$land"$'\t' "$out/counts" || true; printf '%s\t%s\n' "$land" "$count"; } | sort > "$work/counts"
  mv "$work/$land.tsv.zst" "$out/$land.tsv.zst"; mv "$work/counts" "$out/counts"
done
echo "$release" > "$out/release"
