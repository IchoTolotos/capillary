# Worldwide Geocoder Benchmark (`bench/world-20261231`)

Independently audited, SHA-256-verified worldwide benchmark comparing **Capillary `0.14.0` (OSM)**, **Capillary `0.13.0` (same-host parity)**, and **Tachyon `v0.2.21`** on the **exact same dedicated Hetzner Cloud CCX33** (8 dedicated AMD EPYC-Milan vCPUs, 32 GiB RAM, local NVMe SSD, zero swap), cross-referenced with the Dec 30 `v3` baseline ([`bench/world-20261230`](../world-20261230/)) for **Photon `1.3.0`**, **OpenGeocode `1.1.1`**, and **GeoRS (`d47fdc1`)**.

## Contents

- [`REPORT.md`](REPORT.md) — Complete Carbon-audited head-to-head report for Capillary `0.14.0` (including all 4 mandatory audit disclosures and Tables 1–4).
- [`REPORT_TACHYON.md`](REPORT_TACHYON.md) — Dedicated same-host Tachyon `v0.2.21` vs Capillary `0.13.0` baseline report.
- [`chart.html`](chart.html) — Self-contained visual comparison scorecard.
- [`summary_cap014_v2.json`](summary_cap014_v2.json) — Structured per-trial metrics and accuracy breakdowns for all 18 Capillary `0.14.0` trials (with marker-aligned `cpu_cores` populated from raw `markers.jsonl`).
- `code/` — Exact runner scripts (`run_suite.sh`, `trial_v014_final.py`, `serve.sh`, `trial_tac.py`) and suite logs.
- `meta/` — Immutable artifact digests (`artifacts.sha256`), Tachyon GHCR `v4` shard manifest (`shards.json`), and upstream attribution (`ATTRIBUTION.txt`).
- `raw/` — **43** complete SHA-256-verified Dec 31 trials:
  - **18 Capillary `0.14.0` trials (`cap-7xx-*`):** `quality` (12k), `houses` (6k reverse), 3× `peak16`, 3× `ladder`, cold 3-min `sustained` @ `400/s` & `600/s`, and hard-capped `memcap` + `peak8` across `512m / 1g / 2g / 4g`.
  - **19 Tachyon `v0.2.21` trials (`tac-31x-*`):** `quality` (12k), `houses` (6k reverse), 3× `peak16`, 3× `ladder`, cold 3-min `sustained` @ `400/s`, and hard-capped `memcap` + `peak8` across `512m / 1g / 2g / 4g / 8g`.
  - **6 Capillary `0.13.0` same-host parity trials (`cap-321-*`):** `peak16`, `ladder`, and `peak8` across `512m / 1g / 2g / 4g`.
- [`SHA256SUMS`](SHA256SUMS) — Master SHA-256 manifest covering every file in this directory.

Frozen input corpora (`queries.jsonl` `66,000` rows, `reverse.jsonl` `6,000` rows) and `load_v3.go` are identical byte-for-byte to [`bench/world-20261230/inputs/`](../world-20261230/inputs/) and [`bench/world-20261230/code/`](../world-20261230/code/) (hashes verified in `meta/artifacts.sha256`).

## Verification

```bash
cd bench/world-20261231

# Verify every file checksum in this benchmark archive:
sha256sum -c SHA256SUMS
```
