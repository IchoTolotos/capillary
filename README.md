# Capillary

Capillary is a self-hosted geocoder built with [Blood](https://github.com/anomalyco/blood).
It turns addresses and place names into coordinates, suggests matches as you type, and finds
nearby addresses from a point.

The server reads **one memory-mapped index file** — zero runtime dependency on Photon, Java, OpenSearch,
or any external database. At build time, the importer reads OpenStreetMap data from GraphHopper's
[Photon JSONL dumps](https://download1.graphhopper.com/public/) and can merge house numbers from
public address registers.

## Benchmarks (Full Worldwide OSM Planet)

**[Full Report (Tables 1–4)](bench/world-20261230/REPORT.md)** · **[Methodology](bench/world-20261230/METHODOLOGY.md)** · **[Raw Verified Data (85 trials, SHA-256)](bench/world-20261230/README.md)** · **[Earlier Results](docs/results.md)**

Measured on a dedicated Hetzner Cloud CCX33 (4 dedicated AMD EPYC Milan vCPUs per engine, 4 for the Go load generator, local NVMe SSD, **zero swap**, verified cold starts via `mincore == 0`). All engines serve the full worldwide OpenStreetMap planet against the exact same frozen 90+-country corpora.

| Metric (4 dedicated vCPUs, full OSM planet) | Capillary 0.13.0 (OSM) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS (`d47fdc1`) |
|---|---:|---:|---:|---:|
| **Sustainable open-loop throughput** *(≥99% ok, p99 < 1 s)* | **200 req/s** | 50 req/s | 25 req/s | < 1 req/s *(5/s <2 s)*¹ |
| **Closed-loop peak saturation** *(16 concurrent)* | **330.9 req/s** | 60.4 req/s | 49.0 req/s | 24.1 req/s |
| **Forward latency p50** *(@25 req/s)* | **3.1 ms** | 16.6 ms | 31.9 ms | — *(15.9 ms @1/s)* |
| **Reverse latency p50 / p99** *(6,000 world pts)* | **1.5 / 4.5 ms** | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms |
| **Cold start to ready** | **0.79 s** | 6.39 s | 22.57 s | 2.56 s |
| **Process RAM (Anon RSS: idle / median)** | **1.5 / 17.8 MiB** | 419 / 990 MiB | 311 / 470 MiB | 622 / 667 MiB |
| **Min RAM cap sustaining ≥5 req/s** *(zero swap)* | **512 MiB** | 1 GiB | 4 GiB | — |
| **Peak throughput in 512 MiB / 4 GiB RAM** *(peak8, zero swap)* | **59 / 167 req/s** | 4 / 16 req/s | 4 / 45 req/s | — / 19 req/s |
| **World serving index size on disk** | 15.7 GB | 98.6 GB | **15.5 GB** *(pack.ogp)* | 87.5 GB |
| **Full address house #1** *(normalized, ≤100 m)* | 97.13% | **97.36%** | 94.13% | 97.09% |
| **Autocomplete prefix house Top-5** | **66.67%** | 56.49% | 56.43% | 48.59% |
| **Typo tolerance Top-5** *(1 deleted char)* | **76.43%** | 53.13% | 63.44% | 66.60% |
| **Town / city #1** *(≤5 km)* | **77.58%** | 70.50% | 73.35% | 65.99% |

- **Low-RAM highlight:** Serving the full planet in **`512 MiB` RAM** (zero swap), Capillary reaches **`59 req/s`** (`peak8`) — faster than both Photon (**`40 req/s`**) and OpenGeocode (**`46 req/s`**) in **`16 GiB` RAM** (32× more RAM).
- **With open national address registers:** Capillary (+ registers, `512M` house numbers, `19.1 GB` index) sustains `100 req/s` (`320.7 req/s` peak16) and is reported in its own column in the [full report](bench/world-20261230/REPORT.md).
- ¹ *GeoRS is fast at the median (`15.9 ms` on `0.14` CPU cores at `1/s`), but `3.3%–4.4%` of unscoped global town/typo/prefix queries fan out across its 218 partitions with `1.0–9.4 s` service times even at idle, preventing `p99 < 1 s`. See [Fairness & Audit Notes](bench/world-20261230/REPORT.md#fairness--audit-notes).*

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

Use `./build-index.sh planet world` to build a global index. Expect ~10–12 GB of RAM (~35 min) for
a map-only planet build (`15.7 GB` final index) and up to ~18–22 GB of RAM when merging all 41
optional address registers (`19.1 GB` final index; `build-index.sh` caps the builder container at
22 GB). Allow extra temporary disk space during indexing. See [map and address data](docs/data.md)
for regional builds, coverage and attribution.

> [!NOTE]
> Version 0.13.0 uses index format 13 (adding a [house-number lookup](docs/index-format.md#house-numbers-in-broad-searches)
> for broad address searches). **Rebuild older indexes** with the matching importer before upgrading the server.

From a clean Git checkout, `./build-image.sh` builds a minimal server image tagged with the commit ID
(with `MALLOC_MMAP_THRESHOLD_=131072` and `MALLOC_TRIM_THRESHOLD_=131072` baked in so freed search
buffers return immediately to Linux). Run it with the index mounted read-only and a private state
directory writable by UID `10001` (`serve.sh` starts 2 processes × `<loops>` workers — e.g. `2` for
4 vCPUs):

```sh
docker run -d --restart unless-stopped -p 127.0.0.1:2322:2322 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --memory 4g --memory-swap 4g \
  -v "$PWD/index:/index:ro" -v "$PWD/state:/state" \
  capillary:<commit> /index/world.geo 2
```

Crash recovery files in `/state` can contain raw queries; keep that directory out of public downloads
and logs. See [operating the server](docs/api.md#operations).

## Development

Run `./run.sh blood test --release` after fetching the packages.
The [development guide](docs/development.md) covers the source tree, tests and benchmarks.
The [index format](docs/index-format.md) explains how Capillary stores and searches the data.

## Licence

Capillary's code is available under the [MIT licence](LICENSE).
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
The [map and benchmark data](docs/data.md) and [third-party components](docs/licenses/README.md)
have their own terms.
