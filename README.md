# Capillary

Capillary is a self-hosted geocoder built with [Blood](https://github.com/anomalyco/blood).
It turns addresses and place names into coordinates, suggests matches as you type, and finds
nearby addresses from a point.

The server reads **one memory-mapped index file** — zero runtime dependency on Photon, Java, OpenSearch,
or any external database. At build time, the importer reads OpenStreetMap data from GraphHopper's
[Photon JSONL dumps](https://download1.graphhopper.com/public/) and can merge house numbers from
public address registers.

## Benchmarks (Full Worldwide OSM Planet)

**[Full Report (Capillary 0.14.0 vs Tachyon & All Engines)](bench/world-20261231/REPORT.md)** · **[Methodology](bench/world-20261230/METHODOLOGY.md)** · **[Raw Verified Data (43 Dec 31 + 85 Dec 30 trials, SHA-256)](bench/world-20261231/README.md)** · **[Earlier Results](docs/results.md)**

Measured on a dedicated Hetzner Cloud CCX33 (4 dedicated AMD EPYC-Milan vCPUs per engine, 4 for the Go load generator, local NVMe SSD, **zero swap**, verified cold starts via `mincore == 0`). All engines serve the full worldwide OpenStreetMap planet against the exact same frozen 90+-country corpora. Capillary `0.14.0`, Capillary `0.13.0` parity, and Tachyon `v0.2.21` ran on the **exact same Dec 31 CCX33 host**; Photon, OpenGeocode, and GeoRS are from the Dec 30 CCX33 `v3` run (~22% slower per core; full disclosure in the [report](bench/world-20261231/REPORT.md#mandatory-audit-disclosures--methodology-notes)).

| Metric (4 dedicated vCPUs, full OSM planet) | **Capillary 0.14.0** *(OSM)* | Tachyon `v0.2.21` | Photon 1.3.0 *(v3)* | OpenGeocode 1.1.1 *(v3)* | GeoRS *(v3)* |
|---|---:|---:|---:|---:|---:|
| **Sustainable open-loop throughput** *(cold 3-min, ≥99% ok, p99 < 1 s)* | **600 req/s**¹ | 400 req/s | 50 req/s | 25 req/s | < 1 req/s *(5/s <2 s)*² |
| **Closed-loop peak saturation** *(16 concurrent)* | **822.1 req/s** | 499.3 req/s | 60.4 req/s | 49.0 req/s | 24.1 req/s |
| **Forward latency p50** *(@25 / @400 req/s)* | **1.6 / 1.5 ms** | 4.6 / 6.4 ms | 16.6 / — ms | 31.9 / — ms | — *(15.9 ms @1/s)* |
| **Forward latency p99** *(@25 / @400 req/s)* | 65.8 / 163.2 ms | **31.3 / 64.0 ms** | 174.4 / — ms | 576.3 / — ms | — |
| **Reverse latency p50 / p99** *(6,000 world pts @100/s)* | **0.98 / 3.14 ms** | 1.4 / 6.5 ms | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms |
| **Cold start to ready** | **0.64 s** | 2.55 s | 6.39 s | 22.57 s | 2.56 s |
| **Process RAM (Anon RSS: idle / med / quality peak)** | **1.6 / 20.5 / 65.8 MiB** | 2.2 / 77.4 / 93.7 MiB | 419 / 990 / 2,024 MiB | 311 / 470 / 780 MiB | 622 / 667 / 710 MiB |
| **Min RAM cap sustaining ≥25 req/s** *(p99 < 1 s, zero swap)* | **512 MiB** | 4 GiB | 4 GiB | — | — |
| **Peak throughput in 512 MiB / 1 GiB / 4 GiB RAM** *(peak8, zero swap)* | **94 / 150 / 301 req/s** | 10 / 14 / 37 req/s *(8G: 247/s)* | 4 / 8 / 16 req/s | 4 / 16 / 45 req/s | — / 3 / 19 req/s |
| **World serving index size on disk** | 15.72 GB *(1 file)* | **12.26 GB** *(220 shards)* | 98.6 GB | 15.5 GB *(pack.ogp)* | 87.5 GB |
| **Overall accuracy Top-1 / Top-5** *(12,000 queries)* | **71.39% / 81.00%** | 66.5% / 75.3% | 64.7% / 74.8% | 65.7% / 74.0% | 64.2% / 74.9% |
| **Full address #1 / house #1** *(normalized, ≤100 m)* | **98.51% / 98.37%** | 92.4% / 91.2% | 98.1% / 97.4% *(raw)* | 95.3% / 94.1% | 97.8% / 97.1% *(raw)* |
| **Autocomplete prefix house Top-5** *(normalized)* | **67.90%** | 40.6% | 56.5% | 56.4% | 48.6% |
| **Typo tolerance #1 / Top-5** *(1 deleted char)* | **65.22%** / 77.39% | 63.5% / **78.7%** | 37.5% / 53.1% | 51.3% / 63.4% | 48.0% / 66.6% |
| **Town / city #1 / Top-5** *(≤5 km)* | **78.34%** / 87.62% | 77.4% / **87.8%** | 70.5% / 85.7% | 73.3% / 83.7% | 66.0% / 81.2% |
| **Reverse house #1** *(normalized, 6,000 world pts)* | **99.55%** *(5,973/6k)* | 96.1% *(NFKC 97.0%)* | 98.8% | **99.55%** *(5,973/6k)* | 91.3% |

- **Low-RAM highlight:** Serving the full planet in **`4 GiB` RAM** (zero swap), Capillary `0.14.0` reaches **`300.8 req/s`** (`peak8`, `p50 = 6.3 ms`) — **`8.1×` faster than Tachyon at `4 GiB`** (`37.3 req/s`) and **`+21.7%` faster than Tachyon at `8 GiB`** (`247.2 req/s`, `p50 = 17.5 ms`). In **`1 GiB` RAM**, Capillary reaches **`149.9 req/s`** (`11.0×` Tachyon `13.6 req/s`) and sustains **`100 req/s`** open-loop (`p99 = 721 ms`).
- **With open national address registers:** Capillary (+ registers, `512M` house numbers, `19.1 GB` index) is reported in its own column in the [Dec 30 report](bench/world-20261230/REPORT.md).
- ¹ *At `600 req/s` from a cold page cache, `468` client drops + `1` timeout occur during seconds `1..5` while asynchronous `MADV_WILLNEED` warming caches the `15.72 GB` file (`6.74 s`), followed by `0` drops/timeouts across seconds `6..179` (`99.56%` overall, `all_p99 = 711 ms`; last 120 s: `99.997%`, `p50 = 11.8 ms`, `p99 = 353 ms`). At `400 req/s` cold-start: `99.999%` (`0` drops, `all_p50 = 1.6 ms`, `all_p99 = 244 ms`).*
- ² *GeoRS is fast at the median (`15.9 ms` on `0.14` CPU cores at `1/s`), but `3.3%–4.4%` of unscoped global town/typo/prefix queries fan out across its 218 partitions with `1.0–9.4 s` service times even at idle, preventing `p99 < 1 s`. See [Fairness & Audit Notes](bench/world-20261230/REPORT.md#fairness--audit-notes).*

## Quick start

Use x86-64 Linux with Blood `0.0.30` (or Docker Engine), Bash and curl. Run these commands from the repository root.
This example builds a small Luxembourg index from OpenStreetMap. It needs no account or API key.

```sh
# With a local Blood 0.0.30 install (no Docker daemon needed for compilation):
(cd src && blood pkg fetch)
./build-programs.sh

# Or inside the pinned compiler container (buildable with bpack or Docker):
# bpack build -t capillary-blood:0.0.30 container   # or: docker build -t capillary-blood:0.0.30 container
# ./run.sh --net blood pkg fetch
# CAPILLARY_USE_DOCKER=1 ./build-programs.sh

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
> Capillary uses index format 14 (see [index format](docs/index-format.md)). **Rebuild older indexes** with the matching importer before upgrading the server.

From a clean Git checkout, `./build-image.sh` builds a minimal OCI server image tagged with the
commit ID using [bpack](https://github.com/anomalyco/bpack) by default (no Docker daemon required;
falls back to Docker if `bpack` is not installed, or set `CAPILLARY_BUILDER=docker`). Pass extra
`bpack` flags directly — e.g. `./build-image.sh -o type=oci,dest=capillary.tar` to export an OCI
archive (loadable via `docker load < capillary.tar` or `podman load < capillary.tar`), or `--push`
to publish to a registry. `MALLOC_MMAP_THRESHOLD_=131072` and `MALLOC_TRIM_THRESHOLD_=131072` are
baked in so freed search buffers return immediately to Linux. Run it with the index mounted
read-only and a private state directory writable by UID `10001` (`serve.sh` starts 2 processes ×
`<loops>` workers — e.g. `2` for 4 vCPUs):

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
