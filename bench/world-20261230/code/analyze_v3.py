"""Recompute and audit all v3 benchmark metrics, generating derived_v3.json, phases_v3.csv, REPORT.md, and chart.html."""
import collections
import csv
import hashlib
import json
import math
import re
import statistics
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw"
INPUTS = BASE / "inputs"

ENGINE_NAMES = {
    "cap": "Capillary (OSM)",
    "plus": "Capillary (+ registers)",
    "pho": "Photon 1.3.0",
    "og": "OpenGeocode 1.1.1",
    "geo": "GeoRS",
}
ENGINE_ORDER = ["cap", "plus", "pho", "og", "geo"]

DISK_FOOTPRINT = {
    "cap": ("15.7 GB", "35 min (build)"),
    "plus": ("19.1 GB", "Off-VM (512M houses)"),
    "pho": ("98.6 GB", "20 min (prebuilt unpack)"),
    "og": ("15.5 GB", "2h 33m (build)"),
    "geo": ("87.5 GB", "9h 32m (build)"),
}

RUNTIME_INFO = {
    "cap": (
        "Single native binary (Blood), zero services",
        "Yes (`mmap` RO)",
        "2–4 GB *(tested down to 512 MiB)*",
        "Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo)",
    ),
    "plus": (
        "Single native binary (Blood), zero services",
        "Yes (`mmap` RO)",
        "2–4 GB *(tested down to 512 MiB–1 GiB)*",
        "Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo)",
    ),
    "pho": (
        "JVM (Java 21) + embedded OpenSearch/Lucene",
        "No (writes Lucene state/locks)",
        "64 GB recommended *(runs in 1–16 GiB w/ scaled heap; 98.6 GB disk)*",
        "Hetzner CX32/CPX31 + volume or CCX33 (~€12–50+/mo; disk-bound at 98.6 GB)",
    ),
    "og": (
        "Native binary (Rust)",
        "Yes (`mmap` RO)",
        "4–16 GB *(holds 25/s in 4 GiB; preloads full 15.5 GB pack when RAM > 16 GiB)*",
        "Hetzner CX22 (4 GB RAM, 40 GB SSD, ~€4/mo; 15.5 GB pack)",
    ),
    "geo": (
        "Native binary (Rust)",
        "Yes (218 partitions)",
        "~1–4 GB RAM *(vendor docs ~1 GB; 87.5 GB disk)*",
        "Hetzner CX22 + 100 GB volume or CX32/CPX31 (~€9–16/mo; disk-bound at 87.5 GB)",
    ),
}

CJK_HN_SUFFIX = re.compile(r"(?:號|号|番地|番|번지|호)$")


def norm_hn_forms(s):
    s = str(s or "").strip().casefold()
    if not s:
        return set()
    head = re.split(r"[,;]", s, maxsplit=1)[0].strip()
    head = CJK_HN_SUFFIX.sub("", head).strip()
    forms = {s, head}
    if "/" in head:
        tail = head.rsplit("/", 1)[-1].strip()
        tail = CJK_HN_SUFFIX.sub("", tail).strip()
        if tail:
            forms.add(tail)
    return {x for x in forms if x}


def dist_m(x, y, X, Y):
    a, b, c, d = map(math.radians, (x, y, X, Y))
    return 12742000.0 * math.asin(
        math.sqrt(
            min(
                1.0,
                math.sin((b - d) / 2) ** 2
                + math.cos(b) * math.cos(d) * math.sin((a - c) / 2) ** 2,
            )
        )
    )


def pct(values, p):
    if not values:
        return None
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil(p * len(s)) - 1))
    return s[idx]


def median(values):
    vals = [v for v in values if v is not None]
    return statistics.median(vals) if vals else None


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def iter_rows(folder):
    zst = folder / "rows.jsonl.zst"
    if not zst.exists():
        return
    with subprocess.Popen(["zstd", "-dc", str(zst)], stdout=subprocess.PIPE) as p:
        for line in p.stdout:
            yield json.loads(line)
        if p.wait() != 0:
            raise RuntimeError(f"zstd failed for {zst}")


def parse_kv(text):
    out = {}
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            out[parts[0]] = parts[1]
    return out


def read_bytes_from_io(io_text):
    total = 0
    for line in (io_text or "").splitlines():
        for tok in line.split():
            if tok.startswith("rbytes="):
                total += int(tok.split("=", 1)[1])
    return total


def score_row(acc, r, q):
    acc["n"] += 1
    if not r["Sent"]:
        acc["drops"] += 1
    if r["Incomplete"]:
        acc["incomplete"] += 1
    if r["Error"] or r["Status"] != 200:
        acc["fail"] += 1
        return None
    if not r["Hits"]:
        acc["empty"] += 1
        return None
    acc["with_result"] += 1
    if q["kind"] == "miss":
        return None
    hits = r["Hits"][:5]
    ds = [dist_m(q["x"], q["y"], h[3], h[4]) for h in hits]
    radius = 100.0 if "number" in q else 5000.0
    acc["top1"] += int(ds[0] <= radius)
    acc["top5"] += int(min(ds) <= radius)
    if "number" in q:
        want = q["number"].strip().casefold()
        want_forms = norm_hn_forms(q["number"])
        acc["house1"] += int(ds[0] <= 100.0 and str(hits[0][5]).strip().casefold() == want)
        acc["house5"] += int(
            any(d <= 100.0 and str(h[5]).strip().casefold() == want for d, h in zip(ds, hits))
        )
        acc["house1_norm"] += int(
            ds[0] <= 100.0 and bool(norm_hn_forms(hits[0][5]) & want_forms)
        )
        acc["house5_norm"] += int(
            any(d <= 100.0 and bool(norm_hn_forms(h[5]) & want_forms) for d, h in zip(ds, hits))
        )
    return ds[0]


def summarize_trial(folder, fwd_queries, rev_queries):
    subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=folder, check=True)
    outcome = json.loads((folder / "outcome.json").read_text())
    res_txt = (folder / "resident").read_text().strip().split()
    assert res_txt[1] == "0", f"non-zero cold resident bytes in {folder}: {res_txt}"

    samples = read_jsonl(folder / "resources.jsonl") if (folder / "resources.jsonl").exists() else []
    marks = read_jsonl(folder / "markers.jsonl") if (folder / "markers.jsonl").exists() else []
    meta = {m["label"]: m for m in marks}

    if samples:
        assert max(int(s.get("memory.swap.current", "0")) for s in samples) == 0, f"swap used in {folder}"
    anons = [int(parse_kv(s.get("memory.stat", "")).get("anon", "0")) for s in samples]
    files = [int(parse_kv(s.get("memory.stat", "")).get("file", "0")) for s in samples]
    peaks = [int(s.get("memory.peak", "0")) for s in samples]

    trial = {
        "tag": outcome["tag"],
        "engine": outcome["engine"],
        "seed": outcome["seed"],
        "mode": outcome["mode"],
        "memcap": outcome["memcap"],
        "ready": outcome["ready"],
        "ready_seconds": outcome.get("ready_seconds"),
        "oom_killed": outcome.get("oom_killed", False),
        "cgroup_oom_kill": outcome.get("cgroup_oom_kill", 0),
        "exit_code": outcome.get("exit_code"),
        "error": outcome.get("error"),
        "idle_anon_bytes": outcome.get("idle_anon_bytes"),
        "idle_file_bytes": outcome.get("idle_file_bytes"),
        "median_anon_bytes": int(statistics.median(anons)) if anons else None,
        "peak_anon_bytes": max(anons) if anons else None,
        "peak_file_bytes": max(files) if files else None,
        "peak_total_bytes": outcome.get("peak_bytes") or (max(peaks) if peaks else None),
        "phases": {},
    }

    if not outcome["ready"] or not (folder / "client.log").exists():
        return trial

    queries = rev_queries if outcome["mode"] == "houses" else fwd_queries
    it = iter(iter_rows(folder))
    prev_mark = meta.get("ready")
    for line in (folder / "client.log").read_text().splitlines():
        if "first_ns" not in line:
            continue
        name, *rest = line.split()
        fields = dict(zip(rest[::2], rest[1::2]))
        n = int(fields["requests"])
        elapsed = int(fields["elapsed_ns"]) / 1e9
        lat_ok, lat_all, dur_ok, lag = [], [], [], []
        counts = collections.Counter()
        qual = collections.defaultdict(collections.Counter)
        qids = []
        for _ in range(n):
            x = next(it)
            assert x["Phase"] == name, (folder, name, x["Phase"])
            q = queries[x["Query"]]
            qids.append(x["Query"])
            if x["Sent"]:
                lag.append((x["Sent"] - x["Due"]) / 1e6)
            if x["Status"] == 200 and not x["Error"]:
                d_ms = (x["Done"] - x["Due"]) / 1e6
                lat_ok.append(d_ms)
                lat_all.append(d_ms)
                dur_ok.append((x["Done"] - x["Sent"]) / 1e6)
                if x["Incomplete"]:
                    counts["partial"] += 1
                else:
                    counts["complete"] += 1
            else:
                pen = 10000.0 if name in ("quality", "warmup", "peak16", "peak8") else 2000.0
                lat_all.append(pen)
                err_txt = x.get("Error") or ""
                if x["Sent"] == 0:
                    counts["drop"] += 1
                elif x["Status"] == 503:
                    if '"error_code":"timeout"' in err_txt or "took longer than the server allows" in err_txt:
                        counts["server_timeout"] += 1
                    else:
                        counts["busy"] += 1
                elif x["Status"] == 0 and "deadline exceeded" in err_txt:
                    counts["client_timeout"] += 1
                else:
                    counts["other"] += 1
            for k in [q["kind"], "all"] + (["KR", "KR-" + q["kind"]] if q.get("cc") == "KR" else []):
                score_row(qual[k], x, q)

        cur_mark = meta.get(name)
        cpu_cores = None
        read_bytes = None
        maj_faults = None
        if cur_mark and prev_mark:
            c1 = int(parse_kv(cur_mark.get("cpu.stat", "")).get("usage_usec", "0"))
            c0 = int(parse_kv(prev_mark.get("cpu.stat", "")).get("usage_usec", "0"))
            wall = cur_mark.get("seconds", 0.0) - prev_mark.get("seconds", 0.0)
            if wall > 0:
                cpu_cores = (c1 - c0) / 1e6 / wall
            read_bytes = read_bytes_from_io(cur_mark.get("io.stat", "")) - read_bytes_from_io(prev_mark.get("io.stat", ""))
            m1 = int(parse_kv(cur_mark.get("memory.stat", "")).get("pgmajfault", "0"))
            m0 = int(parse_kv(prev_mark.get("memory.stat", "")).get("pgmajfault", "0"))
            maj_faults = m1 - m0
        if cur_mark:
            prev_mark = cur_mark

        complete = counts["complete"]
        p50_all = pct(lat_all, 0.50)
        p99_all = pct(lat_all, 0.99)
        ok99 = n > 0 and complete * 100 >= 99 * n
        ok95 = n > 0 and complete * 100 >= 95 * n
        sustainable_1000 = bool(ok99 and p99_all is not None and p99_all < 1000.0)
        sustainable_250 = bool(ok99 and p99_all is not None and p99_all < 250.0)

        trial["phases"][name] = {
            "requests": n,
            "elapsed": elapsed,
            "complete": complete,
            "complete_per_s": complete / elapsed if elapsed > 0 else 0.0,
            "complete_pct": 100.0 * complete / n if n > 0 else 0.0,
            "partial": counts["partial"],
            "busy": counts["busy"],
            "server_timeout": counts["server_timeout"],
            "client_timeout": counts["client_timeout"],
            "drop": counts["drop"],
            "other": counts["other"],
            "ok_p50": pct(lat_ok, 0.50),
            "ok_p95": pct(lat_ok, 0.95),
            "ok_p99": pct(lat_ok, 0.99),
            "ok_max": pct(lat_ok, 1.00),
            "all_p50": p50_all,
            "all_p99": p99_all,
            "http_p50": pct(dur_ok, 0.50),
            "http_p99": pct(dur_ok, 0.99),
            "lag99": pct(lag, 0.99),
            "ok99": ok99,
            "ok95": ok95,
            "sustainable_1000": sustainable_1000,
            "sustainable_250": sustainable_250,
            "cpu_cores": cpu_cores,
            "read_bytes": read_bytes,
            "major_faults": maj_faults,
            "query_set_sha256": hashlib.sha256(",".join(map(str, sorted(qids))).encode()).hexdigest(),
            "quality": {k: dict(v) for k, v in qual.items()},
        }
    assert next(it, None) is None, f"unconsumed rows in {folder}"
    return trial


def fmt_ms(v):
    return "—" if v is None else f"{v:.1f}"


def fmt_pct(num, den):
    return "—" if not den else f"{100.0 * num / den:.2f}%"


def max_rate(phases, key="sustainable_1000"):
    best = 0
    for name, p in phases.items():
        if name.startswith("step"):
            rate = int(name[4:])
            if p.get(key) and rate > best:
                best = rate
    return best


def compute_geors_reverse_named_breakdown():
    """Count how many reverse misses for GeoRS were named OSM nodes reclassified to Layer::Poi."""
    cap_dirs = sorted(RAW.glob("cap-*-houses"))
    geo_dirs = sorted(RAW.glob("geo-*-houses"))
    if not cap_dirs or not geo_dirs:
        return None
    cap_by_q = {}
    for r in iter_rows(cap_dirs[-1]):
        if r["Phase"] == "reverse":
            cap_by_q[r["Query"]] = r
    rev_queries = read_jsonl(INPUTS / "reverse.jsonl")
    unnamed_total = 0
    unnamed_geo_ok = 0
    named_total = 0
    named_geo_ok = 0
    cap_hit_geo_miss = 0
    cap_hit_geo_miss_named = 0
    for r in iter_rows(geo_dirs[-1]):
        if r["Phase"] != "reverse":
            continue
        qid = r["Query"]
        q = rev_queries[qid]
        cr = cap_by_q.get(qid)
        want = q["number"].strip().casefold()
        c_hit = bool(
            cr and cr["Status"] == 200 and not cr["Error"] and cr["Hits"]
            and dist_m(q["x"], q["y"], cr["Hits"][0][3], cr["Hits"][0][4]) <= 100.0
            and str(cr["Hits"][0][5]).strip().casefold() == want
        )
        g_hit = bool(
            r["Status"] == 200 and not r["Error"] and r["Hits"]
            and dist_m(q["x"], q["y"], r["Hits"][0][3], r["Hits"][0][4]) <= 100.0
            and str(r["Hits"][0][5]).strip().casefold() == want
        )
        has_name = bool(cr and cr["Hits"] and str(cr["Hits"][0][6] or "").strip())
        if has_name:
            named_total += 1
            named_geo_ok += int(g_hit)
        else:
            unnamed_total += 1
            unnamed_geo_ok += int(g_hit)
        if c_hit and not g_hit:
            cap_hit_geo_miss += 1
            if has_name:
                cap_hit_geo_miss_named += 1
    return {
        "unnamed_total": unnamed_total,
        "unnamed_geo_ok": unnamed_geo_ok,
        "named_total": named_total,
        "named_geo_ok": named_geo_ok,
        "cap_hit_geo_miss": cap_hit_geo_miss,
        "cap_hit_geo_miss_named": cap_hit_geo_miss_named,
    }


def build_chart_html(summary, present):
    colors = {
        "cap": "#10b981",
        "plus": "#059669",
        "pho": "#f59e0b",
        "og": "#3b82f6",
        "geo": "#8b5cf6",
    }
    labels = [ENGINE_NAMES[e] for e in present]

    def bars(title, subtitle, values, unit, lower_better=False, fmt=lambda x: f"{x:.1f}", zero_override=None):
        mx = max([v for v in values if v is not None and v > 0] or [1.0])
        rows_html = []
        for e, lab, v in zip(present, labels, values):
            if v is None:
                val_str, w = "N/A", 0
            elif v == 0 and zero_override is not None:
                val_str, w = zero_override(e), 1.5
            else:
                val_str = f"{fmt(v)} {unit}".strip()
                w = max(2.0, min(100.0, 100.0 * v / mx)) if v > 0 else 0
            rows_html.append(f"""
            <div class="bar-row">
              <div class="bar-label">{lab}</div>
              <div class="bar-track"><div class="bar-fill" style="width:{w:.1f}%;background:{colors[e]}"></div></div>
              <div class="bar-val">{val_str}</div>
            </div>""")
        note = "Lower is better" if lower_better else "Higher is better"
        return f"""
        <div class="card">
          <h3>{title}</h3>
          <div class="sub">{subtitle} · <span class="badge">{note}</span></div>
          {''.join(rows_html)}
        </div>"""

    def sust_zero_label(e):
        s99 = summary[e]["sust_99"]
        return f"<1/s ({s99}/s <2s)" if s99 > 0 else "<1 req/s"

    cards = [
        bars(
            "Max Sustainable Open-Loop Throughput (4 vCPUs)",
            "Highest rate holding ≥99% complete & p99 < 1 s (3-run median, verified w/ 3-min sustained; GeoRS fails p99 < 1 s tail SLO, not CPU)",
            [summary[e]["sust_1000"] for e in present],
            "req/s",
            False,
            lambda x: f"{int(x)}",
            zero_override=sust_zero_label,
        ),
        bars(
            "Closed-Loop Saturation Throughput (16 Concurrent, 4 vCPUs)",
            "Isolated peak16 (fresh per-worker sockets, 500-query warmup, 3-run median; GeoRS carried over from v2)",
            [summary[e]["peak16"] for e in present],
            "req/s",
            False,
            lambda x: f"{x:.0f}",
        ),
        bars(
            "Median Forward Search Latency (p50)",
            "At 25 req/s open-loop (GeoRS shown at 1 req/s 3-min sustained)",
            [summary[e]["p50_ref"] for e in present],
            "ms",
            True,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Reverse Geocoding p99 Latency (6,000 World Points)",
            "100 req/s open-loop after 200-pt warmup (GeoRS carried over from v2 un-warmed)",
            [summary[e]["rev_p99"] for e in present],
            "ms",
            True,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Process Memory — Median Anon RSS",
            "Actual engine heap/process RAM excluding OS page cache (unconstrained forward trials)",
            [summary[e]["med_anon_mib"] for e in present],
            "MiB",
            True,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "World Planet Serving Index Size on Disk",
            "Actual serving index footprint (OpenGeocode pack.ogp = 15.5 GB excl. build inputs/logs)",
            [summary[e]["disk_gb"] for e in present],
            "GB",
            True,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Peak Throughput Under 1 GiB RAM Cap (No Swap)",
            "Isolated peak8 (8 concurrent workers, full planet in 1 GiB RAM; GeoRS v2 carry-over)",
            [summary[e]["peak_1g"] for e in present],
            "req/s",
            False,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Peak Throughput Under 4 GiB RAM Cap (No Swap)",
            "Isolated peak8 (8 concurrent workers, full planet in 4 GiB RAM; GeoRS v2 carry-over)",
            [summary[e]["peak_4g"] for e in present],
            "req/s",
            False,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Full Address House #1 Accuracy (Normalized, ≤100 m)",
            "Un-overloaded 12,000-query stratified corpus (10 s timeout for all engines)",
            [summary[e]["house1_norm"] for e in present],
            "%",
            False,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Autocomplete Prefix House Top-5 Accuracy",
            "Un-overloaded 12,000-query stratified corpus (10 s timeout for all engines)",
            [summary[e]["prefix5"] for e in present],
            "%",
            False,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Typo Tolerance Top-5 Accuracy",
            "Un-overloaded 12,000-query stratified corpus (1 deleted char)",
            [summary[e]["typo5"] for e in present],
            "%",
            False,
            lambda x: f"{x:.1f}",
        ),
        bars(
            "Town / City #1 Accuracy (≤5 km)",
            "Un-overloaded 12,000-query stratified corpus",
            [summary[e]["town1"] for e in present],
            "%",
            False,
            lambda x: f"{x:.1f}",
        ),
    ]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Worldwide Geocoder Benchmark — Capillary vs Photon, OpenGeocode, GeoRS</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background:#0b1020; color:#e5e7eb; margin:0; padding:28px; }}
  h1 {{ margin:0 0 6px; font-size:24px; color:#f9fafb; }}
  .lead {{ color:#9ca3af; font-size:14px; margin-bottom:22px; }}
  .grid {{ display:grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap:16px; max-width:1200px; }}
  .card {{ background:#111827; border:1px solid #1f2937; border-radius:12px; padding:16px 18px; }}
  .card h3 {{ margin:0 0 4px; font-size:15px; color:#f3f4f6; }}
  .sub {{ font-size:12px; color:#9ca3af; margin-bottom:12px; }}
  .badge {{ background:#1f2937; color:#d1d5db; padding:2px 6px; border-radius:4px; font-size:11px; }}
  .bar-row {{ display:grid; grid-template-columns: 160px 1fr 104px; align-items:center; gap:10px; margin:7px 0; }}
  .bar-label {{ font-size:13px; color:#e5e7eb; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
  .bar-track {{ height:14px; background:#1f2937; border-radius:7px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:7px; }}
  .bar-val {{ font-size:12.5px; font-weight:600; text-align:right; font-variant-numeric:tabular-nums; color:#f9fafb; white-space:nowrap; }}
</style>
</head>
<body>
  <h1>Worldwide Geocoder Benchmark (Full OSM Planet · 4 Dedicated vCPUs)</h1>
  <div class="lead">Dedicated Hetzner CCX33 · AMD EPYC Milan · Local NVMe SSD · No Swap · Un-overloaded 10 s Quality + Open-Loop Ladder + Isolated Peak + Hard RAM Caps</div>
  <div class="grid">{''.join(cards)}</div>
</body>
</html>"""


def main():
    fwd_queries = read_jsonl(INPUTS / "queries.jsonl")
    rev_queries = read_jsonl(INPUTS / "reverse.jsonl")
    trials = []
    for folder in sorted(RAW.iterdir()):
        if not folder.is_dir() or not (folder / "complete").exists():
            continue
        t = summarize_trial(folder, fwd_queries, rev_queries)
        trials.append(t)
        print(f"Verified {t['tag']}: ready={t['ready']} oom={t['oom_killed']} phases={list(t['phases'])}")

    q_hashes = {t["engine"]: t["phases"]["quality"]["query_set_sha256"] for t in trials if t["mode"] == "quality" and t["ready"]}
    assert len(set(q_hashes.values())) <= 1, f"quality query mismatch: {q_hashes}"
    h_hashes = {t["engine"]: t["phases"]["reverse"]["query_set_sha256"] for t in trials if t["mode"] == "houses" and t["ready"]}
    assert len(set(h_hashes.values())) <= 1, f"reverse query mismatch: {h_hashes}"

    (BASE / "derived_v3.json").write_text(json.dumps(trials, indent=2) + "\n")

    # Track which engines have dedicated isolated peak16 / peak8 trials so superseded v2 phases are omitted from CSV.
    has_iso_peak16 = {t["engine"] for t in trials if t["mode"] == "peak16" and t["ready"]}
    has_iso_peak8 = {(t["engine"], t["memcap"]) for t in trials if t["mode"] == "peak8" and t["ready"]}

    csv_rows = []
    for t in trials:
        if not t["phases"]:
            csv_rows.append({
                "tag": t["tag"], "engine": t["engine"], "seed": t["seed"], "mode": t["mode"], "memcap": t["memcap"],
                "phase": "startup", "ready": t["ready"], "oom_killed": t["oom_killed"], "ready_s": t["ready_seconds"] or "",
                "requests": 0, "complete": 0, "complete_per_s": 0, "partial": 0,
                "busy": 0, "server_timeout": 0, "client_timeout": 0, "drop": 0, "other": 0,
                "ok_p50": "", "ok_p95": "", "ok_p99": "", "all_p50": "", "all_p99": "", "sustainable_1000": False, "sustainable_250": False,
                "cpu_cores": "", "read_mb": "", "major_faults": "",
                "idle_anon_mib": round(t["idle_anon_bytes"] / 2**20, 2) if t["idle_anon_bytes"] is not None else "",
                "med_anon_mib": round(t["median_anon_bytes"] / 2**20, 2) if t["median_anon_bytes"] is not None else "",
                "peak_anon_mib": round(t["peak_anon_bytes"] / 2**20, 2) if t["peak_anon_bytes"] is not None else "",
                "peak_total_gib": round(t["peak_total_bytes"] / 2**30, 3) if t["peak_total_bytes"] is not None else "",
            })
        for pname, p in t["phases"].items():
            # Omit superseded v2 trailing peak16/peak8 phases when an isolated v3 trial exists for that engine/cap.
            if t["mode"] == "ladder" and pname == "peak16" and t["engine"] in has_iso_peak16:
                continue
            if t["mode"] == "memcap" and pname == "peak8" and (t["engine"], t["memcap"]) in has_iso_peak8:
                continue
            csv_rows.append({
                "tag": t["tag"], "engine": t["engine"], "seed": t["seed"], "mode": t["mode"], "memcap": t["memcap"],
                "phase": pname, "ready": t["ready"], "oom_killed": t["oom_killed"], "ready_s": round(t["ready_seconds"], 2) if t["ready_seconds"] else "",
                "requests": p["requests"], "complete": p["complete"], "complete_per_s": round(p["complete_per_s"], 2),
                "partial": p["partial"], "busy": p["busy"], "server_timeout": p["server_timeout"],
                "client_timeout": p["client_timeout"], "drop": p["drop"], "other": p["other"],
                "ok_p50": round(p["ok_p50"], 2) if p["ok_p50"] is not None else "",
                "ok_p95": round(p["ok_p95"], 2) if p["ok_p95"] is not None else "",
                "ok_p99": round(p["ok_p99"], 2) if p["ok_p99"] is not None else "",
                "all_p50": round(p["all_p50"], 2) if p["all_p50"] is not None else "",
                "all_p99": round(p["all_p99"], 2) if p["all_p99"] is not None else "",
                "sustainable_1000": p["sustainable_1000"], "sustainable_250": p["sustainable_250"],
                "cpu_cores": round(p["cpu_cores"], 3) if p["cpu_cores"] is not None else "",
                "read_mb": round(p["read_bytes"] / 1e6, 2) if p["read_bytes"] is not None else "",
                "major_faults": p["major_faults"] if p["major_faults"] is not None else "",
                "idle_anon_mib": round(t["idle_anon_bytes"] / 2**20, 2) if t["idle_anon_bytes"] is not None else "",
                "med_anon_mib": round(t["median_anon_bytes"] / 2**20, 2) if t["median_anon_bytes"] is not None else "",
                "peak_anon_mib": round(t["peak_anon_bytes"] / 2**20, 2) if t["peak_anon_bytes"] is not None else "",
                "peak_total_gib": round(t["peak_total_bytes"] / 2**30, 3) if t["peak_total_bytes"] is not None else "",
            })
    if csv_rows:
        with (BASE / "phases_v3.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
            w.writeheader()
            w.writerows(csv_rows)

    by_eng = collections.defaultdict(list)
    for t in trials:
        by_eng[t["engine"]].append(t)
    present = [e for e in ENGINE_ORDER if e in by_eng]

    def get_ladders(e):
        return [t for t in by_eng[e] if t["mode"] == "ladder" and t["ready"]]

    def get_peak16s(e):
        iso = [t for t in by_eng[e] if t["mode"] == "peak16" and t["ready"] and "peak16" in t["phases"]]
        if iso:
            return [t["phases"]["peak16"] for t in iso], True
        return [t["phases"]["peak16"] for t in get_ladders(e) if "peak16" in t["phases"]], False

    def get_one(e, mode, memcap="none"):
        matches = [t for t in by_eng[e] if t["mode"] == mode and t["memcap"] == memcap]
        return matches[-1] if matches else None

    def get_peak8(e, cap):
        iso = get_one(e, "peak8", cap)
        if iso and iso["ready"] and "peak8" in iso["phases"]:
            return iso["phases"]["peak8"], True
        mc = get_one(e, "memcap", cap)
        if mc and mc["ready"] and "peak8" in mc["phases"]:
            return mc["phases"]["peak8"], False
        return None, False

    def effective_sust_1000(e):
        """Highest open-loop rate passing >=99% ok & p99 < 1 s, verified against 3-min sustained."""
        ls = get_ladders(e)
        if not ls:
            return 0
        m1000 = int(median([max_rate(t["phases"], "sustainable_1000") for t in ls]))
        st = get_one(e, "sustained")
        if st and st["ready"] and "sustained" in st["phases"]:
            sp = st["phases"]["sustained"]
            srate = round(sp["requests"] / 180)
            if srate <= m1000 and not sp["sustainable_1000"]:
                return 0 if srate <= 1 else min(m1000, srate - 1)
        return m1000

    def qmetric(e, kind, key):
        t = get_one(e, "quality")
        if not t or "quality" not in t["phases"]:
            return None
        q = t["phases"]["quality"]["quality"].get(kind, {})
        den = q.get("n", 0)
        return (100.0 * q.get(key, 0) / den) if den else None

    geo_rev = compute_geors_reverse_named_breakdown()

    summary = {}
    for e in present:
        ls = get_ladders(e)
        s1000 = effective_sust_1000(e)
        s99 = int(median([max_rate(t["phases"], "ok99") for t in ls]) or 0)
        p16_phases, _ = get_peak16s(e)
        p16 = median([p["complete_per_s"] for p in p16_phases])
        p50_25 = median([t["phases"]["step25"]["ok_p50"] for t in ls if "step25" in t["phases"] and t["phases"]["step25"]["complete_pct"] >= 95])
        st = get_one(e, "sustained")
        p50_ref = p50_25 if p50_25 is not None else (st["phases"]["sustained"]["ok_p50"] if st and "sustained" in st["phases"] else None)
        ht = get_one(e, "houses")
        rev_p99 = ht["phases"]["reverse"]["ok_p99"] if (ht and "reverse" in ht["phases"]) else None
        un = [t for t in by_eng[e] if t["memcap"] == "none" and t["ready"] and t["mode"] != "houses"]
        p1g, _ = get_peak8(e, "1g")
        p4g, _ = get_peak8(e, "4g")
        summary[e] = {
            "sust_1000": s1000,
            "sust_99": s99,
            "peak16": p16 or 0.0,
            "p50_ref": p50_ref,
            "rev_p99": rev_p99,
            "med_anon_mib": median([t["median_anon_bytes"] / 2**20 for t in un if t["median_anon_bytes"] is not None]),
            "peak_1g": p1g["complete_per_s"] if p1g else 0.0,
            "peak_4g": p4g["complete_per_s"] if p4g else 0.0,
            "disk_gb": float(DISK_FOOTPRINT[e][0].split()[0]),
            "house1_norm": qmetric(e, "address", "house1_norm"),
            "prefix5": qmetric(e, "prefix", "house5"),
            "typo5": qmetric(e, "typo", "top5"),
            "town1": qmetric(e, "town", "top1"),
        }

    (BASE / "chart.html").write_text(build_chart_html(summary, present))

    # Build REPORT.md
    lines = [
        "# Worldwide Geocoder Benchmark (Publishable Results · Dec 30, 2026 · v3 Audited)",
        "",
        "**Hardware & Isolation:** Dedicated Hetzner Cloud CCX33 (Falkenstein, AMD EPYC Milan, 8 dedicated vCPUs, 32 GiB RAM, local NVMe SSD, **no swap**). Every engine is pinned to 4 dedicated vCPUs (`0-3`) and the Go load generator to `4-7`. Before every container start, OS page cache residency is verified at `0` bytes via `mincore`. All trials are SHA-256 checksummed and auditable.",
        "",
        "## Table 1: Headline Summary (Worldwide Planet · 4 Dedicated vCPUs)",
        "",
        "| Metric | " + " | ".join(ENGINE_NAMES[e] for e in present) + " |",
        "|---|" + "|".join("---:" for _ in present) + "|",
    ]

    def row_add(label, fn):
        lines.append("| **" + label + "** | " + " | ".join(fn(e) for e in present) + " |")

    def sust_rate_str(e):
        ls = get_ladders(e)
        if not ls:
            return "—"
        m1000 = effective_sust_1000(e)
        m99 = int(median([max_rate(t["phases"], "ok99") for t in ls]))
        if m1000 > 0:
            extra = f" *(≥99% ok <2 s: {m99}/s)*" if m99 > m1000 else ""
            return f"**{m1000} req/s**{extra}"
        if m99 > 0:
            return f"**< 1 req/s** *(≥99% ok <2 s: {m99}/s)*"
        return "**< 1 req/s**"

    def peak16_str(e):
        ps, is_iso = get_peak16s(e)
        if not ps:
            return "—"
        qps = median([p["complete_per_s"] for p in ps])
        cores = median([p["cpu_cores"] for p in ps])
        mark = "" if is_iso else "‡"
        return f"**{qps:.1f} req/s**{mark} *({cores:.2f} cores)*" if cores is not None else f"**{qps:.1f} req/s**{mark}"

    def common25_str(e):
        ls = get_ladders(e)
        p50 = median([t["phases"]["step25"]["ok_p50"] for t in ls if "step25" in t["phases"] and t["phases"]["step25"]["complete_pct"] >= 95])
        p95 = median([t["phases"]["step25"]["ok_p95"] for t in ls if "step25" in t["phases"] and t["phases"]["step25"]["complete_pct"] >= 95])
        p99 = median([t["phases"]["step25"]["ok_p99"] for t in ls if "step25" in t["phases"] and t["phases"]["step25"]["complete_pct"] >= 95])
        if p50 is None:
            return "Did not hold 25/s"
        return f"{p50:.1f} / {p95:.1f} / {p99:.1f} ms"

    def sust_lat_str(e):
        t = get_one(e, "sustained")
        if not t or "sustained" not in t["phases"]:
            return "—"
        p = t["phases"]["sustained"]
        rate = round(p["requests"] / 180)
        return f"{fmt_ms(p['ok_p50'])} / {fmt_ms(p['ok_p95'])} / {fmt_ms(p['ok_p99'])} ms *(@{rate}/s, {p['complete']}/{p['requests']} ok)*"

    def rev_lat_str(e):
        t = get_one(e, "houses")
        if not t or "reverse" not in t["phases"]:
            return "—"
        p = t["phases"]["reverse"]
        warmed = "warmup" in t["phases"]
        mark = "" if warmed else "†"
        return f"{fmt_ms(p['ok_p50'])} / {fmt_ms(p['ok_p99'])} ms{mark}"

    def ready_str(e):
        vals = [t["ready_seconds"] for t in by_eng[e] if t["memcap"] == "none" and t["ready"] and t["ready_seconds"] is not None]
        m = median(vals)
        return "—" if m is None else f"{m:.2f} s"

    def qual_cell(e, kind, num_key):
        t = get_one(e, "quality")
        if not t or "quality" not in t["phases"]:
            return "—"
        q = t["phases"]["quality"]["quality"].get(kind, {})
        return fmt_pct(q.get(num_key, 0), q.get("n", 0))

    def qual_house_cell(e, kind, raw_key, norm_key):
        t = get_one(e, "quality")
        if not t or "quality" not in t["phases"]:
            return "—"
        q = t["phases"]["quality"]["quality"].get(kind, {})
        den = q.get("n", 0)
        if not den:
            return "—"
        raw_p = 100.0 * q.get(raw_key, 0) / den
        norm_p = 100.0 * q.get(norm_key, 0) / den
        if norm_p - raw_p >= 0.30:
            return f"{raw_p:.2f}% *(norm: {norm_p:.2f}%)*"
        return f"{raw_p:.2f}%"

    def rev_acc_str(e):
        t = get_one(e, "houses")
        if not t or "reverse" not in t["phases"]:
            return "—"
        q = t["phases"]["reverse"]["quality"].get("all", {})
        s = fmt_pct(q.get("house1", 0), q.get("n", 0))
        if e == "geo" and geo_rev and geo_rev["unnamed_total"] > 0:
            u_pct = 100.0 * geo_rev["unnamed_geo_ok"] / geo_rev["unnamed_total"]
            return f"{s} *(unnamed: {u_pct:.2f}%)*†"
        return s

    def anon_str(e):
        un = [t for t in by_eng[e] if t["memcap"] == "none" and t["ready"] and t["mode"] != "houses"]
        idle = median([t["idle_anon_bytes"] / 2**20 for t in un if t["idle_anon_bytes"] is not None])
        med = median([t["median_anon_bytes"] / 2**20 for t in un if t["median_anon_bytes"] is not None])
        pk = max([t["peak_anon_bytes"] / 2**20 for t in un if t["peak_anon_bytes"] is not None], default=None)
        if idle is None:
            return "—"
        return f"{idle:.1f} MiB idle / {med:.1f} MiB med *(max peak {pk:.0f} MiB)*"

    def total_peak_str(e):
        un = [t for t in by_eng[e] if t["memcap"] == "none" and t["mode"] in ("quality", "ladder", "sustained", "peak16") and t["ready"]]
        pk = max([t["peak_total_bytes"] / 2**30 for t in un if t["peak_total_bytes"] is not None], default=None)
        return "—" if pk is None else f"{pk:.2f} GiB"

    def min_ram_str(e):
        eff = effective_sust_1000(e)
        if eff < 5:
            return "Did not hold 5/s *(p99 < 1 s)*"
        for cap in ("512m", "1g", "2g", "4g", "8g", "16g"):
            t = get_one(e, "memcap", cap)
            if t and t["ready"] and not t["oom_killed"] and min(max_rate(t["phases"], "sustainable_1000"), eff) >= 5:
                return cap.upper().replace("M", " MiB").replace("G", " GiB")
        return "> 16 GiB"

    def disk_str(e):
        if e == "og":
            return f"{DISK_FOOTPRINT[e][0]} *(pack.ogp)*"
        return DISK_FOOTPRINT[e][0]

    row_add("Max sustainable open-loop throughput (≥99% ok, p99 < 1 s)", sust_rate_str)
    row_add("Closed-loop peak saturation (16 concurrent, 4 vCPUs)", peak16_str)
    row_add("Forward search latency p50 / p95 / p99 (@25 req/s)", common25_str)
    row_add("Sustained 3-min search latency p50 / p95 / p99", sust_lat_str)
    row_add("Reverse latency p50 / p99 (6,000 world pts, warmed)", rev_lat_str)
    row_add("Cold start to ready", ready_str)
    row_add("Address #1 accuracy (≤100 m)", lambda e: qual_cell(e, "address", "top1"))
    row_add("House #1 / Top-5 accuracy", lambda e: f"{qual_house_cell(e, 'address', 'house1', 'house1_norm')} / {qual_house_cell(e, 'address', 'house5', 'house5_norm')}")
    row_add("Autocomplete prefix house Top-5", lambda e: qual_cell(e, "prefix", "house5"))
    row_add("Reverse house #1 accuracy (≤100 m)", rev_acc_str)
    row_add("Process RAM (Anon RSS: idle / median / max peak)", anon_str)
    row_add("Total peak container RAM (unconstrained, incl. cache)", total_peak_str)
    row_add("Minimum container RAM sustaining ≥5 req/s (p99 < 1 s)", min_ram_str)
    row_add("World serving index size on disk", disk_str)
    row_add("World index build / stage time", lambda e: DISK_FOOTPRINT[e][1])

    # Table 2: Memory Superiority (strict unified sustainable_1000 + all_p50 + clean isolated peak8)
    lines += [
        "",
        "## Table 2: Memory Superiority — Running the Whole Planet Under Tight RAM Caps (No Swap)",
        "",
        "> Hard Docker cgroup v2 `--memory` = `--memory-swap` limits (zero swap). Photon is given fair scaled JVM heaps (`-Xmx256m` at 512 MiB, `512m` at 1 GiB, `1g` at 2 GiB, `2g` at 4 GiB, `4g` at 8 GiB, `8g` at 16 GiB). OpenGeocode uses `--lookup-timeout-ms 2000` matching `fastClient`'s 2 s open-loop timeout across all engines. Each cell uses the **same** primary metric as Table 1: **sustainable open-loop rate (≥99% ok, p99 < 1 s)** *(with ≥99% ok `<2 s` shown in italics when higher)* · **all-request `p50` at 5/s** (timeouts counted as `>2000 ms`, no survivor bias) · **isolated `peak8` QPS** (`‡` = GeoRS v2 carry-over).",
        "",
        "| RAM cap | " + " | ".join(ENGINE_NAMES[e] for e in present) + " |",
        "|---|" + "|".join("---:" for _ in present) + "|",
    ]
    for cap in ("512m", "1g", "2g", "4g", "8g", "16g"):
        if not any(get_one(e, "memcap", cap) for e in present):
            continue
        cells = []
        for e in present:
            t = get_one(e, "memcap", cap)
            if not t:
                if e == "geo" and cap == "512m":
                    cells.append("— *(idle RSS 622 MiB > 512 MiB)*")
                else:
                    cells.append("—")
            elif not t["ready"]:
                reason = "OOM-killed" if t["oom_killed"] else (t["error"] or "Failed startup")
                cells.append(f"**Failed** ({reason})")
            else:
                # Engine-agnostic cap by unconstrained verified sustainable_1000 prevents n=30 small-sample illusions.
                r1000 = min(max_rate(t["phases"], "sustainable_1000"), effective_sust_1000(e))
                r99 = max_rate(t["phases"], "ok99")
                pk_phase, pk_iso = get_peak8(e, cap)
                pk = pk_phase["complete_per_s"] if pk_phase else None
                ref = t["phases"].get("step5") or t["phases"].get("step2") or t["phases"].get("step1")
                if ref and ref["all_p50"] is not None:
                    p50_txt = ">2000 ms p50" if ref["all_p50"] >= 2000.0 else f"{ref['all_p50']:.1f} ms p50"
                else:
                    p50_txt = "—"
                oom_txt = " · OOM!" if t["oom_killed"] else ""
                pk_mark = "" if pk_iso else "‡"
                pk_txt = f" · peak8 {pk:.0f}/s{pk_mark}" if pk is not None else ""
                rate_txt = f"**{r1000} req/s**" if r1000 > 0 else "**<1 req/s**"
                if r99 > r1000:
                    rate_txt += f" *(ok99: {r99}/s)*"
                cells.append(f"{rate_txt} ({p50_txt}{pk_txt}){oom_txt}")
        lines.append(f"| **{cap.upper()}** | " + " | ".join(cells) + " |")

    # Table 3: Un-overloaded Quality Breakdown
    lines += [
        "",
        "## Table 3: Search Quality Breakdown (12,000 Stratified World Queries + 6,000 Reverse · Un-overloaded)",
        "",
        "> Closed-loop concurrency 4, **10 s query timeout for every engine** (OpenGeocode run with `--lookup-timeout-ms 10000`), zero client overload. Exact same 12,000 stratified forward queries (90+ countries/territories) and 6,000 reverse points verified identical by SHA-256 across every engine.",
        "",
        "| Query category | " + " | ".join(ENGINE_NAMES[e] for e in present) + " |",
        "|---|" + "|".join("---:" for _ in present) + "|",
    ]
    row_add("Full address #1 (≤100 m)", lambda e: qual_cell(e, "address", "top1"))
    row_add("Full address house #1", lambda e: qual_house_cell(e, "address", "house1", "house1_norm"))
    row_add("Full address house Top-5", lambda e: qual_house_cell(e, "address", "house5", "house5_norm"))
    row_add("South Korea house #1", lambda e: qual_house_cell(e, "KR-address", "house1", "house1_norm"))
    for label, kind, key in [
        ("Town / city #1 (≤5 km)", "town", "top1"),
        ("Typo tolerance Top-5 (1 deleted char)", "typo", "top5"),
        ("Autocomplete prefix house Top-5", "prefix", "house5"),
        ("Synthetic miss false positives (lower = better)", "miss", "with_result"),
    ]:
        row_add(label, lambda e, k=kind, m=key: qual_cell(e, k, m))
    row_add("Reverse geocoding house #1 (≤100 m)", rev_acc_str)
    row_add("Incomplete / truncated responses (of 12,000)", lambda e: str(get_one(e, "quality")["phases"]["quality"]["partial"]) if get_one(e, "quality") and get_one(e, "quality")["ready"] else "—")

    def qual_errors_str(e):
        t = get_one(e, "quality")
        if not t or not t["ready"]:
            return "—"
        p = t["phases"]["quality"]
        tot = p["server_timeout"] + p["client_timeout"] + p["busy"] + p["other"]
        if tot == 0:
            return "0"
        parts = []
        if p["server_timeout"]:
            parts.append(f"{p['server_timeout']} server-timeout")
        if p["client_timeout"]:
            parts.append(f"{p['client_timeout']} client >10 s")
        if p["busy"]:
            parts.append(f"{p['busy']} busy")
        if p["other"]:
            parts.append(f"{p['other']} other")
        return f"{tot} *({', '.join(parts)})*"

    row_add("Errors / timeouts (10 s limit, of 12,000)", qual_errors_str)

    # Table 4: Operational & System Profile
    lines += [
        "",
        "## Table 4: System Requirements, Footprint & CPU Efficiency",
        "",
        "| Dimension | " + " | ".join(ENGINE_NAMES[e] for e in present) + " |",
        "|---|" + "|".join("---:" for _ in present) + "|",
    ]

    def cpu_at(e, step_name):
        ls = get_ladders(e)
        vals = [t["phases"][step_name]["cpu_cores"] for t in ls if step_name in t["phases"] and t["phases"][step_name]["cpu_cores"] is not None]
        m = median(vals)
        return "—" if m is None else f"{m:.2f} cores"

    row_add("Runtime & dependencies", lambda e: RUNTIME_INFO[e][0])
    row_add("Read-only immutable index?", lambda e: RUNTIME_INFO[e][1])
    row_add("Recommended RAM (planet)", lambda e: RUNTIME_INFO[e][2])
    row_add("Minimum viable Hetzner server", lambda e: RUNTIME_INFO[e][3])
    row_add("CPU cores used @ 25 req/s (of 4 vCPUs)", lambda e: cpu_at(e, "step25"))
    row_add("CPU cores used @ 50 req/s (of 4 vCPUs)", lambda e: cpu_at(e, "step50"))
    row_add("CPU cores used @ 100 req/s (of 4 vCPUs)", lambda e: cpu_at(e, "step100"))
    row_add("CPU cores used during 3-min sustained", lambda e: f"{get_one(e, 'sustained')['phases']['sustained']['cpu_cores']:.2f} cores" if get_one(e, "sustained") and get_one(e, "sustained")["ready"] and get_one(e, "sustained")["phases"].get("sustained", {}).get("cpu_cores") is not None else "—")

    geo_rev_note = ""
    if geo_rev:
        u_pct = 100.0 * geo_rev["unnamed_geo_ok"] / geo_rev["unnamed_total"] if geo_rev["unnamed_total"] else 0.0
        geo_rev_note = (
            f"- **† GeoRS reverse & warm-up note:** GeoRS `houses` is carried over from v2 (un-warmed, queried with `&layers=house` matching `&layer=house` on Capillary/Photon). "
            f"GeoRS's dump importer (`crates/geors-ingest/src/dump.rs:300-303`) reclassifies any OSM address node that also carries a `name` tag into `Layer::Poi`, "
            f"so `{geo_rev['cap_hit_geo_miss_named']}/{geo_rev['cap_hit_geo_miss']}` (`{100.0*geo_rev['cap_hit_geo_miss_named']/max(1,geo_rev['cap_hit_geo_miss']):.1f}%`) "
            f"of points where Capillary hit #1 and GeoRS missed were named nodes. On unnamed address nodes (`n={geo_rev['unnamed_total']}`), GeoRS scored **`{u_pct:.2f}%`** "
            f"(comparable to Capillary/Photon); querying `&layers=house,poi` is expected to recover most of these named-node misses, though `&layers=house,poi` was not separately re-run."
        )

    lines += [
        "",
        "## Fairness & Audit Notes",
        "",
        "- **Identical corpora verified:** SHA-256 of sorted query IDs matches across all engines for both the 12,000-query stratified `quality` pass and the 6,000-point `houses` reverse pass.",
        "- **Cold-start parity:** Every trial verified `0` resident index bytes via `mincore` before container startup and `0` swap usage throughout.",
        "- **Why GeoRS shows `< 1 req/s` under `p99 < 1 s` (tail-latency SLO, not CPU saturation):** GeoRS is fast at the median (`14.7 ms` in `quality`, `15.9 ms` in 3-min `1/s` sustained using only `0.14` of 4 cores, `180/180` ok) and holds `5 req/s` under `< 2 s` and `24.1 req/s` closed-loop (`peak16`). However, `3.3%–4.4%` of unscoped worldwide town, typo, and short-prefix queries fan out across its 218 country partitions (`GlobalStats::doc_freq` over `MADV_RANDOM` mmaps) with single-query service times of `1.0–9.4 s` even at idle, preventing `p99 < 1 s` at any arrival rate.",
        "- **Consistent sustainable definition (`≥99% ok, p99 < 1 s`):** Tables 1 and 2 use one identical primary threshold, cross-checked against the 3-minute sustained run so small-sample ladder steps (`n=30`) cannot masquerade as sustainable rates. Under the stricter `p99 < 250 ms` tier on the 30 s cold ladder, Photon holds `25 req/s` (`p99 = 174 ms`) while Capillary holds `10 req/s` (`step25 p99 = 321 ms`, though `p50 = 3.1 ms` vs Photon's `16.6 ms`); both latency distributions at `25 req/s` are shown directly in Table 1. Single-seed (`n=1`) `memcap` boundary variance around `p99 ≈ 1 s` accounts for `cap` clearing `step10` at `512M` (`998.7 ms`) while missing at `1G` (`1,150.5 ms`); both `ok99` (`10 → 25 → 50 → 50/s`) and isolated `peak8` (`59 → 93 → 123 → 167/s`) scale strictly monotonically.",
        "- **‡ Isolated `peak16` & `peak8` saturation runs:** For Capillary, Photon, and OpenGeocode, closed-loop saturation trials (`peak16` unconstrained, `peak8` under RAM caps) run in fresh containers with dedicated per-worker HTTP transports after a fixed warmup (500 / 200 queries), eliminating Go LIFO keep-alive pinning and trailing server-side timeouts. GeoRS `peak16`/`peak8` (`‡`) are carried forward from v2 (GeoRS `ladder` `peak16` had zero trailing timeouts and averaged `2.84` cores incl. the 3 s pre-burst pause / `~3.08` active cores; `memcap` `2G`/`4G` had zero trailing timeouts, while `1G` had 4 timeouts in `step2` prior to `peak8`).",
        "- **OpenGeocode serving footprint & RAM-cap behavior:** OpenGeocode's actual serving index (`pack.ogp`) is **`15.5 GB`** (`14.44 GiB`); the `22.8 GB` directory size in `/bench/data/og` included `7.3 GB` of build-time input (`typed-queries-2026-11.tsv.zst`) and build rejection logs (`audit/rejections.jsonl`) not read at serving time. Unconstrained (32 GiB host), OpenGeocode preloads all `15.51 GB` (`14.44 GiB`) at startup (`~22.6 s`); under `--memory 4g`/`8g`/`16g`, OpenGeocode preloads `1.38 GB` (`1.28 GiB`) at startup. All OpenGeocode `memcap` runs use `--lookup-timeout-ms 2000` (matching Go's 2 s open-loop client timeout) and `quality` uses `--lookup-timeout-ms 10000` (matching the 10 s timeout granted to all engines).",
        "- **Warmed-up reverse geocoding & house-number normalization:** Capillary, Photon, and OpenGeocode run a 200-point closed-loop warmup from the tail of the shuffled reverse list before the 6,000-point `reverse` pass (eliminating cold-JVM JIT spikes). Table 3 reports exact OSM `addr:housenumber` matches alongside normalized matches (`norm:`) where formatting canonicalization (stripping CJK `號`/unit suffixes or AU/NZ `unit/number` prefixes) shifts accuracy by ≥ 0.3 pp.",
        "- **Capillary glibc allocator defaults:** Capillary's container runs with `MALLOC_MMAP_THRESHOLD_=131072` and `MALLOC_TRIM_THRESHOLD_=131072` (baked into `container/serve.sh` and `container/server.Dockerfile`) so freed per-request search bitsets return immediately to the OS via `munmap`.",
        geo_rev_note,
        "- **Map source gap:** Capillary (OSM), Photon, and GeoRS use the GraphHopper 261220 OSM export; OpenGeocode and query sampling use the 261221 OSM planet PBF (~25 h delta). Capillary (+ registers) adds open national address registers (512M house numbers) and is reported in its own column.",
    ]

    (BASE / "REPORT.md").write_text("\n".join(line for line in lines if line is not None) + "\n")
    print(f"Wrote {BASE / 'REPORT.md'}, {BASE / 'chart.html'}, {BASE / 'phases_v3.csv'}, {BASE / 'derived_v3.json'}")


if __name__ == "__main__":
    main()
