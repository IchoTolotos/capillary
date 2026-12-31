# Capillary benchmarks

## Audited worldwide benchmark (31 December 2026 · Capillary 0.14.0 vs Tachyon `v0.2.21` & All Engines)

Full worldwide OpenStreetMap planet comparison on a dedicated Hetzner Cloud CCX33 (4 dedicated AMD EPYC-Milan vCPUs pinned to each engine, 4 to the Go load generator, local NVMe SSD, zero swap, `mincore == 0` verified before every start) comparing **Capillary `0.14.0` (OSM)**, **Capillary `0.13.0` (same-host parity)**, and **Tachyon `v0.2.21`** on the exact same Dec 31 CCX33 host, cross-referenced with **Photon `1.3.0`**, **OpenGeocode `1.1.1`**, and **GeoRS (`d47fdc1`)** from the Dec 30 `v3` run:

- **Full results & mandatory audit disclosures:** [`bench/world-20261231/REPORT.md`](../bench/world-20261231/REPORT.md)
- **Tachyon `v0.2.21` baseline report:** [`bench/world-20261231/REPORT_TACHYON.md`](../bench/world-20261231/REPORT_TACHYON.md)
- **Visual scorecard, JSON & 43 SHA-256-verified Dec 31 trials:** [`bench/world-20261231/README.md`](../bench/world-20261231/README.md)

| Metric (4 dedicated vCPUs, full planet) | **Capillary 0.14.0** *(Dec 31)* | Capillary 0.13.0 *(Dec 31)* | Tachyon `v0.2.21` *(Dec 31)* | Photon 1.3.0 *(v3)* | OpenGeocode 1.1.1 *(v3)* | GeoRS *(v3)* |
|---|---:|---:|---:|---:|---:|---:|
| **Max cold-verified open-loop (≥99% ok, p99 < 1 s)** | **600 req/s** | 200 req/s | 400 req/s | 50 req/s | 25 req/s | < 1 req/s |
| **Closed-loop peak saturation (`peak16`)** | **822.1 req/s** | 423.2 req/s | 499.3 req/s | 60.4 req/s | 49.0 req/s | 24.1 req/s |
| **Forward latency p50 / p99 (`@25 req/s`)** | **1.6** / 65.8 ms | 2.4 / 221.9 ms | 4.6 / **31.3 ms** | 16.6 / 174.4 ms | 31.9 / 576.3 ms | — |
| **Reverse latency p50 / p99 (6,000 pts `@100/s`)** | **0.98 / 3.14 ms** | 1.47 / 4.46 ms | 1.4 / 6.5 ms | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms |
| **Process RAM (Anon RSS: idle / med / quality peak)** | **1.6 / 20.5 / 65.8 MiB** | 1.5 / 20.3 / 220 MiB | 2.2 / 77.4 / 93.7 MiB | 419 / 990 / 2,024 MiB | 311 / 470 / 780 MiB | 622 / 667 / 710 MiB |
| **Isolated `peak8` in 512 MiB / 1 GiB / 4 GiB RAM** | **94 / 150 / 301 req/s** | 56 / 87 / 212 req/s | 10 / 14 / 37 req/s *(8G: 247/s)* | 4 / 8 / 16 req/s | 4 / 16 / 45 req/s | — / 3 / 19 req/s |
| **Overall accuracy Top-1 / Top-5 (12,000 queries)** | **71.39% / 81.00%** | 70.42% / 80.10% | 66.5% / 75.3% | 64.7% / 74.8% | 65.7% / 74.0% | 64.2% / 74.9% |
| **Reverse house #1 (norm, 6,000 pts)** | **99.55%** *(5,973/6k)* | 98.77% | 96.1% *(NFKC 97.0%)* | 98.8% | **99.55%** *(5,973/6k)* | 91.3% |

---

## Audited worldwide benchmark (30 December 2026 · Capillary 0.13.0)

Full worldwide OpenStreetMap planet comparison on a dedicated Hetzner Cloud CCX33 (4 dedicated AMD EPYC Milan vCPUs pinned to each engine, 4 to the Go load generator, local NVMe SSD, zero swap, `mincore == 0` verified before every start) comparing **Capillary 0.13.0 (OSM & + registers)**, **Photon 1.3.0**, **OpenGeocode 1.1.1**, and **GeoRS (`d47fdc1`)**:

- **Full results (Tables 1–4 & Fairness Notes):** [`bench/world-20261230/REPORT.md`](../bench/world-20261230/REPORT.md)
- **Methodology & experimental design:** [`bench/world-20261230/METHODOLOGY.md`](../bench/world-20261230/METHODOLOGY.md)
- **Interactive chart, CSV, JSON & 85 SHA-256-verified raw trials:** [`bench/world-20261230/README.md`](../bench/world-20261230/README.md)

| Metric (4 dedicated vCPUs, full planet) | Capillary (OSM) | Capillary (+ reg) | Photon 1.3.0 | OpenGeocode 1.1.1 | GeoRS |
|---|---:|---:|---:|---:|---:|
| **Max sustainable open-loop (≥99% ok, p99 < 1 s)** | **200 req/s** | **100 req/s** | **50 req/s** | **25 req/s** | **< 1 req/s** *(5/s <2 s)* |
| **Closed-loop peak saturation (16c)** | **330.9 req/s** | **320.7 req/s** | **60.4 req/s** | **49.0 req/s** | **24.1 req/s** |
| **Forward latency p50 / p99 (@25 req/s)** | 3.1 / 321.0 ms | 3.7 / 383.3 ms | 16.6 / 174.4 ms | 31.9 / 576.3 ms | — |
| **Reverse latency p50 / p99 (6,000 pts)** | 1.5 / 4.5 ms | 1.4 / 4.7 ms | 7.9 / 51.1 ms | 1.6 / 5.7 ms | 3.2 / 28.8 ms |
| **Process RAM (Anon RSS: idle / med)** | 1.5 / 17.8 MiB | 2.1 / 18.8 MiB | 419 / 990 MiB | 311 / 470 MiB | 622 / 667 MiB |
| **Min RAM sustaining ≥5 req/s (p99 < 1 s)** | **512 MiB** | **1 GiB** | **1 GiB** | **4 GiB** | — |
| **Isolated `peak8` in 1 GiB / 4 GiB RAM** | **93 / 167 req/s** | **73 / 154 req/s** | **8 / 16 req/s** | **16 / 45 req/s** | **3 / 19 req/s** |
| **World serving index size on disk** | 15.7 GB | 19.1 GB | 98.6 GB | 15.5 GB | 87.5 GB |
| **Autocomplete prefix house Top-5** | **66.67%** | 62.27% | 56.49% | 56.43% | 48.59% |
| **Typo tolerance Top-5 (1 deleted char)** | **76.43%** | **76.43%** | 53.13% | 63.44% | 66.60% |
| **Town / city #1 (≤5 km)** | **77.58%** | **77.58%** | 70.50% | 73.35% | 65.99% |

---

## Earlier December 2026 measurements

These measurements come from several builds in December 2026. The [build comparison](#builds)
covers index sizes through 0.12.0. Earlier runs used different indexes, country filters and
address sources. Read each table with its own workload and version.

For the Photon comparisons, both servers used map data dated 19 December and Photon ran
version 1.3.0. Unless specified, the tables count correct first results. Tests drawn from
the same registers as the index measure lookup quality and do not establish independent coverage.
See the [development guide](development.md#tests-and-benchmarks) for benchmark commands.

## Europe

**Official address registers**, random addresses in 23 countries. The truth is the point in the register, not OpenStreetMap: the same house number
within 150 m.

| Test | Asked | Found by either | Capillary | Photon |
|---|---|---|---|---|
| Street, number, postcode, town | 6,883 | 5,042 | 4,994 | 4,663 |
| Without postcode | 4,848 | 3,758 | 3,729 | 3,715 |
| Typo in the street | 6,714 | 4,865 | 4,710 | 3,813 |

258 of the 331 more in the first row are in Serbia, where the register is in Latin script. What neither finds is mostly not on the map.

**Map sample**, 43 countries.

| Test | Asked | Capillary | Photon |
|---|---|---|---|
| Street, number, postcode, town | 5,215 | 5,184 | 5,181 |
| Without postcode | 5,215 | 5,153 | 5,146 |
| Without accents, lower case | 5,215 | 5,180 | 5,136 |
| Typo in the street | 4,905 | 4,792 | 4,280 |
| Well-known towns | 1,858 | 1,784 | 1,725 |
| Town and region | 1,847 | 1,765 | 1,736 |
| Regions and islands | 120 | 90 | 87 |
| Nearest house to a point | 2,030 | 2,030 | 2,028 |
| Letters typed until the town is offered, 1,301 towns (fewer is better) | | 6,044 | 5,877 |

**geocoder-tester**, the community's test set, mostly France: 7,298 to 7,095 of 13,539. Its cases were also used to improve the search, so this
is no independent number. Photon is ahead for Italian user input (32 to 27 of 68).

The Europe tables report the 26 December map-only run.

## The rest of the world

27 December, 49 countries outside Europe, without a list of countries.

| | Asked | Capillary | Photon |
|---|---|---|---|
| USA, 8 ways to write an address | 476 | 470 | 428 |
| Canada, the same | 468 | 465 | 429 |
| Addresses in all 49 countries, 5 ways | 1,119 | 1,037 | 1,038 |
| Well-known towns | 418 | 395 | 368 |
| Town with region | 276 | 268 | 262 |
| Regions and islands | 400 | 347 | 351 |
| Nearest house to a point | 376 | 376 | 372 |

Weak: streets that are only numbers (Costa Rica, Japan), Arabic without its small marks.

## With the addresses of official registers

The index of Europe with and without them (`fetch-addresses.sh`, Overture 2026-12-16.0 and Bavaria from basemap.de). Sizes and memory in the two tables of this
section are from 27 December, before indexes were packed; see [Builds](#builds) for the later formats.

| | Only the map | With registers |
|---|---|---|
| Houses | 100 million | 162 million |
| Index | 13.0 GB | 15.4 GB |
| Build from a stored dump | 5 min, 5 GB of memory | 5 min, 7 GB of memory |
| Register addresses found, of 6,883 | 4,995 | 6,078 |
| Addresses of the map found, of 5,001 | 4,973 | 4,960 |
| One search at a time, p50 / p95 ms | 0.37 / 2.9 | 0.39 / 3.0 |

The register addresses are now from the same source as the index: that shows how well they are joined, not how complete they are. Of the map's
own addresses 13 fewer are found, because the test asks with the postcode of the map where the register has another one. In all six cases we looked up, the
register is the official source for it.

The index of the planet with all 41 registers, against the one with only the map. 300 random addresses of each register outside Europe:

| | Only the map | With registers |
|---|---|---|
| Houses | 273 million | 510 million |
| Index | 33.0 GB | 42.0 GB |
| Build while it downloads | 14 min, 9 GB of memory | 14 min, 17 GB of memory |
| Register addresses found, of 4,800 | 1,424 | 4,520 |
| The same without postcode, of 2,570 | 851 | 2,378 |
| The same with a typo in the street, of 4,229 | 1,198 | 3,739 |
| Addresses of the map found, 17 countries outside Europe, of 4,250 | 3,899 | 3,872 |
| The same with a typo in the street, of 3,455 | 3,220 | 3,153 |

Most found before and not now have a postcode that the register corrected, while the test still asks with the old one: 6 of 9 million such corrections outside
Europe are in Canada.

## Addresses copied from websites

[MESSY STREETS](https://arxiv.org/abs/2609.01612), 959 addresses from all over the world, index of the planet. Percent of first answers in the right cell of the
grid of the test (geohash; about 2,500, 20 and 0.6 km wide), with twice the standard error.

| | Any answer | 2,500 km | 20 km | 0.6 km |
|---|---|---|---|---|
| Capillary, `/geocode` | 100.0 | 99.7 ± 0.3 | 96.6 ± 1.2 | 81.2 ± 2.9 |
| Capillary, `/api` | 100.0 | 99.7 ± 0.3 | 96.5 ± 1.2 | 81.3 ± 2.9 |
| [OpenGeocode](https://github.com/open-geocode-rs/open-geocode), by its own account | 100.0 | 99.4 ± 0.5 | 95.3 ± 2.2 | 79.6 ± 2.9 |

## The test addresses of OpenGeocode

[OpenGeocode](https://github.com/open-geocode-rs/open-geocode) publishes 4,000 register addresses per country.
Half use full spellings and half use abbreviations without postcodes. Capillary used 2,000 addresses
per country for tuning and the other 2,000 for scoring. OpenGeocode reports results for all 4,000.
The samples differ, so small gaps are inconclusive. The metric is the percentage of first results
in the reference geohash cell (about 0.6 km wide).

| | Capillary | OpenGeocode, all 4,000 |
|---|---|---|
| Norway | 100.0 | 99.8 |
| Netherlands | 99.9 | 99.2 |
| Denmark | 99.9 | 99.8 |
| France | 99.7 | 97.5 |
| Latvia | 99.7 | 98.7 |
| Belgium | 99.6 | 98.9 |
| New Zealand | 99.5 | 94.5 |
| Czechia | 99.1 | 96.9 |
| Slovenia | 99.1 | 98.2 |
| Switzerland | 98.8 | 98.3 |
| Luxembourg | 98.5 | 98.1 |
| Estonia | 98.4 | 97.8 |
| Australia | 98.3 | 98.0 |
| USA | 98.3 | 90.8 |
| Austria | 96.7 | 96.1 |
| Finland | 95.8 | 93.9 |
| Canada | 93.7 | 95.0 |
| Brazil | 82.7 | 73.1 |
| South Korea | 43.6 | 94.1 |

This build includes no South Korean address register. In Canada the test takes the points of the cities,
and Capillary those of the map where it has the house; 98 of 100 answers are within 600 m of the test's point.

What helped most is that the town as the register writes it also finds a house. Before that, it was 90.6 in the USA and 97.6 in New Zealand. On the unseen
random addresses of registers above, 6,378 instead of 6,109 of 6,883 are found with postcode, 4,672 instead of 4,634 of 4,848 without, and 5,963 instead of 5,721
of 6,667 with a typo.

## Confidence

Capillary 0.12.0 estimates the probability that a result is within 1 km of the reference point.
The model was fitted on 9,800 website and register addresses. On 29 December we queried the world
index with 4,999 separate MESSY STREETS silver addresses using `/geocode?limit=1`. Of those, 4,985
returned a result and 14 returned none. The server marked 35 searches incomplete. We included their
first result when present. The table groups results by reported confidence and measures great-circle
distance to the reference point.

| Score range | Mean score | Results | Within 1 km |
| --- | ---: | ---: | ---: |
| 0.99 | 0.990 | 2,960 | 98.9% |
| 0.90–0.98 | 0.942 | 690 | 91.9% |
| 0.80–0.89 | 0.859 | 662 | 87.0% |
| 0.70–0.79 | 0.747 | 227 | 76.2% |
| 0.60–0.69 | 0.654 | 174 | 71.8% |
| 0.50–0.59 | 0.559 | 61 | 68.9% |
| 0.40–0.49 | 0.438 | 48 | 45.8% |
| 0.30–0.39 | 0.352 | 76 | 39.5% |
| Below 0.30 | 0.124 | 87 | 31.0% |

## Speed and size

1,000 requests sampled across Europe, only one of the two servers running, on a server with 12 threads that also did other work.
Milliseconds, p50 / p95. Photon had a heap of 14 GB; with 8 GB it refused requests.

| | Capillary | Photon |
|---|---|---|
| One at a time | 0.17 / 1.6 | 4.5 / 14 |
| 8 at once | 0.27 / 2.8 | 14 / 42 |
| 16 at once | 0.54 / 6.0 | 29 / 63 |
| Nothing in memory yet | 0.92 / 5.3 | 11 / 38 |
| Index of Europe on the disk, before it was packed | 13.0 GB | 48.9 GB |
| Own memory | about 10 MB, up to 320 MB under full load | 10 GB |
| Parts of the index the system kept in memory | 1.8 GB | 11.5 GB |

With a limit of 512 MB for everything, 8 at once, no search repeated: 3.5 / 24 ms. With the index of the planet instead of Europe, searches take a little
longer: 0.4 / 14 instead of 0.3 / 8 ms.

### World index on Linux

On 29 December 2026, Capillary 0.12.0 served an 18.5 GB world index with 512,044,887 house numbers.
Two server processes shared a container limited to four CPUs and 4 GiB of memory. A client on the same host
sent forward and reverse queries over loopback with at most eight requests in flight. It shuffled
[Germany](../bench/queries-de.json) and [Europe](../bench/queries-eu.json) queries together and restarted the
same sequence at each rate. Earlier requests had already warmed some pages.

| Requests/s | Duration | Completed | Median | p95 | p99 |
|---:|---:|---:|---:|---:|---:|
| 20 | 30 s | 600 | 5.85 ms | 42.93 ms | 118.69 ms |
| 50 | 21 s | 1,050 | 4.14 ms | 45.04 ms | 191.99 ms |

All 1,650 requests completed without errors or incomplete results. At 50 requests/s, p95 over the last
100 completions reached 298 ms. That exceeded the 100 ms stop threshold, so the test ended before the
100 requests/s step. These short runs do not establish sustainable throughput.

We sampled `/proc/<pid>/smaps_rollup` once a second. Each process mapped the same index four times.
The two peak RSS readings of 4.65 and 4.25 GiB count shared pages repeatedly. Summing proportional set
size (PSS) across the processes accounts for that sharing.

- During traffic, combined PSS peaked at **2.37 GiB**, including 2.22 GiB of file-backed pages and
  158 MiB of anonymous memory. Anonymous memory peaked separately at 191 MiB.
- After 60 seconds without test traffic, combined PSS was **2.34 GiB**, including 158 MiB of anonymous memory.
  Linux can reclaim clean index pages under memory pressure. The working set varies with the queries and available RAM.

### Hard searches

Streets that do not exist in the town, common street names in big cities, towns typed by half, typos together with a wrong town: 28 December, made
at random from the map, index of the planet, one at a time, milliseconds p50 / p95 / p99.

| | Before | Now |
|---|---|---|
| Hard searches, 15 kinds | 2.0 / 222 / 325 | 1.1 / 24 / 71 |
| American addresses, 8 ways to write them | 0.8 / 98 / 221 | 0.4 / 8 / 67 |
| Addresses in 49 countries, 5 ways | 0.2 / 9 / 128 | 0.2 / 5 / 33 |
| Hard searches that ended early, of 1,200 | 72 | 11 |

Slowest are a common street with a number and the first letter of a town ("High Street 56 P"): 0.16 s. Of 4,774 searches five got another answer
that was not incomplete before: four are ties, one found more.

### Estimated house numbers

2.78 million known houses all over the world were hidden and guessed. For 63 % there is an estimate; of these

| Within | The closest house | Estimate |
|---|---|---|
| 25 m | 58 % | 90 % |
| 50 m | 78 % | 96 % |
| 100 m | 90 % | 99 % |

Of 819,000 houses that only registers know, guessed from those of the map, 19 % got one: 66 % of these within 25 m, 29 % with the closest house. Of
invented numbers inside a street 12 % got one, beyond its ends none.

## Builds

| | Time | Memory | Index |
|---|---|---|---|
| Planet with registers, while it downloads | 13 to 15 min | 11 GB | 18.5 GB: 512 million houses |
| Germany with registers, from a stored dump | 36 s | 3.3 GB | 0.9 GB |

Version 0.12 packs the lists and the entries as well, and has names in all languages: the planet went from 27.3 to 18.4 GB. The same tests as before give the same
totals or better, apart from single addresses. Half of the searches, and 95 of 100, are as fast as before (0.4 and 4 to 5 ms one at a time, on a busy computer). The slowest
hundredth, such as "Avenue Pr" in the whole world, takes a quarter longer, single ones twice as long: up to 0.3 s.

In version 0.11, houses, details, grid cells and standings are packed ([how](index-format.md)), and the build holds less at a time. The same data before that:

| | Index before | 0.11 | Memory before | 0.11 |
|---|---|---|---|---|
| Planet, only the map | 33.0 GB | not built | 9 GB | |
| Planet with registers | 42.0 GB | 27.3 GB | 17 GB | 11.2 GB |
| USA with registers | 8.0 GB | 4.8 GB | 14.2 GB | 9.2 GB |
| Germany with registers | 2.0 GB | 1.4 GB | 4.6 GB | 3.3 GB |

Nothing is left out: 34,574 requests to the planet, 7,500 to the USA and 7,000 to Germany got the same answers byte by byte from both. A search takes 8 % more
instructions; the times are the same: 0.22 / 2.5 ms one at a time, 0.36 / 5 ms 8 at once, 1.0 / 9 ms with nothing in memory yet.

The index is the same byte by byte with two processor cores and with all.

## Checks

On 29 December the 0.12.0 release build passed 113 tests. On a fresh Luxembourg index,
all 3,000 randomly generated searches completed and their scores matched exhaustive search.
This comparison covers Luxembourg only. Earlier runs also exercised process restarts, invalid inputs
and damaged files.
