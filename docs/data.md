# Map and address data

Capillary's [MIT licence](../LICENSE) covers the software. Map data, benchmark datasets and address registers have separate terms.

## OpenStreetMap

The builder reads [Photon dumps from GraphHopper](https://download1.graphhopper.com/public/).
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under the
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
The two benchmark files [queries-de.json](../bench/queries-de.json) and [queries-eu.json](../bench/queries-eu.json)
are derived from those dumps and distributed under ODbL 1.0. The [generator](../bench/make-queries.mjs)
samples names, addresses and coordinates and creates prefixes, misspellings and alternate address formats.
The worldwide benchmark corpora in [bench/world-20261230/inputs/](../bench/world-20261230/inputs/)
(`queries.jsonl` and `reverse.jsonl`) are derived from OpenStreetMap (ODbL 1.0) and
[GeoNames](https://www.geonames.org/) (`cities500`, CC BY 4.0).

When serving results, credit OpenStreetMap and the sources you include.
Before sharing an index or offering a public service, review the ODbL provisions on attribution,
share-alike and access to derivative databases, along with the terms of each additional source.

## Building an index

Run these commands from the repository root after building the programs. Use separate data directories
for builds with different register sets. The builder includes every register file in the selected directory.

```sh
./build-index.sh europe/luxemburg lux lu
./build-index.sh planet world
```

A planet build includes every country. A regional build uses [countries.txt](../countries.txt) by default.
Pass `all` or comma-separated country codes as the third argument to override that filter.
The builder streams the compressed dump from a mirror and checks its checksum against a release listed by GraphHopper.
The mirror can lag behind the latest release. Check the import date in `/status`.

The builder writes `<name>.geo`, `<name>.countries.tsv` (counts) and `<name>.joins.tsv` (a sample of house matches)
in `$CAPILLARY_DATA/index`. A server can only open its own [index format](index-format.md).
Rebuild the index when the format version changes.

## Optional address registers

The December 2026 world build added about 239 million house numbers to the 273 million in the map.
Coverage varies by region. These additional sources are optional, including for a world build.

[fetch-addresses.sh](../fetch-addresses.sh) needs DuckDB with HTTPFS and spatial extensions, Node.js,
curl, jq, unzip and zstd. For countries that use OpenAddresses, set `OPENADDRESSES_TOKEN_FILE` to the
path of a file outside the repository containing your [account token](https://batch.openaddresses.io/profile).
The [source list](../tools/openaddresses.tsv) records the licence and attribution for each one.

```sh
# Example using the Overture release from the December benchmark
./fetch-addresses.sh 2026-12-16.0 all
./build-index.sh planet world
```

Replace `all` with country codes such as `fi,ee` for a smaller download. Without that argument the script
uses [countries.txt](../countries.txt). Updating a subset leaves previously downloaded countries in place.
The country-specific conversions are in [addresses.sql](../tools/addresses.sql).

Most addresses come from [Overture Maps](https://docs.overturemaps.org/guides/addresses/).
Consult the [attribution list](https://docs.overturemaps.org/attribution/) for the release you use.
The table lists additional sources. Greece and the rows below it come through OpenAddresses.

| Region | Source | Licence |
|---|---|---|
| Bavaria | [basemap.de](https://basemap.de), © GeoBasis-DE / BKG (include the source year) | CC BY 4.0 |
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
