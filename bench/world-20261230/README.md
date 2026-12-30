# Worldwide Geocoder Benchmark (`bench/world-20261230`)

Audited, SHA-256-verified worldwide benchmark comparing **Capillary (OSM)**, **Capillary (+ registers)**, **Photon 1.3.0**, **OpenGeocode 1.1.1**, and **GeoRS (`d47fdc1`)** across the full worldwide OpenStreetMap planet on a dedicated Hetzner Cloud CCX33 (8 dedicated AMD EPYC Milan vCPUs, 32 GiB RAM, local NVMe SSD, zero swap).

## Contents

- [`REPORT.md`](REPORT.md) — Publishable Tables 1–4 and complete Fairness & Audit Notes.
- [`METHODOLOGY.md`](METHODOLOGY.md) — Full experimental design, isolation invariants, corpus definition, and limitations.
- [`chart.html`](chart.html) — Self-contained 12-card visual comparison dashboard.
- [`phases_v3.csv`](phases_v3.csv) — Flat per-phase metrics across all active benchmark trials (with superseded v2 trailing peak phases omitted where isolated v3 peak trials exist).
- [`derived_v3.json`](derived_v3.json) — Full structured per-trial metrics and accuracy breakdowns.
- `inputs/` — Exact frozen stratified worldwide corpora (`queries.jsonl`, `reverse.jsonl`).
- `code/` — Exact client (`load_v3.go`), runner (`trial_v3.py`, `snapshot_v3.sh`, `suite_v3.sh`), Capillary wrapper & binary digest (`serve.sh`, `capillary-server.sha256` built from this repository's `0.13.0` commit), and analyzer (`analyze_v3.py`).
- `raw/` — Complete per-trial raw HTTP response logs (`rows.jsonl.zst`), cgroup v2 resource traces (`resources.jsonl`, `markers.jsonl`), `mincore` cold-cache proofs (`resident`), Docker argv (`argv.json`), server/client logs, index digests (`*.sha256`), and per-trial `SHA256SUMS` (85 trials total).
- [`SHA256SUMS`](SHA256SUMS) — Master SHA-256 manifest covering every file in this directory.

## Trial Provenance

- **Fresh v3 trials (seed `311`/`312`/`313`):**
  - OpenGeocode `quality` with `--lookup-timeout-ms 10000` (10 s parity with all engines).
  - Warmed-up `houses` reverse (200-pt warmup + 6,000 world pts) for `cap`, `plus`, `og`, `pho`.
  - Capillary 3-minute `sustained` at `200 req/s` (`35,999 / 36,000` ok).
  - Clean isolated `peak16` (3 reps × 4 engines) and `peak8` across all RAM caps (`512m`–`16g`) with per-worker HTTP transports and zero trailing timeout queries.
  - OpenGeocode `memcap` (`512m`, `1g`, `2g`, `4g`, `8g`, `16g`) with `--lookup-timeout-ms 2000` (2 s open-loop parity with all engines), plus `512m` `memcap` for `plus` and `pho`.
- **Carried forward unchanged from `world-20261230-v2` (seed `301`/`302`/`303`):**
  - Unchanged `quality` (`cap`, `plus`, `pho`, `geo`), 3-rep open-loop `ladder` (`cap`, `plus`, `pho`, `og`, `geo`), 3-min `sustained` (`plus`, `pho`, `og`, `geo`), `memcap` (`cap`, `plus` 1g–4g, `pho` 1g–16g, `geo` 1g–4g), and GeoRS `houses` / `peak16` / `peak8`.

## Verification & Reproduction

```bash
cd bench/world-20261230

# 1. Verify every file checksum in this benchmark archive:
sha256sum -c SHA256SUMS

# 2. Recompute REPORT.md, chart.html, phases_v3.csv, and derived_v3.json from raw logs:
python3 -B code/analyze_v3.py
```
