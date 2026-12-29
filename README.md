# Capillary

A fast geocoder for the whole world that needs almost no memory: it turns typed addresses and places into coordinates, and coordinates
into addresses. Written in [Blood](https://github.com/anomalyco/blood) 0.0.23, built from OpenStreetMap data, and a drop-in replacement
for [Photon](https://github.com/komoot/photon)'s `/api` and `/reverse`.

- **Small:** the index of the planet, with the addresses of official registers, is one file of 18 GB that stays on the disk. The server itself needs about 9 MB of
  memory; the operating system keeps in memory what is used often.
- **Fast:** half of all searches take less than half a millisecond, 95 % less than 15 ms.
- **In every language:** München is also Munich, Monaco di Baviera, Мюнхен and ミュンヘン.
- **Honest:** every answer to a whole address says how likely it is the right one.
- **Forgiving:** typos, missing accents, short forms, any order of the parts, house numbers with letters and ranges, American addresses.
- **Quick to build:** the planet in a quarter of an hour, while the map data downloads, with 11 GB of memory, official registers included.

[How good it is, compared with Photon](docs/results.md) · [What is in an index file and why a search is fast](docs/index-format.md)

## Start

You need Linux, Docker and curl. The comparison scripts also use Node.js.

1. Follow the [compiler image instructions](container/Dockerfile) to build `capillary-blood:0.0.23`.
2. Run `./run.sh --net blood pkg fetch` once to download and verify the locked dependencies. Then run `./build-programs.sh` to check the code and build the programs offline.
3. `./build-index.sh europe/luxemburg lux` builds a small index, `./build-index.sh planet world` that of the world.
4. Start a test server, look up an address and stop the server when finished.

   ```sh
   url=$(bench/servers.sh ours lux)
   curl -fsSG "$url/api" --data-urlencode 'q=Rue de la Gare 5, Luxembourg'
   docker stop capillary-ours
   ```

For deployment, `./build-image.sh` packages the server in a separate image. The [build script](build-image.sh) includes a sample Docker command.

Downloads, programs and indexes live in `../capillary-data` (change with `CAPILLARY_DATA`), never in this repository.

## Requests

| | |
|---|---|
| `/autocomplete?q=…` or `/api?q=…` | For a field in which somebody is typing: the last word may be unfinished. `limit`, `lang` (de, en, fr or the local name), `layer` (house, street, locality, district, city, county, state, country, other), `countrycode`, `bbox`, `lat` and `lon` for places nearby first |
| `/geocode?q=…` | For whole addresses, with the same options. Every answer has a `confidence`. Instead of `q` the parts, as far as known: `street`, `housenumber`, `district`, `postcode`, `city`, `county`, `state`, `country` (two letters, like `DE`, admit no other country) |
| `POST /batch` | Up to 100 addresses at once, as a JSON list: `["Rue de Rivoli 99, Paris", {"street": "Main Street", "housenumber": 1, "city": "Springfield"}]`. Options for all of them go behind the `?`. The answer is a list in the same order, each item like one of `/geocode` (one hit, unless `limit` says more), or a `message` if that address is wrong |
| `/api?postcode=…&countrycode=…` | Where a postcode is: one feature with its middle and its `extent`, from everything that has it in its address |
| `/reverse?lat=…&lon=…` | What is nearest, within a kilometre |
| `/status` | Does a real search; shows the date of the map data |

`confidence` is the probability, from 0 to 0.99, that the answer lies within a kilometre of the place that was meant. It is
[measured](docs/results.md#confidence): of answers with 0.76, about three quarters are right.

Replies are GeoJSON in the shape of Photon. Differences from Photon:

- `/reverse` finds houses and named places, not streets; `layer=street` there is an error.
- Unknown parameters are an error.
- A house number that neither the map nor a register has is estimated if it lies between two known ones on the same side, at most 10 numbers and 250 m apart.
  The answer is a house with the typed number at the point in between, and `"estimated": true` says that nobody has seen this house: to check whether an address
  exists, do not take it. There is no estimate beyond the ends of a street, for numbers with letters, or in Japan.
- Otherwise a street without the typed house number is shown at its house with the closest number, named in `closest_housenumber`.
- What is not part of an address (flats, floors, post boxes, a company's name, everything typed twice) does not get in the way. If the street is not in the
  typed town, it is looked for nearby; if there is no such street at all, the answer is the postcode (`"osm_value": "postcode"`) or the town.
- `houses=1` puts two houses in place of a street that was typed without a number, for forms where only a house can be chosen.
- `match=name` finds whole names only, for places named in a text. It never completes a beginning and allows no typos.
- `"incomplete": true` in a reply means the search stopped early: the query was too broad, took longer than two seconds (only on a very slow
  disk), or has more than sixteen words.
- Within a kilometre of the poles, `/reverse` may miss a place.

## Countries

`planet` keeps all countries. Every other build keeps those in `countries.txt` unless told otherwise (`all`, or codes like `de,at,ch`); places
elsewhere are counted and dropped. Every build writes `<name>.countries.tsv` (what became of the places of each country) and
`<name>.joins.tsv` (a sample of houses with and without a street) next to the index.

## Metrics

Each server process writes `<state folder>/<name>.prom` every 15 seconds, in the format of the Prometheus text file collector: requests, bad
and refused requests, empty and incomplete results, durations. Logs and metrics never hold what was searched. Only the record of a
crash does (`<name>.record`, `refused`); it stays on the host.

## Code

- `src/`: the programs. `text` simplifies names, `tidy` leaves out what is no address, `shorts` knows short forms, `dump` reads GraphHopper's Photon dump, `streets` joins houses to streets, `build` and `link`
  write the index, `index` reads it, `search` and `rank` find and order places, `reverse` finds what is near a point, `trust` says how sure
  an answer is, `params`, `batch`, `reply` and `server` are the HTTP side.
- `container/`: the images of the compiler and of the server, and the script that keeps two server processes running.
- `bench/`: tests of quality, speed and breakage. `tools/`: samples from map data and official registers, the table of accents.

| Command | What it does |
|---|---|
| `./run.sh blood test --release` | Tests; also with `--asan` and `--tsan` (this one needs `CAPILLARY_DOCKER_ARGS="--security-opt seccomp=unconfined"`) |
| `./run.sh /data/bin/capillary-query /data/index/lux.geo "Echternach"` | Shows hits with their points |
| `./run.sh /data/bin/capillary-verify /data/index/lux.geo 3000` | Compares the fast search with one that looks at everything |
| `bench/europe-all.sh <sample.tsv> 125 <out folder> ours=<url> photon=<url>` | Addresses, names, beginnings and points in every country |
| `node bench/states.mjs <sample.tsv> 400 ours=<url> photon=<url>` | American, Canadian and Australian addresses, as people write them |
| `node bench/forms.mjs <sample.jsonl> 1500 ours=<url> photon=<url>` | German addresses in seven ways |
| `python3 -I tools/sample-registers.py <download folder> <out.tsv>`, then `bench/registers-all.sh <out.tsv> <out folder> ours=<url> photon=<url>` | Random addresses from official registers in 23 countries |
| `node bench/geocoder-tester.mjs <checkout>/geocoder_tester/world ours=<url> photon=<url>` | Community test set, [geocoder-tester](https://github.com/geocoders/geocoder-tester) |
| `node bench/messy.mjs <gold.jsonl> ours=<url> photon=<url>` | Addresses copied from websites, [MESSY STREETS](https://arxiv.org/abs/2609.01612) |
| `python3 -I tools/check_fold.py <NormalizationTest.txt> ./run.sh /data/bin/capillary-tokens` | Accents against Unicode's own test file |
| `bench/compare.sh eu bench/queries-eu.json <folder with photon_data>` | Speed against Photon |
| `bench/server-faults.sh` | Crashes, hangs, damaged files |
| `node bench/fuzz.mjs <url> bench/queries-de.json 60000 8` | Random and damaged requests; none may break a connection |
| `MEMORY=2g bench/soak.sh 5 max <folder> eu` | Millions of requests with a memory log |

## Map data

© OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/). An index is a database derived from it: whoever shows results must name
the source. Builds use the Photon dumps that [GraphHopper](https://download1.graphhopper.com/public/) publishes.

### Addresses of official registers

OpenStreetMap lacks many house numbers, above all in Brazil, the USA, Japan, Mexico, Colombia, Spain, Italy, France, Portugal, Canada and Greece.
`./fetch-addresses.sh <release> all` gets those of official registers in 47 countries and territories (without `all`: those of `countries.txt` that have
one), and the next build adds them: 239 million houses to the 273 million of the map. A build without them has only the map.

Most come from [Overture Maps](https://docs.overturemaps.org/guides/addresses/). What it lacks comes from elsewhere:

| | From | Licence |
|---|---|---|
| Bavaria | [basemap.de](https://basemap.de), © GeoBasis-DE / BKG (year) | CC BY 4.0 |
| Finland | [Syke Ryhti](https://ryhti.syke.fi/en/front-page/services/), the building register | CC BY 4.0 |
| Estonia | [Maa- ja Ruumiamet](https://aks.geoportaal.ee/aks), the Land and Spatial Development Board | CC BY 4.0 |
| Canada, besides the national register | [Open Database of Addresses](https://www.statcan.gc.ca/en/lode/databases/oda), Statistics Canada, from cities and provinces | Open Government Licence – Canada |
| Greece | [Hellenic Cadastre](https://data.gov.gr/dataset/16068541-970c-4d1a-8047-b95fd4d261ba) | CC BY 4.0 |
| Buenos Aires | [Buenos Aires Ciudad](https://data.buenosaires.gob.ar/dataset/relevamiento-usos-suelo) | CC BY 2.5 AR |
| Mendoza | [Dirección de Catastro, Municipalidad de la Ciudad de Mendoza](https://geoportalciudadano.ciudaddemendoza.gob.ar/) | CC BY 4.0 |
| Sofia | [GIS Sofia, Sofia Municipality](https://urbandata.sofia.bg/dataset/address_sofia-zip) | CC BY 4.0 |
| Miraflores (Lima) | [Municipalidad Distrital de Miraflores](https://www.miraflores.gob.pe/) | CC BY 4.0 |
| Borås, Gävle, Göteborg, Malmö | the cities | CC0 |
| Helsingborg | Helsingborgs stad | CC BY 4.0 |
| Beer Sheva | [Be'er Sheva Municipality](https://data.gov.il/dataset/addresses-br7) | [terms of data.gov.il](https://data.gov.il/he/terms-of-use): free, with the source named |

All from Greece downwards come through [OpenAddresses](https://openaddresses.io), which asks for a free account: `OPENADDRESSES_TOKEN_FILE` names a file
with its [token](https://batch.openaddresses.io/profile). `tools/openaddresses.tsv` lists them; only sources with a clear licence belong there.

Whoever shows results has to name these sources, and [those of Overture](https://docs.overturemaps.org/attribution/). Every register writes in its own way;
`tools/addresses.sql` knows how, and refuses a country nobody has looked at.
