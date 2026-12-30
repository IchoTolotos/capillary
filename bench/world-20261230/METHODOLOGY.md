# Worldwide Geocoder Benchmark — Methodology & Experimental Design

This document describes the exact experimental protocol used to produce [`REPORT.md`](REPORT.md), [`chart.html`](chart.html), [`phases_v3.csv`](phases_v3.csv), and [`derived_v3.json`](derived_v3.json) across five worldwide geocoder configurations:

- **Capillary (OSM)** — Capillary `0.13.0` (format 13), map-only GraphHopper `261220` OSM dump (`15.7 GB` single `mmap` file).
- **Capillary (+ registers)** — Capillary `0.13.0` (format 13), OSM + 41 open national address registers (`512M` house numbers, `19.1 GB`). Reported in its own column so OSM-only comparisons stay strictly apples-to-apples.
- **Photon 1.3.0** — Official `photon-1.3.0.jar` on Java 21 with the GraphHopper `261220` prebuilt planet database (`98.6 GB`).
- **OpenGeocode 1.1.1** — Release Rust binary serving the worldwide `pack.ogp` (`15.5 GB`) built from the `261221` OSM planet PBF.
- **GeoRS (`d47fdc1`)** — Release Rust binary serving `218` country partitions (`373.6M` places, `87.5 GB`, `importance.bin` and `centers.bin` present on all 218/218 partitions) built from the exact same GraphHopper `261220` dump.

---

## 1. Hardware, Isolation & Cold-Start Invariants

- **Machine:** Dedicated Hetzner Cloud **CCX33** (Falkenstein, AMD EPYC Milan, **8 dedicated vCPUs**, **32 GiB RAM**, local NVMe SSD, **zero swap** — verified via `/proc/swaps` before every trial and `memory.swap.current == 0` in every 1 Hz cgroup sample).
- **CPU isolation:** Every geocoder container is pinned to dedicated cores **`0-3`** (`--cpuset-cpus 0-3`), and the Go load generator (`code/load_v3.go`) + trial monitor (`code/trial_v3.py`) are pinned to cores **`4-7`** (`taskset -c 4-7`, `GOMAXPROCS=4`).
- **Worker parity (4 workers = 4 vCPUs):**
  - Capillary: `2` processes × `2` `SO_REUSEPORT` event loops = `4` workers, with Capillary's default container allocator settings (`MALLOC_MMAP_THRESHOLD_=131072`, `MALLOC_TRIM_THRESHOLD_=131072`).
  - Photon: `-XX:ActiveProcessorCount=4` with scaled heaps (`-Xmx12g` unconstrained; `-Xmx8g/4g/2g/1g/512m/256m` at `16g/8g/4g/2g/1g/512m` RAM caps). Each Photon trial runs over a fresh Linux `overlayfs` (`code/snapshot_v3.sh`) so Lucene lock/state writes never pollute the base directory.
  - OpenGeocode: default Rust runtime on pinned `0-3` vCPUs, read-only bind mount (`/pack:ro`).
  - GeoRS: `GEORS_THREADS=4` (configuring Rayon and Tokio blocking threads to match 4 vCPUs), read-only bind mount (`/data:ro`).
- **Verified cold starts (`mincore == 0`):** Before every single container start, `trial_v3.py` flushes OS caches (`sync`, `/proc/sys/vm/drop_caches=3`, `posix_fadvise(POSIX_FADV_DONTNEED)` across all data files) and asserts **`0` resident bytes** via `mincore` (saved in `raw/<trial>/resident`).
- **Container telemetry:** A background thread samples cgroup v2 `memory.current`, `memory.peak`, `memory.stat` (`anon`, `file`, `pgmajfault`), `memory.swap.current`, `memory.events` (`oom_kill`), `cpu.stat` (`usage_usec`), and `io.stat` (`rbytes`) at 1 Hz (`resources.jsonl`) plus exact phase boundary snapshots (`markers.jsonl`). `cpu_cores` divides `Δusage_usec / 1e6` by the exact marker wall-clock delta `Δseconds`.

---

## 2. Worldwide Corpora (`inputs/`)

All engines are queried against the exact same frozen corpora, verified identical by sorted query-ID SHA-256 across every trial:

1. **Forward corpus (`inputs/queries.jsonl`, `n = 66,000` full pool; `n = 12,000` stratified quality slice):**
   - Independently sampled across **90+ countries and territories** from the `261221` OSM planet PBF and GeoNames (`countryInfo.txt` / cities), with zero overlap with Capillary development queries.
   - Category mix preserved across both the 12,000-query stratified `quality` pass (`query_set_sha256 = c0f052b7efa0...`) and shuffled open-loop streams:
     - `address` (`4,363` in quality, incl. `KR-address` non-Latin complex slice)
     - `town` (`2,908`)
     - `prefix` (`1,455` — house + truncated street prefix)
     - `town-prefix` (`1,455`)
     - `typo` (`1,455` — 1 deleted character)
     - `miss` (`364` — synthetic non-existent queries testing false-positive rejection)
   - Native endpoints & parameters: `/api` for Capillary/Photon; `/geocode` (non-prefix) and `/autocomplete` (prefix) for OpenGeocode; `/search` with `&autocomplete=false` (non-prefix) and `&autocomplete=true` (prefix) for GeoRS — all with `limit=5`.
2. **Reverse corpus (`inputs/reverse.jsonl`, `n = 6,000` worldwide address points):**
   - Disjoint worldwide OSM `addr:housenumber` nodes (`query_set_sha256 = 3744821732a8...`), queried via `/reverse?lon=...&lat=...&limit=5` with `&layer=house` (Capillary/Photon), `&layer=address` (OpenGeocode), and `&layers=house` (v2 GeoRS carry-over; see Caveats).

---

## 3. Five Orthogonal Benchmark Tracks

To prevent overload/queue-collapse artifacts from contaminating accuracy or peak numbers, measurements are separated into five orthogonal tracks:

1. **Track A — Un-overloaded Search Quality (`mode=quality`):**
   - Closed-loop concurrency `4`, **10 s per-query timeout for every engine** (OpenGeocode run with `--lookup-timeout-ms 10000`), zero client overload across all `12,000` stratified forward queries.
   - Scoring (`code/analyze_v3.py`):
     - `Address #1`: great-circle distance `≤ 100 m` from reference point.
     - `House #1 / Top-5`: distance `≤ 100 m` **and** matching house number. Both exact raw OSM `addr:housenumber` string equality and normalized house matching (`norm:`, stripping CJK `號`/`号`/unit suffixes, comma-delimited floor/unit tails, and AU/NZ `unit/number` prefixes) are computed and reported transparently whenever they differ by `≥ 0.30 pp`.
     - `Town #1` / `Typo Top-5`: distance `≤ 5 km` (town) or `≤ 100 m` (address).
     - `Synthetic miss`: lower non-empty response rate is better (`0.00%` ideal).
2. **Track B — Open-Loop Throughput Ladder (`mode=ladder`, 3 independent repetitions):**
   - `500`-query closed-loop warmup (`conc=4`), followed by 30 s open-loop fixed-rate steps (`5 → 10 → 25 → 50 → 100 → 200 → 400 → 600 → 800 req/s`, `fastClient` 2 s timeout, `max_inflight=256`; engines failing `step5` also run `step1` and `step2`).
   - **Unified sustainable throughput criterion (identical across Table 1, Table 2, and `min RAM`):** highest open-loop rate achieving **`≥ 99%` complete HTTP 200 responses** (zero errors, timeouts, drops, or `incomplete: true` flags) **AND `all_p99 < 1,000 ms`** (including timeout penalties), cross-checked against the 3-minute sustained run so small-sample ladder steps (`n=30`) cannot pass by chance.
3. **Track C — Sustained 3-Minute Stability (`mode=sustained`):**
   - `500`-query warmup followed by **180 seconds** open-loop at each engine's verified sustainable rate (`200/s` for Capillary OSM, `100/s` for Capillary + registers, `50/s` for Photon, `25/s` for OpenGeocode, `1/s` for GeoRS) to verify sustained tail latency, CPU utilization, and zero memory growth.
4. **Track D — Isolated Closed-Loop Peak Saturation (`mode=peak16` & `mode=peak8`):**
   - Runs in a **fresh container** (`mincore == 0`) with a fixed warmup (`500` queries for `peak16`, `200` queries for `peak8`), followed by a 30 s closed-loop saturation burst (`16` workers for `peak16`, `8` workers for `peak8`) where **each worker uses its own dedicated `http.Transport`** (`newClosedClient(1)`).
   - Running in a fresh container with per-worker transports eliminates two harness artifacts discovered during adversarial audit of v2: (a) Go's shared LIFO keep-alive pool pinning traffic to 1 of 4 `SO_REUSEPORT` loops, and (b) orphaned server-side timeout queries from failed prior open-loop steps contaminating subsequent closed-loop bursts.
5. **Track E — Hard RAM-Cap Suite (`mode=memcap` + isolated `mode=peak8`) & Warmed Reverse (`mode=houses`):**
   - Hard Docker cgroup v2 `--memory` = `--memory-swap` limits (**zero swap**) at `512m`, `1g`, `2g`, `4g` (plus `8g` and `16g` for Photon and OpenGeocode). OpenGeocode uses `--lookup-timeout-ms 2000` matching `fastClient`'s 2 s open-loop timeout across all engines. Table 2 reports **all-request `p50` (`all_p50`)** at `5 req/s` so collapsed steps with `>50%` timeouts honestly report `>2000 ms p50` instead of survivor-only latency.
   - Reverse geocoding (`mode=houses`) runs a `200`-point closed-loop warmup from the tail of the shuffled reverse list followed by all `6,000` points at `100 req/s` open-loop (eliminating cold-JVM JIT spikes).

---

## 4. Known Limitations & Audit Disclosures

- **GeoRS tail-latency SLO vs CPU capacity:** GeoRS is fast at the median (`14.7–15.9 ms`, using only `0.14` of 4 cores at `1 req/s`), holds `5 req/s` under `< 2 s` (`ok99`), and hits `24.1 req/s` closed-loop (`peak16`). It reports `< 1 req/s` under the primary `p99 < 1 s` rule solely because `3.3%–4.4%` of unscoped worldwide town, typo, and short-prefix queries fan out across its 218 country partitions over `MADV_RANDOM` mmaps with `1.0–9.4 s` single-query service times even at idle.
- **GeoRS v2 carry-over trials (`†`/`‡`):** Because GeoRS's `87.5 GB` index was swapped off the 240 GB VM SSD to stage Photon's `98.6 GB` index, GeoRS's `peak16`, `peak8`, and `houses` runs are carried forward from `world-20261230-v2` and explicitly marked (`†`/`‡`). GeoRS's `houses` run queried `&layers=house`, which excluded named OSM address nodes that GeoRS reclassifies to `Layer::Poi` (`417/425 = 98.1%` of GeoRS misses where Capillary hit #1); on unnamed address nodes (`n = 5,299`), GeoRS scored `99.23%`.
- **Map date delta:** Capillary (OSM), Photon, and GeoRS use the GraphHopper `261220` OSM export; OpenGeocode and query sampling use the `261221` OSM planet PBF (~25 h delta).
- **Single-seed `memcap` boundary variance:** Each RAM-cap open-loop ladder runs once (`n = 1`), so borderline `p99 ≈ 1,000 ms` steps can vary slightly between seeds (e.g. Capillary OSM `512M` `step10` `p99 = 998.7 ms` vs `1G` `1,150.5 ms`), while `ok99` (`10 → 25 → 50 → 50/s`) and isolated `peak8` (`59 → 93 → 123 → 167/s`) scale strictly monotonically.
