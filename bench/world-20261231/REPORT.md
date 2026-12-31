# Capillary 0.14.0 Worldwide Benchmark — Final Carbon-Audited Report (Dec 31, 2026)

**Audit status:** Independently audited by Gemini Carbon (High) against all **18** raw Capillary `0.14.0` trials (`539,607` HTTP request rows in `world-20261231-cap014-v2/raw/`), `world-20261231-tachyon` (25 trials), `world-20261230-v3`, and `git diff` in `capillary`. Verdict: **`PASS WITH CAVEATS`** (all 4 mandatory disclosures below). Every trial passed `SHA256SUMS` (`18/18`), `mincore == 0` cold page cache before container start (`1 0 15720372880`), `memory.swap.current == 0` in 100% of `4,466` samples, `--cpuset-cpus 0-3`, read-only mounts, `0` OOM kills, and marker-aligned `cpu_cores <= 4.0` across `78/78` phases (max phase **`3.956` cores**; 100% of 1.0 s windows `<= 3.9970` cores).

**Hardware & Isolation:** Dedicated Hetzner Cloud **CCX33** (Falkenstein, AMD EPYC-Milan, 8 dedicated vCPUs, 32 GiB RAM, local NVMe SSD, zero swap). Every engine ran pinned to 4 dedicated vCPUs (`--cpuset-cpus 0-3`) inside identical read-only Docker containers (`--memory` = `--memory-swap`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`), with the Go load generator (`load_v3`) pinned to cores `4-7`.

## Mandatory Audit Disclosures & Methodology Notes

1. **Cold-Start Warming Transient at `600 req/s` (and Unverified `step800` Ladder):** Capillary `0.14.0` clears the strict v3 cold-start `sustainable_1000` gate (`3/3` ladders + cold-started 3-min sustained run, `>=99%` complete & `all_p99 < 1 s`) at **both `400 req/s`** (`71,999/72,000 = 99.9986%`, `0` drops, `0` timeouts, `all_p50 = 1.63 ms`, `all_p99 = 243.89 ms` — also passing `<250 ms` `sustainable_250`!) **and `600 req/s`** (`107,529/108,000 = 99.5639%`, `all_p99 = 711.28 ms`). At `600 req/s`, `468` client concurrency-limit drops and `1` timeout occurred during cold-start seconds `1..5` while asynchronous `MADV_WILLNEED` page-cache warming (`warm_background`, full `15.72 GB` resident by `6.74 s` after `/status` opened at `0.51 s`) competed for NVMe bandwidth, followed by **`0` drops and `0` timeouts across seconds `6..179`** (warmed last 120 s: `71,998/72,000 = 99.9972%`, `p50 = 11.75 ms`, `p99 = 353.02 ms` — directly analogous to Tachyon's `89` cold-start timeouts in seconds `0..3` at `400/s`). While `step800` passed `2/3` warmed 30 s ladders (median `99.63%`, `790.2 req/s`, `all_p99 = 827.5 ms`), `800 req/s` was not 3-min sustained-tested and is not claimed as the headline sustainable rate.
2. **Error-Analysis Feedback Loop & Held-Out Out-of-Slice Generalization:** General-purpose multilingual, parsing, and ranking improvements (`street-first` 5-digit house numbers before a comma, `>=6`-letter prefix-vs-famous-typo guard, generic place-type suffix stripping, compound splitting, `territory/territories`, `kampung/kampong`, tight comma-joined multi-housenumber cleanup, `boost_local_typos`, and `<=1 cm` co-located reverse tie-breaking) were informed by analyzing `0.13.0` misses on `v3` queries (zero query hardcoding; `0/364` synthetic `miss` false positives in `quality` and `0/2,000` corpus-wide). Independent out-of-slice validation across **`51,595` common held-out non-miss unique queries** *outside* the 12,000 `quality` slice confirmed matching gains: **`+0.93 pp` Top-1** (`72.27% → 73.20%`, `+478` queries) and **`+0.81 pp` Top-5** (`82.18% → 82.99%`, `+417` queries), closely matching the `+1.01 pp` / `+0.93 pp` in-slice non-miss delta.
3. **Same-Host (Dec 31 CCX33) vs Cross-Host (Dec 30 `v3` CCX33) Baseline:** Capillary `0.14.0`, Capillary `0.13.0` parity (`cap-321-*`), and Tachyon `v0.2.21` ran on the **exact same Dec 31 CCX33 host** using identical immutable data (`world.geo` SHA-256 `0eedd80026209909f3d5d00445cb88bdb868b1e0a3d63b7201c41bae058ce55f` for Capillary; 220 GHCR `v4` shards `12.26 GB` for Tachyon). Dec 30 `v3`-only engines (`Capillary + reg`, `Photon 1.3.0`, `OpenGeocode 1.1.1`, `GeoRS`) ran on the ~22% slower-per-core Dec 30 CCX33 node; both same-host and Dec 30 `v3` numbers are shown for Capillary `0.13.0`.
4. **Memory Footprint & Recomputed Marker-Aligned CPU Accounting:** All `cpu_cores` values in this report are recomputed directly from marker-aligned `markers.jsonl` `offset` deltas (`<= 3.956` cores across `78/78` phases; `summary_cap014_v2.json` had `null` `cpu_cores` due to an `"offset"` vs `"seconds"` key mismatch in `analyze_v3.py`). On unconstrained `>= 8 GiB` hosts, `warm_background` caches the full `14.64 GiB` (`15.72 GB`) `world.geo` into container page cache (peak total container RAM **`15.00 GiB` max / `14.97 GiB` median** vs `12.15 GiB` in `0.13.0` and `11.57 GiB` in Tachyon), while keeping **Process Anon RSS** at **`1.56 MiB` idle / `20.45 MiB` median / `65.79 MiB` peak in `quality`** (`177.09 MiB` max across all 9 unconstrained forward runs; `184.59 MiB` max across all 18 trials, down from `222 MiB` in `0.13.0`). On `512m–4g` capped runs, `warm_background` never spawns (`warm_budget < 6 GiB`, verified by `pids.current == 11`), keeping all disk I/O strictly inside the hard cgroup limit.

---

## 1. Headline Summary (Unconstrained 32 GiB RAM · 4 Dedicated vCPUs · Unscoped World Queries)

| Metric | **Capillary `0.14.0`** *(Dec 31)* | Capillary `0.13.0` *(Dec 31 / v3)* | Tachyon `v0.2.21` *(Dec 31)* | Photon 1.3.0 *(v3)* | OpenGeocode 1.1.1 *(v3)* | GeoRS *(v3)* |
|---|---:|---:|---:|---:|---:|---:|
| **Closed-loop peak saturation (`peak16`, 4 vCPUs)** | **822.1 req/s** *(0 timeouts / 76.1k)* | 423.2 / 330.9 req/s | 499.3 req/s *(17–20 timeouts/15k)* | 60.4 req/s | 49.0 req/s | 24.1 req/s |
| **Max cold-verified open-loop sustained (`p99<1s`)** | **600 req/s** *(3/3 ladders + 3-min cold)* | 200 req/s *(1-rep: 400/s)* | 400 req/s *(failed `step600` 3/3)* | 50 req/s | 25 req/s | < 1 req/s |
| **Ladder `step25` latency p50 / p95 / p99** | **1.6** / **14.5** / 65.8 ms | 2.4 / 89.2 / 221.9 ms | 4.6 / 19.9 / **31.3 ms** | 16.6 / 94.0 / 174.4 ms | 31.9 / 237.8 / 576.3 ms | — |
| **Ladder `step200` latency p50 / p95 / p99** | **1.3** / 22.5 / 80.7 ms | 2.5 / 138.4 / 312.6 ms | 4.3 / **22.1 / 39.7 ms** | — | — | — |
| **Ladder `step400` latency p50 / p95 / p99** | **1.5** / 59.8 / 163.2 ms *(3/3 `p99<250ms`)* | 23.7 / 401.1 / 643.8 ms *(n=1)* | 6.4 / **30.8 / 64.0 ms** | — | — | — |
| **Ladder `step600` completion & p50 / p99** | **100.0%** (`18k/18k` 3/3), **4.3 / 272.7 ms** | — | Failed (87–89%, `p99=2000ms`) | — | — | — |
| **Ladder `step800` completion & p50 / p99** | **99.63%** (`790.2/s`, 2/3 `<1s`), **39.2 / 827.5 ms** | — | — | — | — | — |
| **Cold 3-min sustained @ `400/s` (all / last 120s)** | **99.999%** (**`1.6 / 243.9 ms`**; 120s: `100%`, `1.6 / 155.8 ms`) | 200/s (`3.8 / 450.1 ms`, v3) | 99.88% (`6.8 / 90.8 ms`; 89 err sec 0–3) | 50/s (`22.4 / 467 ms`) | 25/s (`30.2 / 590 ms`) | 1/s (`15.9 / 1418 ms`) |
| **Cold 3-min sustained @ `600/s` (all / last 120s)** | **99.56%** (`14.4 / 711.3 ms`; **120s: `99.997%`, `11.8 / 353.0 ms`**) | — | Failed `step600` | — | — | — |
| **`quality` 12k latency p50 / p95 / p99** | **1.00 / 29.2 / 89.2 ms** *(659.6/s)* | 1.9 / — / 240.8 ms | — | — | — | — |
| **Reverse latency p50 / p95 / p99 (6k pts @100/s)** | **0.98 / 1.80 / 3.14 ms** *(max 5.84 ms)* | 1.47 / — / 4.46 ms | 1.4 / — / 6.5 ms | 7.9 / — / 51.1 ms | 1.6 / — / 5.7 ms | 3.2 / — / 28.8 ms |
| **Cold start to ready** | **0.64 s** *(range 0.51–0.66 s; full warm 5.2–6.8 s)* | 0.64 s *(v3: 0.79 s)* | 2.55 s *(HTTP ~1.0 s)* | 6.39 s | 22.57 s | 2.56 s |
| **Process Anon RSS (`quality` idle/med/peak; 9-run max)** | **1.6 / 20.5 / 65.8 MiB** *(9-run max: 177.1)* | 1.5 / 20.3 / 220 MiB | 2.2 / 77.4 / **93.7 MiB** | 419 / 990 / 2024 MiB | 311 / 470 / 780 MiB | 622 / 667 / 710 MiB |
| **Peak total container RAM (incl. page cache)** | 15.00 GiB *(full file warmed)* | 12.15 GiB | **11.57 GiB** | 29.75 GiB | 15.45 GiB | 7.19 GiB |
| **Minimum RAM sustaining ≥25 req/s (`p99 < 1 s`)** | **512 MiB** | 4 GiB *(512 MiB: 10/s)* | 4 GiB | 4 GiB | — | — |
| **Serving index size on disk** | 15.72 GB *(1 file, OSM)* | 15.72 GB | **12.26 GB** *(220 shards)* | 98.6 GB | 15.5 GB | 87.5 GB |

---

## 2. Tight RAM Caps (Hard cgroup v2 `--memory` = `--memory-swap`, Zero Swap, Same CCX33 Host)

| RAM Cap | **Capillary `0.14.0` `peak8`** | Cap `0.13.0` `peak8` *(same host)* | Tachyon `v0.2.21` `peak8` *(same host)* | Speedup (`0.14` / Tac) | Cap `0.14` Disk/req | Tac Disk/req | **Cap `0.14` Open-Loop (`p99<1s`)** | Tac Open-Loop (`p99<1s`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **512 MiB** | **93.8 req/s** *(p50 21.1 ms, cpu 1.70)* | 56.3 req/s *(+67%)* | 10.0 req/s *(p50 365.7 ms)* | **9.4×** | **4.61 MB/req** | 239.1 MB/req | **25 req/s** *(99.87%, p99 707 ms)* | < 1 req/s |
| **1 GiB** | **149.9 req/s** *(p50 14.0 ms, cpu 2.07)* | 86.9 req/s *(+72%)* | 13.6 req/s *(p50 329.0 ms)* | **11.0×** | **3.33 MB/req** | 169.3 MB/req | **100 req/s** *(100%, p99 721 ms)* | < 1 req/s |
| **2 GiB** | **172.6 req/s** *(p50 12.7 ms, cpu 1.88)* | 101.8 req/s *(+70%)* | 20.4 req/s *(p50 221.9 ms)* | **8.5×** | **2.38 MB/req** | 104.8 MB/req | **100 req/s** *(100%, p99 573 ms)* | < 1 req/s |
| **4 GiB** | **300.8 req/s** *(p50 6.3 ms, cpu 2.83)* | 211.6 req/s *(+42%)* | 37.3 req/s *(p50 121.6 ms)* | **8.1×** | **1.56 MB/req** | 41.5 MB/req | **200 req/s** *(99.93%, p99 744 ms)* | 25 req/s |
| **8 GiB** | *(already **300.8/s at 4 GiB**)* | — | 247.2 req/s *(p50 17.5 ms)* | — | — | 2.6 MB/req | — | 200 req/s |

*At **4 GiB**, Capillary `0.14.0` (`300.8 req/s`, `p50 = 6.3 ms`) outperforms Tachyon `v0.2.21` at **8 GiB** (`247.2 req/s`, `p50 = 17.5 ms`) by **`+21.7%`** with **`2.8×` lower median latency**.*

---

## 3. Worldwide Search & Reverse Accuracy (12,000 Stratified Forward Queries + 6,000 Reverse Points)

| Category | `n` | **Capillary `0.14.0`** | Capillary `0.13.0` | Tachyon `v0.2.21` | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Overall Top-1 / Top-5** | 12,000 | **71.39% / 81.00%** | 70.42% / 80.10% | 66.5% / 75.3% | 64.7% / 74.8% | 65.7% / 74.0% | 64.2% / 74.9% |
| **Full Address #1 / Top-5 (≤100 m)** | 4,363 | **98.51%** / 99.24% | 97.48% / 98.24% | 92.4% / 94.3% | 98.1% / 99.4% | 95.3% / 97.2% | 97.8% / **99.5%** |
| **Address House #1 (raw / norm)** | 4,363 | **97.64% / 98.37%** | 96.52% / 97.13% | 90.4% / 91.2% | 97.4% / — | 91.7% / 94.1% | 97.1% / — |
| **Prefix Autocomplete #1 / Top-5** | 1,455 | **47.29% / 68.04%** | 47.01% / 67.63% | 29.8% / 41.6% | 40.3% / 57.0% | 42.3% / 56.6% | 34.3% / 50.0% |
| **Prefix House Top-5 (raw / norm)** | 1,455 | **67.15% / 67.90%** | 66.67% / 67.42% | 40.6% | 56.5% | 56.4% | 48.6% |
| **Town #1 / Top-5 (≤5 km)** | 2,908 | **78.34%** / 87.62% | 77.58% / 86.80% | 77.4% / **87.8%** | 70.5% / 85.7% | 73.3% / 83.7% | 66.0% / 81.2% |
| **Town-Prefix #1 / Top-5** | 1,455 | **24.33% / 49.90%** | 21.86% / 48.52% | 23.5% / 42.5% | 21.2% / 37.5% | 15.5% / 31.3% | 22.3% / 41.0% |
| **Typo #1 / Top-5 (1 deleted char)** | 1,455 | **65.22%** / 77.39% | 64.54% / 76.43% | 63.5% / **78.7%** | 37.5% / 53.1% | 51.3% / 63.4% | 48.0% / 66.6% |
| **Synthetic Miss (False Positives)** | 364 | **0.00%** (`0/364`) | **0.00%** | **0.00%** | — | — | — |
| **South Korea (`KR`) #1 / Top-5** | 271 | **87.45% / 93.73%** | 86.35% / 93.36% | 85.6% / 91.5% | 80.4% / 87.5% | 79.7% / 85.6% | 80.1% / 87.1% |
| **Reverse House #1 (raw / norm)** | 6,000 | 98.63% / **99.55%** *(5,973/6k)* | 98.25% / 98.77% | 94.9% / 96.1% *(NFKC: 97.0%)* | 98.1% / 98.8% | **98.77% / 99.55%** *(5,973/6k)* | 91.3%† |
| **Reverse House Top-5 (raw / norm)** | 6,000 | 98.87% / **99.78%** | 98.8% / 99.6% | 98.2% / 99.1% | 98.9% / **99.8%** | **99.3% / 99.8%** | — |

---

## 4. What Changed in Capillary `0.14.0` (Zero Format Break — Compatible with Format-13 `world.geo`)

- **Two-level sparse `BitSet` (`CHUNK_SHIFT = 10`, `CHUNK_FULL` sentinel):** Eliminates dense `4 × 11.8 MiB` allocations & zeroing per broad query, cutting `quality` peak Anon RSS from `220 MiB → 65.8 MiB`, enabling earlier bitset pre-filtering (`parts > 256`), and slashing tight-RAM disk reads (`7.5 → 4.61 MB/req` at `512 MiB`, `3.33 MB/req` at `1 GiB`).
- **Bit-exact sparse-BitSet house pre-seeding (`seed_house_hits` + `collect_bitset_docs`):** Before block scanning, intersects the house-number BitSets with required-term BitSets; when 100% of number-matching docs fit within `cap = min(4096, scan_docs/4)`, evaluates them upfront and lowers remaining block upper bounds by `drop_loss` (`0 / 65,491` hash diffs across the 66k corpus — mathematically and empirically bit-exact). Pushed `peak16` from `702 → 822.1 req/s` (`+17.1%`) and `4g peak8` to `300.8 req/s`.
- **Two-number exact union leader (`try_two_number_leaders`) + `look_at_parts` early-bar batching:** Eliminates worst-case scans on two-number queries with short/generic text prefixes (`7719 147A St`: `540 ms → 0.6 ms`).
- **Non-faulting `MADV_WILLNEED` background warming (`src/server.blood`, `src/paging.blood`):** On `>= 8 GiB` hosts (`warm_budget >= 6 GiB`), asynchronously warms `world.geo` in `512 KiB` `MADV_WILLNEED` chunks (`2 ms` yield under live traffic) with a final `verify_warm` residency pass before flipping `warmed`. Cuts full `15.72 GB` residency from `17.9 s → 5.24–6.75 s` without `mmap_lock` contention, turning cold-start `600 req/s` sustained from a fail (`98.8%`) into a clean pass (`99.56%`, `all_p99 = 711.3 ms`) and cold `400 req/s` into `99.999%` at `1.63 ms` p50 / `243.9 ms` p99.
- **Multilingual & address accuracy upgrades (`src/search.blood`, `src/shorts.blood`, `src/tidy.blood`, `src/reverse.blood`):** Street-first 5-digit house numbers, `>=6`-letter prefix-vs-famous-typo guard (`Town-Prefix #1`: `21.9% → 24.3%`), generic admin suffix stripping, compound splitting, `territory ↔ territories` (`+18/+21` in-slice, `+51/+58` held-out), `kampung ↔ kampong`, tight comma-joined multi-housenumber cleanup (`+4/+3` in-slice, `+8/+7` held-out), `boost_local_typos`, and `<=1 cm` co-located reverse house tie-breaking (`Reverse House #1 norm`: `98.77% → 99.55%`, tied #1 with OpenGeocode at `5,973/6,000`).
- **Why Format-14 storage compression was evaluated and reverted:** A full-planet Format-14 index (`13.24 GB`, `-2.48 GB`) with `1e-5°` quantized coordinates, out-of-line deduplicated areas, and per-group LZ4 names was built and CCX33-benchmarked (16 trials). It regressed `peak16` (`-26%`), `512m peak8` (`-46%`), and reverse accuracy (`-43` houses) while remaining larger than Tachyon (`12.26 GB`), so it was cleanly reverted before finalizing `0.14.0`.
