# Worldwide Geocoder Benchmark (Publishable Results · Dec 30, 2026 · v3 Audited)

**Hardware & Isolation:** Dedicated Hetzner Cloud CCX33 (Falkenstein, AMD EPYC Milan, 8 dedicated vCPUs, 32 GiB RAM, local NVMe SSD, **no swap**). Every engine is pinned to 4 dedicated vCPUs (`0-3`) and the Go load generator to `4-7`. Before every container start, OS page cache residency is verified at `0` bytes via `mincore`. All trials are SHA-256 checksummed and auditable.

## Table 1: Headline Summary (Worldwide Planet · 4 Dedicated vCPUs)

| Metric | Capillary (OSM) | Capillary (+ registers) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|
| **Max sustainable open-loop throughput (≥99% ok, p99 < 1 s)** | **200 req/s** | **100 req/s** *(≥99% ok <2 s: 200/s)* | **50 req/s** | **25 req/s** | **< 1 req/s** *(≥99% ok <2 s: 5/s)* |
| **Closed-loop peak saturation (16 concurrent, 4 vCPUs)** | **330.9 req/s** *(3.72 cores)* | **320.7 req/s** *(3.68 cores)* | **60.4 req/s** *(3.92 cores)* | **49.0 req/s** *(3.99 cores)* | **24.1 req/s**‡ *(2.84 cores)* |
| **Forward search latency p50 / p95 / p99 (@25 req/s)** | 3.1 / 100.1 / 321.0 ms | 3.7 / 109.5 / 383.3 ms | 16.6 / 94.0 / 174.4 ms | 31.9 / 237.8 / 576.3 ms | Did not hold 25/s |
| **Sustained 3-min search latency p50 / p95 / p99** | 3.8 / 205.5 / 450.1 ms *(@200/s, 35999/36000 ok)* | 2.3 / 83.3 / 245.9 ms *(@100/s, 17998/18000 ok)* | 22.4 / 258.9 / 467.4 ms *(@50/s, 9000/9000 ok)* | 30.2 / 228.4 / 590.0 ms *(@25/s, 4481/4500 ok)* | 15.9 / 397.6 / 1418.3 ms *(@1/s, 180/180 ok)* |
| **Reverse latency p50 / p99 (6,000 world pts, warmed)** | 1.5 / 4.5 ms | 1.4 / 4.7 ms | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms† |
| **Cold start to ready** | 0.79 s | 0.80 s | 6.39 s | 22.57 s | 2.56 s |
| **Address #1 accuracy (≤100 m)** | 97.48% | 97.13% | 98.05% | 95.30% | 97.80% |
| **House #1 / Top-5 accuracy** | 96.52% *(norm: 97.13%)* / 97.23% *(norm: 97.87%)* | 96.17% *(norm: 96.79%)* / 97.18% *(norm: 97.80%)* | 97.36% / 98.88% | 91.75% *(norm: 94.13%)* / 93.08% *(norm: 96.03%)* | 97.09% / 98.88% |
| **Autocomplete prefix house Top-5** | 66.67% | 62.27% | 56.49% | 56.43% | 48.59% |
| **Reverse house #1 accuracy (≤100 m)** | 98.25% | 98.28% | 98.10% | 98.77% | 91.33% *(unnamed: 99.23%)*† |
| **Process RAM (Anon RSS: idle / median / max peak)** | 1.5 MiB idle / 17.8 MiB med *(max peak 222 MiB)* | 2.1 MiB idle / 18.8 MiB med *(max peak 402 MiB)* | 419.2 MiB idle / 989.7 MiB med *(max peak 2024 MiB)* | 311.1 MiB idle / 469.7 MiB med *(max peak 780 MiB)* | 622.1 MiB idle / 666.8 MiB med *(max peak 710 MiB)* |
| **Total peak container RAM (unconstrained, incl. cache)** | 12.24 GiB | 14.04 GiB | 29.75 GiB | 15.45 GiB | 7.19 GiB |
| **Minimum container RAM sustaining ≥5 req/s (p99 < 1 s)** | 512 MiB | 1 GiB | 1 GiB | 4 GiB | Did not hold 5/s *(p99 < 1 s)* |
| **World serving index size on disk** | 15.7 GB | 19.1 GB | 98.6 GB | 15.5 GB *(pack.ogp)* | 87.5 GB |
| **World index build / stage time** | 35 min (build) | Off-VM (512M houses) | 20 min (prebuilt unpack) | 2h 33m (build) | 9h 32m (build) |

## Table 2: Memory Superiority — Running the Whole Planet Under Tight RAM Caps (No Swap)

> Hard Docker cgroup v2 `--memory` = `--memory-swap` limits (zero swap). Photon is given fair scaled JVM heaps (`-Xmx256m` at 512 MiB, `512m` at 1 GiB, `1g` at 2 GiB, `2g` at 4 GiB, `4g` at 8 GiB, `8g` at 16 GiB). OpenGeocode uses `--lookup-timeout-ms 2000` matching `fastClient`'s 2 s open-loop timeout across all engines. Each cell uses the **same** primary metric as Table 1: **sustainable open-loop rate (≥99% ok, p99 < 1 s)** *(with ≥99% ok `<2 s` shown in italics when higher)* · **all-request `p50` at 5/s** (timeouts counted as `>2000 ms`, no survivor bias) · **isolated `peak8` QPS** (`‡` = GeoRS v2 carry-over).

| RAM cap | Capillary (OSM) | Capillary (+ registers) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|
| **512M** | **10 req/s** (8.7 ms p50 · peak8 59/s) | **2 req/s** *(ok99: 5/s)* (12.9 ms p50 · peak8 64/s) | **<1 req/s** (>2000 ms p50 · peak8 4/s) | **<1 req/s** (1251.4 ms p50 · peak8 4/s) | — *(idle RSS 622 MiB > 512 MiB)* |
| **1G** | **5 req/s** *(ok99: 25/s)* (8.5 ms p50 · peak8 93/s) | **10 req/s** *(ok99: 25/s)* (12.8 ms p50 · peak8 73/s) | **5 req/s** (115.1 ms p50 · peak8 8/s) | **1 req/s** *(ok99: 5/s)* (265.4 ms p50 · peak8 16/s) | **<1 req/s** (>2000 ms p50 · peak8 3/s‡) |
| **2G** | **10 req/s** *(ok99: 50/s)* (4.5 ms p50 · peak8 123/s) | **10 req/s** *(ok99: 50/s)* (5.6 ms p50 · peak8 119/s) | **10 req/s** (78.1 ms p50 · peak8 12/s) | **<1 req/s** *(ok99: 25/s)* (82.9 ms p50 · peak8 33/s) | **<1 req/s** *(ok99: 2/s)* (217.5 ms p50 · peak8 7/s‡) |
| **4G** | **50 req/s** (3.8 ms p50 · peak8 167/s) | **25 req/s** *(ok99: 50/s)* (4.2 ms p50 · peak8 154/s) | **10 req/s** (55.7 ms p50 · peak8 16/s) | **25 req/s** (64.8 ms p50 · peak8 45/s) | **<1 req/s** *(ok99: 5/s)* (23.1 ms p50 · peak8 19/s‡) |
| **8G** | — | — | **25 req/s** (35.9 ms p50 · peak8 24/s) | **25 req/s** (64.5 ms p50 · peak8 46/s) | — |
| **16G** | — | — | **25 req/s** (23.7 ms p50 · peak8 40/s) | **25 req/s** (63.7 ms p50 · peak8 46/s) | — |

## Table 3: Search Quality Breakdown (12,000 Stratified World Queries + 6,000 Reverse · Un-overloaded)

> Closed-loop concurrency 4, **10 s query timeout for every engine** (OpenGeocode run with `--lookup-timeout-ms 10000`), zero client overload. Exact same 12,000 stratified forward queries (90+ countries/territories) and 6,000 reverse points verified identical by SHA-256 across every engine.

| Query category | Capillary (OSM) | Capillary (+ registers) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|
| **Full address #1 (≤100 m)** | 97.48% | 97.13% | 98.05% | 95.30% | 97.80% |
| **Full address house #1** | 96.52% *(norm: 97.13%)* | 96.17% *(norm: 96.79%)* | 97.36% | 91.75% *(norm: 94.13%)* | 97.09% |
| **Full address house Top-5** | 97.23% *(norm: 97.87%)* | 97.18% *(norm: 97.80%)* | 98.88% | 93.08% *(norm: 96.03%)* | 98.88% |
| **South Korea house #1** | 89.11% *(norm: 96.53%)* | 89.11% *(norm: 96.53%)* | 88.12% *(norm: 88.61%)* | 88.12% *(norm: 95.54%)* | 88.61% |
| **Town / city #1 (≤5 km)** | 77.58% | 77.58% | 70.50% | 73.35% | 65.99% |
| **Typo tolerance Top-5 (1 deleted char)** | 76.43% | 76.43% | 53.13% | 63.44% | 66.60% |
| **Autocomplete prefix house Top-5** | 66.67% | 62.27% | 56.49% | 56.43% | 48.59% |
| **Synthetic miss false positives (lower = better)** | 0.00% | 0.00% | 0.00% | 14.01% | 0.00% |
| **Reverse geocoding house #1 (≤100 m)** | 98.25% | 98.28% | 98.10% | 98.77% | 91.33% *(unnamed: 99.23%)*† |
| **Incomplete / truncated responses (of 12,000)** | 1 | 1 | 0 | 0 | 0 |
| **Errors / timeouts (10 s limit, of 12,000)** | 0 | 0 | 0 | 1 *(1 client >10 s)* | 1 *(1 client >10 s)* |

## Table 4: System Requirements, Footprint & CPU Efficiency

| Dimension | Capillary (OSM) | Capillary (+ registers) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|
| **Runtime & dependencies** | Single native binary (Blood), zero services | Single native binary (Blood), zero services | JVM (Java 21) + embedded OpenSearch/Lucene | Native binary (Rust) | Native binary (Rust) |
| **Read-only immutable index?** | Yes (`mmap` RO) | Yes (`mmap` RO) | No (writes Lucene state/locks) | Yes (`mmap` RO) | Yes (218 partitions) |
| **Recommended RAM (planet)** | 2–4 GB *(tested down to 512 MiB)* | 2–4 GB *(tested down to 512 MiB–1 GiB)* | 64 GB recommended *(runs in 1–16 GiB w/ scaled heap; 98.6 GB disk)* | 4–16 GB *(holds 25/s in 4 GiB; preloads full 15.5 GB pack when RAM > 16 GiB)* | ~1–4 GB RAM *(vendor docs ~1 GB; 87.5 GB disk)* |
| **Minimum viable Hetzner server** | Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo) | Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo) | Hetzner CX32/CPX31 + volume or CCX33 (~€12–50+/mo; disk-bound at 98.6 GB) | Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo; 15.5 GB pack) | Hetzner CX22 + 100 GB volume or CX32/CPX31 (~€9–16/mo; disk-bound at 87.5 GB) |
| **CPU cores used @ 25 req/s (of 4 vCPUs)** | 0.29 cores | 0.34 cores | 1.51 cores | 1.57 cores | — |
| **CPU cores used @ 50 req/s (of 4 vCPUs)** | 0.46 cores | 0.52 cores | 2.66 cores | 3.64 cores | — |
| **CPU cores used @ 100 req/s (of 4 vCPUs)** | 0.77 cores | 0.88 cores | 3.86 cores | — | — |
| **CPU cores used during 3-min sustained** | 1.37 cores | 0.80 cores | 2.67 cores | 1.58 cores | 0.14 cores |

## Fairness & Audit Notes

- **Identical corpora verified:** SHA-256 of sorted query IDs matches across all engines for both the 12,000-query stratified `quality` pass and the 6,000-point `houses` reverse pass.
- **Cold-start parity:** Every trial verified `0` resident index bytes via `mincore` before container startup and `0` swap usage throughout.
- **Why GeoRS shows `< 1 req/s` under `p99 < 1 s` (tail-latency SLO, not CPU saturation):** GeoRS is fast at the median (`14.7 ms` in `quality`, `15.9 ms` in 3-min `1/s` sustained using only `0.14` of 4 cores, `180/180` ok) and holds `5 req/s` under `< 2 s` and `24.1 req/s` closed-loop (`peak16`). However, `3.3%–4.4%` of unscoped worldwide town, typo, and short-prefix queries fan out across its 218 country partitions (`GlobalStats::doc_freq` over `MADV_RANDOM` mmaps) with single-query service times of `1.0–9.4 s` even at idle, preventing `p99 < 1 s` at any arrival rate.
- **Consistent sustainable definition (`≥99% ok, p99 < 1 s`):** Tables 1 and 2 use one identical primary threshold, cross-checked against the 3-minute sustained run so small-sample ladder steps (`n=30`) cannot masquerade as sustainable rates. Under the stricter `p99 < 250 ms` tier on the 30 s cold ladder, Photon holds `25 req/s` (`p99 = 174 ms`) while Capillary holds `10 req/s` (`step25 p99 = 321 ms`, though `p50 = 3.1 ms` vs Photon's `16.6 ms`); both latency distributions at `25 req/s` are shown directly in Table 1. Single-seed (`n=1`) `memcap` boundary variance around `p99 ≈ 1 s` accounts for `cap` clearing `step10` at `512M` (`998.7 ms`) while missing at `1G` (`1,150.5 ms`); both `ok99` (`10 → 25 → 50 → 50/s`) and isolated `peak8` (`59 → 93 → 123 → 167/s`) scale strictly monotonically.
- **‡ Isolated `peak16` & `peak8` saturation runs:** For Capillary, Photon, and OpenGeocode, closed-loop saturation trials (`peak16` unconstrained, `peak8` under RAM caps) run in fresh containers with dedicated per-worker HTTP transports after a fixed warmup (500 / 200 queries), eliminating Go LIFO keep-alive pinning and trailing server-side timeouts. GeoRS `peak16`/`peak8` (`‡`) are carried forward from v2 (GeoRS `ladder` `peak16` had zero trailing timeouts and averaged `2.84` cores incl. the 3 s pre-burst pause / `~3.08` active cores; `memcap` `2G`/`4G` had zero trailing timeouts, while `1G` had 4 timeouts in `step2` prior to `peak8`).
- **OpenGeocode serving footprint & RAM-cap behavior:** OpenGeocode's actual serving index (`pack.ogp`) is **`15.5 GB`** (`14.44 GiB`); the `22.8 GB` directory size in `/bench/data/og` included `7.3 GB` of build-time input (`typed-queries-2026-11.tsv.zst`) and build rejection logs (`audit/rejections.jsonl`) not read at serving time. Unconstrained (32 GiB host), OpenGeocode preloads all `15.51 GB` (`14.44 GiB`) at startup (`~22.6 s`); under `--memory 4g`/`8g`/`16g`, OpenGeocode preloads `1.38 GB` (`1.28 GiB`) at startup. All OpenGeocode `memcap` runs use `--lookup-timeout-ms 2000` (matching Go's 2 s open-loop client timeout) and `quality` uses `--lookup-timeout-ms 10000` (matching the 10 s timeout granted to all engines).
- **Warmed-up reverse geocoding & house-number normalization:** Capillary, Photon, and OpenGeocode run a 200-point closed-loop warmup from the tail of the shuffled reverse list before the 6,000-point `reverse` pass (eliminating cold-JVM JIT spikes). Table 3 reports exact OSM `addr:housenumber` matches alongside normalized matches (`norm:`) where formatting canonicalization (stripping CJK `號`/unit suffixes or AU/NZ `unit/number` prefixes) shifts accuracy by ≥ 0.3 pp.
- **Capillary glibc allocator defaults:** Capillary's container runs with `MALLOC_MMAP_THRESHOLD_=131072` and `MALLOC_TRIM_THRESHOLD_=131072` (baked into `container/serve.sh` and `container/server.Dockerfile`) so freed per-request search bitsets return immediately to the OS via `munmap`.
- **† GeoRS reverse & warm-up note:** GeoRS `houses` is carried over from v2 (un-warmed, queried with `&layers=house` matching `&layer=house` on Capillary/Photon). GeoRS's dump importer (`crates/geors-ingest/src/dump.rs:300-303`) reclassifies any OSM address node that also carries a `name` tag into `Layer::Poi`, so `417/425` (`98.1%`) of points where Capillary hit #1 and GeoRS missed were named nodes. On unnamed address nodes (`n=5299`), GeoRS scored **`99.23%`** (comparable to Capillary/Photon); querying `&layers=house,poi` is expected to recover most of these named-node misses, though `&layers=house,poi` was not separately re-run.
- **Map source gap:** Capillary (OSM), Photon, and GeoRS use the GraphHopper 261220 OSM export; OpenGeocode and query sampling use the 261221 OSM planet PBF (~25 h delta). Capillary (+ registers) adds open national address registers (512M house numbers) and is reported in its own column.
