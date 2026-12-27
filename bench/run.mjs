// Sends the request list and prints latency percentiles; checks answers where one is known.
// Asks only for the countries in countries.txt. Usage: node run.mjs <base url> <queries.json> <parallel> [rounds] [--answers out.json] [--kinds]
import http from "node:http";
import { readFileSync, writeFileSync } from "node:fs";
const [, , base, file, parallelArg, roundsArg] = process.argv;
const parallel = Number(parallelArg), rounds = Number(roundsArg?.startsWith("--") ? 1 : (roundsArg ?? 1));
const answersAt = process.argv.indexOf("--answers");
const url = new URL(base), agent = new http.Agent({ keepAlive: true, maxSockets: parallel });
const list = JSON.parse(readFileSync(file, "utf8"));
const lands = readFileSync(new URL("../countries.txt", import.meta.url), "utf8").trim().split(",").map((c) => `&countrycode=${c}`).join("");
for (const q of list) if (q.path.startsWith("/api")) q.path += lands;
const get = (path) => new Promise((ok, bad) => {
  const t = process.hrtime.bigint();
  http.get({ host: url.hostname, port: url.port, path, agent }, (r) => {
    const parts = []; r.on("data", (d) => parts.push(d));
    r.on("end", () => ok({ ms: Number(process.hrtime.bigint() - t) / 1e6, status: r.statusCode, body: Buffer.concat(parts) })); r.on("error", bad);
  }).on("error", bad);
});
const metres = (a, b) => Math.hypot((a.lat - b.lat) * 111320, (a.lon - b.lon) * 111320 * Math.cos((a.lat * Math.PI) / 180));
// "5 A" is "5A".
const number = (s) => (s ?? "").toLowerCase().replace(/[ .]/g, "");
const jobs = []; for (let r = 0; r < rounds; r++) jobs.push(...list.map((q, i) => ({ q, i })));
const times = [], byKind = {}, answers = []; let next = 0, bad = 0;
const start = performance.now();
await Promise.all(Array.from({ length: parallel }, async () => {
  while (next < jobs.length) {
    const { q, i } = jobs[next++], r = await get(q.path);
    const k = (byKind[q.kind] ??= { ms: [], known: 0, first: 0, any: 0 });
    if (r.status === 200) { times.push(r.ms); k.ms.push(r.ms); } else bad++;
    if (answersAt > 0 || (q.want && rounds === 1 && parallel === 1)) {
      const f = r.status === 200 ? JSON.parse(r.body).features : [];
      const fits = (x) => metres(q.want, { lat: x.geometry.coordinates[1], lon: x.geometry.coordinates[0] }) <= q.want.metres && (!q.want.number || number(x.properties.housenumber) === number(q.want.number));
      if (q.want && jobs.length === list.length) { k.known++; if (f[0] && fits(f[0])) k.first++; if (f.some(fits)) k.any++; }
      answers[i] = { kind: q.kind, q: q.q ?? q.path, first: !q.want || !!(f[0] && fits(f[0])), any: !q.want || f.some(fits), top: f.slice(0, 3).map((x) => { const p = x.properties; return [p.type, p.name ?? `${p.street} ${p.housenumber}`, p.postcode, p.district, p.city, p.state].filter(Boolean).join(" · "); }) };
    }
  }
}));
if (!times.length) { console.log(`none of ${bad} requests was answered`); process.exit(1); }
const wall = (performance.now() - start) / 1000;
const pct = (xs, p) => { if (!xs.length) return NaN; const s = [...xs].sort((a, b) => a - b); return +s[Math.min(s.length - 1, Math.floor(p * s.length))].toFixed(2); };
console.log(JSON.stringify({ parallel, requests: times.length + bad, bad, perSecond: Math.round(times.length / wall), p50: pct(times, 0.5), p95: pct(times, 0.95), p99: pct(times, 0.99), max: pct(times, 1) }));
if (process.argv.includes("--kinds")) for (const [k, v] of Object.entries(byKind)) console.log(`  ${k.padEnd(14)} p50 ${pct(v.ms, 0.5)}  p95 ${pct(v.ms, 0.95)}  max ${pct(v.ms, 1)}` + (v.known ? `  first ${v.first}/${v.known}  any ${v.any}/${v.known}` : ""));
if (answersAt > 0) writeFileSync(process.argv[answersAt + 1], JSON.stringify(answers, null, 1));
agent.destroy();
