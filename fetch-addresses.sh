#!/usr/bin/env bash
# Gets the addresses of official registers for the countries in countries.txt, or those given, from Overture Maps. What Overture
# lacks comes from elsewhere: Bavaria from basemap.de, Finland from its building register, Estonia from its land register, Canadian cities from Statistics Canada,
# and the sources in tools/openaddresses.tsv from OpenAddresses, for which OPENADDRESSES_TOKEN_FILE has to name a file with a
# token. Usage: ./fetch-addresses.sh <release, like 2026-12-16.0> [countries, or all]
# Leaves one file per country in <data folder>/addresses: latitude, longitude, number, street, postcode, town, district; the last
# line says how many there are. Every source and its licence: docs/data.md.
# Needs `duckdb` (https://duckdb.org), Node.js, curl, jq, unzip and zstd.
set -euo pipefail
cd "$(dirname "$0")"
release=$1; countries=${2:-$(cat countries.txt)}
[[ $countries != all ]] || countries=ar,at,au,be,bg,br,ca,ch,cl,cn,co,cz,de,dk,ee,es,fi,fo,fr,gl,gr,hr,il,is,it,jp,li,lt,lu,lv,mx,nl,no,nz,pe,pl,pt,rs,se,sg,si,sk,tw,us,uy
data=$(realpath "${CAPILLARY_DATA:-../capillary-data}"); out=$data/addresses; mkdir -p "$out"
work=$(mktemp -d "$out/new.XXXXXX"); trap 'rm -rf "${work:?}"' EXIT
overture=s3://overturemaps-us-west-2/release/$release
# The map counts Hong Kong as China, New Caledonia and French Polynesia as France.
of_openaddresses=,$(cut -f1 tools/openaddresses.tsv | sort -u | paste -sd,),
members() { case $1 in ee|fi) ;; cn) echo hk;; fr) echo fr nc pf;; *) [[ $of_openaddresses == *,$1,* ]] || echo "$1";; esac; }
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
others=
if [[ ,$countries, == *,fi,* ]]; then
  curl -fsSL --retry 5 -o "$work/fi.csv.gz" https://paikkatiedot.ymparisto.fi/geoserver/www/open_address.csv.gz & others+=" $!"
fi
if [[ ,$countries, == *,ee,* ]]; then
  ads=https://aks.geoportaal.ee/aks-open-api/public/valjav6te
  curl -fsSL --retry 5 -H 'Accept-Language: en' "$ads" > "$work/ads.json"
  for extract in 9 17; do
    # The newest one of the whole country.
    file=$(jq -er "[.[] | select(.vvnr == $extract and .kov == null)] | max_by(.stampcre).fail" "$work/ads.json")
    curl -fsSL --retry 5 -o "$work/ads$extract.zip" "$ads/$file"
    unzip -p "$work/ads$extract.zip" | zstd -q -o "$work/ads$extract.csv.zst"; rm "$work/ads$extract.zip"
  done & others+=" $!"
fi
if [[ ,$countries, == *,ca,* ]]; then
  for province in AB BC MB NB NS NT ON PE QC SK; do
    file=ODA_${province}_v1
    curl -fsSL --retry 5 -o "$work/$file.zip" "https://www150.statcan.gc.ca/n1/en/pub/46-26-0001/2021001/$file.zip"
    unzip -p "$work/$file.zip" "$file.csv" | zstd -q -o "$work/$file.csv.zst"; rm "$work/$file.zip"
  done & others+=" $!"
fi
asked=$(for land in ${countries//,/ }; do [[ $of_openaddresses != *,$land,* ]] || echo "$land"; done | paste -sd,)
if [[ -n $asked ]]; then tools/fetch-openaddresses.mjs "$asked" "$work/openaddresses" & others+=" $!"; fi
[[ -z $list ]] || sql <<EOF
INSTALL httpfs; $remote SET memory_limit = '8GB'; SET preserve_insertion_order = false; SET temp_directory = '$work/tmp';
COPY (SELECT country, street, number, unit, postcode, postal_city, [x.value FOR x IN address_levels] AS levels, bbox.xmin AS lon, bbox.ymin AS lat
  FROM read_parquet('$overture/theme=addresses/type=address/*.parquet') WHERE country IN ('$list') AND number <> '')
TO '$work/raw' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (country));
EOF
for job in $bavaria $others; do wait "$job"; done

for land in ${countries//,/ }; do
  echo "$land" >&2
  parts=; before=
  for member in $(members "$land"); do
    folder=$work/raw/country=${member^^}
    [[ -d $folder ]] || { echo "Overture has no addresses of $member" >&2; continue; }
    parts+="${parts:+ UNION ALL }SELECT * FROM addresses('$member', '$folder/*.parquet')"
  done
  [[ $land != fi ]] || { before="INSTALL spatial; LOAD spatial;"; parts="SELECT * FROM ryhti('$work/fi.csv.gz')"; }
  [[ $land != ee ]] || { before="INSTALL spatial; LOAD spatial;"; parts="SELECT * FROM ads('$work/ads9.csv.zst', '$work/ads17.csv.zst')"; }
  [[ $of_openaddresses != *,$land,* ]] || parts="SELECT * FROM openaddresses('$land', '$work/openaddresses/$land/*.geojson.gz')"
  [[ -n $parts ]] || continue
  if [[ $land == ca ]]; then
    before="CREATE TEMP TABLE main AS $parts; CREATE TEMP TABLE more AS SELECT * FROM oda('$work/ODA_*.csv.zst');"
    parts="SELECT * FROM joined('main', 'more')"
  fi
  [[ $land != de ]] || parts+=" UNION ALL SELECT * FROM read_csv('$work/by.tsv', delim = '\t', quote = '', escape = '', header = false, all_varchar = true,
    names = ['lat', 'lon', 'number', 'street', 'postcode', 'town', 'district'])"
  { cat tools/addresses.sql; cat <<EOF
$before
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
