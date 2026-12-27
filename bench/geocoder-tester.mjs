// Runs the cases of github.com/geocoders/geocoder-tester, written by the people behind Photon, Nominatim and Addok,
// against several servers. Same rules as there: one of the first `limit` answers (default 1) has every expected value;
// texts are compared without case and accents; "expected_coordinate" is lat,lon,metres.
// Usage: node bench/geocoder-tester.mjs <checkout>/geocoder_tester/world name=url…   SHOW=<name> prints its misses.
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
const [root, ...list] = process.argv.slice(2);
const servers = list.map((s) => s.split(/=(.*)/s).slice(0, 2));
const files = readdirSync(root, { recursive: true }).filter((f) => f.endsWith(".csv") && !/^usa|reverse|airports/.test(f)).sort();
function parse(text) {
  const first = text.slice(0, text.indexOf("\n")), sep = first.split(";").length > first.split(",").length ? ";" : ",", rows = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i], row = rows.at(-1);
    if (quoted) { if (c === '"' && text[i + 1] === '"') { row[row.length - 1] += '"'; i++; } else if (c === '"') quoted = false; else row[row.length - 1] += c; }
    else if (c === '"') quoted = true; else if (c === sep) row.push(""); else if (c === "\n") rows.push([""]); else if (c !== "\r") row[row.length - 1] += c;
  }
  const [head, ...body] = rows.filter((r) => r.length > 1 || r[0]);
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h.trim(), (r[i] ?? "").trim()])));
}
const simple = (s) => String(s ?? "").normalize("NFD").replace(/\p{M}/gu, "").replace(/ß/g, "ss").replace(/ł/g, "l").replace(/Ł/g, "L").toLowerCase().trim();
const metres = (a, lat, lon) => Math.hypot((a[1] - lat) * 111320, (a[0] - lon) * 111320 * Math.cos((lat * Math.PI) / 180));
const fits = (f, row) => Object.entries(row).every(([k, v]) => {
  if (!k.startsWith("expected_") || !v) return true;
  const p = f.properties, key = k.slice(9);
  if (key === "coordinate") { const [lat, lon, m] = v.split(",").map(Number); return metres(f.geometry.coordinates, lat, lon) <= m; }
  // A house has its street in its own field with both servers.
  return simple(p[key]) === simple(v) || (key === "name" && !p.name && simple(`${p.housenumber ?? ""} ${p.street ?? ""}`) === simple(v));
});
// France's and Poland's names need no country of ours; places elsewhere cannot be found by us, so they are left out.
const EUROPE = (lat, lon) => lat > 34 && lat < 72 && lon > -25 && lon < 45;
const all = {};
for (const file of files) {
  const total = { n: 0 };
  for (const row of parse(readFileSync(join(root, file), "utf8"))) {
    if (!row.query || row.skip || !Object.entries(row).some(([k, v]) => k.startsWith("expected_") && v)) continue;
    if (row.expected_coordinate) { const [lat, lon] = row.expected_coordinate.split(",").map(Number); if (!EUROPE(lat, lon)) continue; }
    else if (/^(test_basic|poi)/.test(file)) continue;
    total.n++;
    for (const [name, base] of servers) {
      const u = new URL("/api", base);
      u.searchParams.set("q", row.query); u.searchParams.set("limit", row.limit || "1");
      if (["de", "en", "fr"].includes(row.lang)) u.searchParams.set("lang", row.lang);
      if (row.lat && row.lon) { u.searchParams.set("lat", row.lat); u.searchParams.set("lon", row.lon); }
      let r; for (let i = 0; i < 4 && !(r = await fetch(u)).ok; i++) await r.text();
      const ok = r.ok && (await r.json()).features.slice(0, Number(row.limit || 1)).some((f) => fits(f, row));
      total[name] = (total[name] ?? 0) + Number(ok);
      if (!ok && process.env.SHOW === name) console.log(file, row.query);
    }
  }
  if (!total.n) continue;
  const group = relative(".", file).replace(/france\/[^/]+\/(fuzzy\/)?(test_(postal_relays_|public_buildings_)?addresses)/, "france/$1addresses").replace("addresses_fuzzy.csv", "").replace(/addresses\.csv/, "addresses");
  const g = (all[group] ??= {});
  for (const [k, v] of Object.entries(total)) { g[k] = (g[k] ?? 0) + v; (all["~ total"] ??= {})[k] = (all["~ total"][k] ?? 0) + v; }
}
console.table(all);
