# Capillary

Capillary is a self-hosted geocoder built with [Blood](https://github.com/anomalyco/blood).
It turns addresses and place names into coordinates, suggests matches as you type, and finds
nearby addresses from a point. It reads OpenStreetMap data from [Photon](https://github.com/komoot/photon)
dumps and can add house numbers from public address registers.

The server reads **one memory-mapped index file**. It needs no separate database or search service.
A December 2026 world build with 512 million house numbers produced an **18.5 GB** file.
Linux caches the pages it reads, so resident memory varies with traffic and the available RAM.
In a [short Linux load test](docs/results.md#world-index-on-linux), the two server processes together
peaked at 2.37 GiB of proportional set size (PSS) under load. Most of it came from the mapped index.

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
