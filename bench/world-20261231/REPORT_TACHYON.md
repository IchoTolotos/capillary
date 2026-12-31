# Capillary 0.13.0 vs Tachyon v0.2.21 — Audited Head-to-Head Worldwide Benchmark (Dec 31, 2026)

**Audit status:** Audited against raw trial artifacts (`world-20261231-tachyon` + `world-20261230`) and Tachyon `v0.2.21` source. All 25 trials (`19` Tachyon + `6` same-host Capillary parity) passed `SHA256SUMS`, `mincore == 0` cold cache before every container start, `memory.swap.current == 0` in every sample, `--cpuset-cpus 0-3`, read-only mounts, and exact marker-aligned `cpu_cores <= 4.0` (`max = 3.981`).

**Hardware & Isolation:** Dedicated Hetzner Cloud **CCX33** (Falkenstein, AMD EPYC-Milan, 8 dedicated vCPUs, 32 GiB RAM, local NVMe SSD, **zero swap**), booted from the saved benchmark snapshot. Both engines run pinned to 4 dedicated vCPUs (`0-3`) inside identical read-only Docker containers (`--cpuset-cpus 0-3`, `--memory` = `--memory-swap`), with the Go load generator (`load_v3`) pinned to cores `4-7`.

## Fairness & Methodology Notes

- **Engine builds & data:**
  - **Tachyon `v0.2.21`** (official static musl `x86_64` binary, SHA-256 `8cb77244...ad6ebe`), running all **220 prebuilt `v4` planet shards** from GHCR (`data_date: 2026-12-27`, **`12.26 GB` / `11.42 GiB`** on disk, `95,074,519` entries, `474,766,045` house numbers — GraphHopper weekly OSM export + national registers for AT/BE/CH/CZ/FR/HR/LU/SK + Overture Maps Addresses across 31 countries).
  - **Capillary `0.13.0`** (`world.geo` OSM-only `15.7 GB` from `261220`), alongside published `world-20261230` v3 results for Capillary (`+ registers`, `19.1 GB` / 512M houses), Photon `1.3.0`, OpenGeocode `1.1.1`, and GeoRS.
- **Why Tachyon's README (`3,625 req/s` in 8 GB, `757 req/s` in 2 GB) differs from unscoped global results here:**
  1. **Viewport-biased regional queries vs unscoped global queries:** Tachyon's own benchmark sends queries across 4 countries (`AT, DE, GR, JP`) **with `&lat=&lon=&zoom=` viewport coordinates**, routing each request to ~3.4 shards (~1.3 GB hot set). Our benchmark sends **unscoped global text queries** (`/api?q=...&limit=5`, no `lat`/`lon`, 90+ countries). Without a viewport hint, Tachyon checks `WordBloom` filters and faults dictionary B-trees across matching country shards (`239.1 MB/req` at `512 MiB`, `104.8 MB/req` at `2 GiB`), whereas Capillary resolves global queries in a single unified index (`7.5 MB/req` at `512 MiB`, `4.4 MB/req` at `2 GiB`). Once RAM reaches `8 GiB`, Tachyon's hot shard dictionaries fit in RAM and its `peak8` jumps **`6.6×`** (`37.3 → 247.2 req/s`, disk reads dropping to `2.6 MB/req`).
  2. **Cold cgroup page cache (`mincore == 0`):** Every trial drops OS page caches to `0` resident bytes before starting so 100% of `mmap` pages live inside the container's hard `--memory` limit (no pre-warmed external page cache).
  3. **4 dedicated vCPUs (`0-3`)** vs 8 threads (`0-7`).
- **Zero handicaps on Tachyon:**
  - `--workers 4` (4 vCPUs); stock `--io-workers 4`, stock `--warm` (cgroup-aware read-ahead capped at 85% of `memory.max`), stock `--expand-cache-mb 32`, stock `--answer-cache-mb 0` (zero response caching).
  - `--queue-ms` matched to client timeouts (`10000` closed-loop, `2000` open-loop — identical parity treatment to OpenGeocode's `--lookup-timeout-ms`), avoiding premature `250 ms` `503` shedding under tight RAM caps.
  - Readiness waited for `/health` HTTP `200` (`"ready": true`, `2.55 s` median unconstrained, `1.71 s` median at `512m`; Tachyon opens shards in `~0.78 s` and binds HTTP in `~1.0 s`, returning `503` on `/health` until `2.15 GB` of `level=0` sections warm).
  - Sustained (`tac-311-sustained`) and `peak16` timeouts: `89/89` timeouts in Tachyon's 3-min `400/s` sustained run occurred in seconds `0..3` while phase-2 background warming pulled the remaining `10.1 GB` from NVMe (`0` errors across the remaining `70,400` queries); `17–20` `10 s` timeouts in `peak16` reflect Tachyon's intentional `20 ms` LIFO queue discipline prioritizing live p50 latency under saturation.
  - Reverse geocoding used standard `&layer=house` (verified in source and data: Tachyon scored `96.72%` on named address nodes vs `95.98%` on unnamed nodes). Unicode `NFKC` normalization recovers `53` Taiwan Overture fullwidth-digit duplicates (`'１５８號'` vs `'158號'`), lifting Tachyon Reverse House `#1` norm from `96.1%` to **`97.0%`** (`98.4%` in OSM-only countries; Capillary unchanged at `98.8%`).
- **Cross-host parity disclosure (Dec 31 vs Dec 30 CCX33):** On the Dec 31 CCX33 node, Capillary (OSM) ran `+27.9%` faster on unconstrained `peak16` (`423.2` vs `330.9 req/s`) and cleared `step400` on a single 1-rep parity ladder (`p99 = 643.8 ms`, not 3-min sustained-tested), while RAM-capped `peak8` deltas at `512m / 1g / 2g / 4g` were `-3.9% / -6.5% / -17.5% / +26.8%` (`56.3 / 86.9 / 101.8 / 211.6` vs Dec 30 `58.6 / 92.9 / 123.4 / 166.8 req/s`). Both same-host (Dec 31) and published v3 (Dec 30) numbers are reported below; Dec 30 engines (`Capillary + reg`, `Photon`, `OpenGeocode`, `GeoRS`) ran on the ~22% slower CPU/core Dec 30 node.

## 1. Headline Summary (Unconstrained 32 GiB RAM · 4 Dedicated vCPUs · Unscoped World Queries)

| Metric | Capillary (OSM) *(Dec 31 parity / v3)* | Capillary (+ reg) *(v3)* | Tachyon `v0.2.21` *(Dec 31)* | Photon 1.3.0 *(v3)* | OpenGeocode 1.1.1 *(v3)* | GeoRS *(v3)* |
|---|---:|---:|---:|---:|---:|---:|
| **Max sustainable open-loop (≥99% ok, p99 < 1 s, 3-rep + 3-min sustained)** | **200 req/s** *(Dec 31 1-rep ladder: 400/s, p99 644 ms, un-sustained)* | **100 req/s** *(ok99: 200/s)* | **400 req/s** *(3/3 ladders + 3-min sustained)* | **50 req/s** | **25 req/s** | **< 1 req/s** *(ok99: 5/s)* |
| **Closed-loop peak saturation (`peak16`, 4 vCPUs)** | **423.2 req/s** *(v3: 330.9/s)* | **320.7 req/s** | **499.3 req/s** *(LIFO: 17–20 timeouts/15k)* | **60.4 req/s** | **49.0 req/s** | **24.1 req/s** |
| **Forward latency p50 / p95 / p99 (@25 req/s)** | **2.4** / 89.2 / 221.9 ms *(v3: 3.1 / 100.1 / 321.0)* | 3.7 / 109.5 / 383.3 ms | 4.6 / **19.9 / 31.3 ms** | 16.6 / 94.0 / 174.4 ms | 31.9 / 237.8 / 576.3 ms | — |
| **Forward latency p50 / p95 / p99 (@200 req/s)** | **2.5** / 138.4 / 312.6 ms *(v3: 4.3 / 259.6 / 718.4)* | — | 4.3 / **22.1 / 39.7 ms** | — | — | — |
| **Forward latency p50 / p95 / p99 (@400 req/s)** | 23.7 / 401.1 / 643.8 ms *(n=1)* | — | **6.4 / 30.8 / 64.0 ms** | — | — | — |
| **3-min sustained latency p50 / p95 / p99** | 3.8 / 205.5 / 450.1 ms *(@200/s, 35999/36000, v3)* | 2.3 / 83.3 / 245.9 ms *(@100/s)* | 6.8 / 34.9 / 90.8 ms *(@400/s, 71911/72000; 0 err sec 4–179)* | 22.4 / 258.9 / 467.4 ms *(@50/s)* | 30.2 / 228.4 / 590.0 ms *(@25/s)* | 15.9 / 397.6 / 1418.3 ms *(@1/s)* |
| **Reverse latency p50 / p99 (6k world pts @100/s)** | 1.5 / **4.5 ms** *(v3)* | 1.4 / 4.7 ms | **1.4** / 6.5 ms | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms |
| **Cold start to ready** | **0.64 s** *(v3: 0.79 s)* | 0.80 s | 2.55 s *(HTTP ~1.0 s; warms 2.15 GB)* | 6.39 s | 22.57 s | 2.56 s |
| **Process Anon RSS (idle / median / max peak, excl. `houses`)** | **1.5 / 17.8** / 222 MiB *(v3; Dec 31: 1.5 / 20.3 / 220)* | 2.1 / 18.8 / 402 MiB | 2.2 / 77.4 / **93.7 MiB** | 419 / 990 / 2024 MiB | 311 / 470 / 780 MiB | 622 / 667 / 710 MiB |
| **Peak total container RAM (incl. page cache)** | 12.15 GiB *(v3: 12.24)* | 14.04 GiB | **11.57 GiB** | 29.75 GiB | 15.45 GiB | 7.19 GiB |
| **Minimum RAM sustaining ≥5 req/s (`p99 < 1 s`)** | **512 MiB** | 1 GiB | 4 GiB *(25/s)* | 1 GiB | 4 GiB | Did not hold 5/s |
| **Serving index size on disk** | 15.7 GB *(1 file, OSM)* | 19.1 GB *(1 file, 512M houses)* | **12.26 GB** *(220 shards, 475M houses)* | 98.6 GB | 15.5 GB *(pack.ogp)* | 87.5 GB |

## 2. Tight RAM Caps (Hard cgroup v2 `--memory` = `--memory-swap`, Zero Swap, Same CCX33 Host)

| RAM Cap | Capillary (OSM) `peak8` *(same host)* | Tachyon `v0.2.21` `peak8` *(same host)* | Speedup (Cap / Tac) | Capillary Disk Read / Req | Tachyon Disk Read / Req | Tachyon Open-Loop (`p99<1s` / `<2s`) | Capillary v3 Open-Loop (`p99<1s` / `<2s`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **512 MiB** | **56.3 req/s** *(p50 18.8 ms)* | 10.0 req/s *(ok p50 365.7 ms; all 373.9 ms)* | **5.6×** | **7.5 MB/req** | 239.1 MB/req | `<1/s` / `2/s` | **10/s** / 10/s |
| **1 GiB** | **86.9 req/s** *(p50 15.8 ms)* | 13.6 req/s *(p50 329.0 ms)* | **6.4×** | **5.6 MB/req** | 169.3 MB/req | `<1/s` / `5/s` | **5/s** / 25/s |
| **2 GiB** | **101.8 req/s** *(p50 14.2 ms)* | 20.4 req/s *(p50 221.9 ms)* | **5.0×** | **4.4 MB/req** | 104.8 MB/req | `<1/s` / `10/s` | **10/s** / 50/s |
| **4 GiB** | **211.6 req/s** *(p50 6.4 ms)* | 37.3 req/s *(p50 121.6 ms)* | **5.7×** | **2.3 MB/req** | 41.5 MB/req | `25/s` / `25/s` | **50/s** / 50/s |
| **8 GiB** | — *(already 212/s at 4 GiB)* | **247.2 req/s** *(p50 17.5 ms)* | — | — | 2.6 MB/req | **200/s** / 200/s | — |

## 3. Worldwide Search & Reverse Accuracy (12,000 Stratified Queries + 6,000 Reverse Points — Hardware-Independent, Consistent `ROUND_HALF_UP`)

| Category | `n` | Capillary (OSM) | Capillary (+ reg) | Tachyon `v0.2.21` | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Overall Top-1 / Top-5** | 12,000 | **70.4% / 80.1%** | 69.8% / 79.6% | 66.5% / 75.3% | 64.7% / 74.8% | 65.7% / 74.0% | 64.2% / 74.9% |
| **Full Address #1 / Top-5 (≤100 m)** | 4,363 | 97.5% / 98.2% | 97.1% / 98.2% | 92.4% / 94.3% | **98.1%** / 99.4% | 95.3% / 97.2% | 97.8% / **99.5%** |
| **House #1 (raw / norm)** | 4,363 | 96.5% / 97.1% | 96.2% / 96.8% | 90.4% / 91.2% | **97.4%** / — | 91.7% / 94.1% | 97.1% / — |
| **Prefix Autocomplete #1 / Top-5** | 1,455 | **47.0% / 67.6%** | 43.2% / 63.2% | 29.8% / 41.6% | 40.3% / 57.0% | 42.3% / 56.6% | 34.3% / 50.0% |
| **Prefix Autocomplete House Top-5** | 1,455 | **66.7%** | 62.3% | 40.6% | 56.5% | 56.4% | 48.6% |
| **Town #1 / Top-5** | 2,908 | **77.6%** / 86.8% | **77.6%** / 86.8% | 77.4% / **87.8%** | 70.5% / 85.7% | 73.3% / 83.7% | 66.0% / 81.2% |
| **Town-Prefix #1 / Top-5** | 1,455 | 21.9% / **48.5%** | 21.9% / **48.6%** | **23.5%** / 42.5% | 21.2% / 37.5% | 15.5% / 31.3% | 22.3% / 41.0% |
| **Typo #1 / Top-5** | 1,455 | **64.5%** / 76.4% | **64.5%** / 76.4% | 63.5% / **78.7%** | 37.5% / 53.1% | 51.3% / 63.4% | 48.0% / 66.6% |
| **Korean #1 / Top-5** | 271 | **86.3% / 93.4%** | **86.3% / 93.4%** | 85.6% / 91.5% | 80.4% / 87.5% | 79.7% / 85.6% | 80.1% / 87.1% |
| **Reverse House #1 (raw / norm)** | 6,000 | 98.3% / 98.8% | 98.3% / 98.8% | 94.9% / 96.1% *(NFKC: 97.0%; OSM-only: 98.4%)* | 98.1% / 98.8% | **98.8% / 99.6%** | 91.3%† |
| **Reverse House Top-5 (raw / norm)** | 6,000 | 98.8% / 99.6% | 98.8% / 99.6% | 98.2% / 99.1% | 98.9% / **99.8%** | **99.3% / 99.8%** | — |
