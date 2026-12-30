# Capillary

Capillary is a self-hosted geocoder built with [Blood](https://github.com/anomalyco/blood).
It turns addresses and place names into coordinates, suggests matches as you type, and finds
nearby addresses from a point. It reads OpenStreetMap data from [Photon](https://github.com/komoot/photon)
dumps and can add house numbers from public address registers.

The server reads **one memory-mapped index file**. It needs no separate database or search service.
Version 0.13.0 adds a [house-number lookup](docs/index-format.md#house-numbers-in-broad-searches) for
broad address searches and returns freed search buffers to Linux immediately (`MALLOC_MMAP_THRESHOLD_=131072`).
**Rebuild older indexes** with the matching importer before upgrading the server.

In the [audited December 2026 worldwide benchmark](bench/world-20261230/REPORT.md) (4 dedicated vCPUs, full OSM planet, no swap, vs Photon 1.3.0, OpenGeocode 1.1.1, and GeoRS):

- **Throughput:** `200 req/s` sustainable (`p99 < 1 s`, verified over 3 min at `3.8 ms` p50) and `331 req/s` peak saturation — `4×`–`8×` faster sustainable throughput than Photon (`50/s`) and OpenGeocode (`25/s`).
- **Low-RAM operation:** `1.5 MiB` idle / `17.8 MiB` median process RAM (Anon RSS); serves the full planet in **`512 MiB`** RAM at `10 req/s` sustainable (`59 req/s` peak8) and **`4 GiB`** RAM at `50 req/s` (`167 req/s` peak8).
- **Disk footprint:** `15.7 GB` map-only OSM planet (`19.1 GB` with 512M register house numbers) — ~`6×` smaller than Photon (`98.6 GB`) and GeoRS (`87.5 GB`).

See the [full report](bench/world-20261230/REPORT.md), [methodology](bench/world-20261230/METHODOLOGY.md), [raw verified data](bench/world-20261230/README.md), and [historical results](docs/results.md).

## Quick start

Use x86-64 Linux with Docker Engine, Bash and curl. Run these commands from the repository root.
This example builds a small Luxembourg index from OpenStreetMap. It needs no account or API key.

```sh
docker build -t capillary-blood:0.0.23 container
./run.sh --net blood pkg fetch
./build-programs.sh
./build-index.sh europe/luxemburg lux lu
```

The [compiler image](container/Dockerfile) verifies the Blood download against a pinned SHA-256 checksum.
The build scripts keep downloaded packages, programs and indexes in `../capillary-data`.
To use another directory, export `CAPILLARY_DATA` as an absolute path before running the commands.

Start a local test server and look up a house.

```sh
url=$(bench/servers.sh ours lux)
curl -fsS "$url/status"
curl -fsSG "$url/geocode" --data-urlencode 'q=Rue de la Gare 5, Bettange-sur-Mess' --data 'limit=1'
```

The response is a GeoJSON feature collection. Each point lists **longitude first, then latitude**.
Check `properties.estimated` before using a result to confirm a house number. A value of `true`
means Capillary interpolated the position between known houses.

Stop the test container when you are done.

```sh
docker rm -f capillary-ours
```

## HTTP API

| Request | Use |
| --- | --- |
| `GET /autocomplete` or `GET /api` | Complete a partially typed address or place name |
| `GET /geocode` or `GET /structured` | Search a complete address as text or separate fields |
| `POST /batch` | Geocode up to 100 addresses in order |
| `GET /reverse` | Find houses and named places within 1 km of a point |
| `GET /api?postcode=4975&countrycode=LU` | Find the centre and bounds of a postcode |
| `GET /status` | Run a health check and read the map date, version and index counts |

The [API reference](docs/api.md) includes curl examples, filters, confidence scores and differences from Photon.

## Run your own service

Use `./build-index.sh planet world` to build a global index. The December build used about
11 GB of RAM during indexing. Allow additional disk space for temporary files and optional register downloads.
See [map and address data](docs/data.md) for regional builds, coverage and attribution.

From a clean Git checkout, `./build-image.sh` builds a server image tagged with the commit ID.
The [script](build-image.sh) includes a Docker example. Mount the index read-only and give UID 10001
a private writable state directory. Crash recovery files can contain raw queries. Keep that directory
out of public downloads and logs. See [operating the server](docs/api.md#operations).

## Development

Run `./run.sh blood test --release` after fetching the packages.
The [development guide](docs/development.md) covers the source tree, tests and benchmarks.
The [index format](docs/index-format.md) explains how Capillary stores and searches the data.

## Licence

Capillary's code is available under the [MIT licence](LICENSE).
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
The [map and benchmark data](docs/data.md) and [third-party components](docs/licenses/README.md)
have their own terms.
