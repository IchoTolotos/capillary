// Sends random requests and reports every connection that broke. A broken connection is a crash.
// Usage: node fuzz.mjs <base url> <queries.json> <count> <parallel> [seed]
import http from "node:http";
import { readFileSync } from "node:fs";
const [, , base, file, countArg, parallelArg, seedArg] = process.argv;
const count = Number(countArg), parallel = Number(parallelArg), url = new URL(base);
let seed = Number(seedArg ?? 1);
const rnd = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
const int = (n) => Math.floor(rnd() * n), pick = (xs) => xs[int(xs.length)];
const paths = JSON.parse(readFileSync(file, "utf8")).map((q) => q.path);
const odd = ["(", ")", "((((", "-", "/", ",", ".", "'", "\u0000", "ß", "ẞ", "Str", "str.", "straße", "St", "ae", "ue", "7", "7b", "7 b", "12-14", "0", "99999", "00000", "4294967296", "ı", "İ", "é", "́", "漢", "Ж", "😀", "​", "﷽", " ", "  ", "a", "am", "an der", "Berlin", "Köln", "10117"];
const names = ["q", "houses", "limit", "lang", "lat", "lon", "bbox", "layer", "countrycode", "match", "foo", "", "q[]"];
const values = ["", "de", "en", "fr", "xx", "0", "1", "50", "-1", "1e999", "nan", "90", "-90", "180", "-180", "49.5", "8.6", "house", "street", "city", "other", "DE", "name", "5,47,15,55", "180,90,-180,-90", "1,2", "%", "%ff", "%f0%9f", "a".repeat(600), "99999999999999999999999"];
const text = () => { let s = ""; for (let i = int(6); i >= 0; i--) { const r = rnd(); s += (r < 0.6 ? pick(odd) : String.fromCodePoint(32 + int(r < 0.9 ? 95 : 0x2fff))) + (rnd() < 0.6 ? " " : ""); } return s; };
const make = () => {
  const r = rnd();
  if (r < 0.35) return pick(paths);
  if (r < 0.6) { // change a real request a little
    const p = [...decodeURIComponent(pick(paths).split("&")[0].split("=")[1] ?? "")], i = int(p.length + 1), part = (from, to) => p.slice(from, to).join("");
    return `/api?q=${encodeURIComponent(rnd() < 0.5 ? part(0, i) + pick(odd) + part(i) : part(0, i) + part(i + 1 + int(3)))}` + (rnd() < 0.3 ? `&lat=${rnd() * 180 - 90}&lon=${rnd() * 360 - 180}` : "") + (rnd() < 0.2 ? "&match=name" : "") + (rnd() < 0.2 ? "&houses=1" : "") + (rnd() < 0.3 ? `&limit=${1 + int(50)}` : "");
  }
  if (r < 0.8) return `/api?q=${encodeURIComponent(text().replace(/[\ud800-\udfff]/g, "?"))}${rnd() < 0.3 ? "&layer=" + pick(["house", "street", "city"]) : ""}`;
  if (r < 0.87) return `/reverse?lat=${(rnd() * 180 - 90).toFixed(int(9))}&lon=${(rnd() * 360 - 180).toFixed(int(9))}&limit=${1 + int(50)}`;
  if (r < 0.92) return `/reverse?lat=${47.3 + rnd() * 7.7}&lon=${5.9 + rnd() * 9}&limit=${1 + int(50)}${rnd() < 0.5 ? "&layer=house" : ""}`;
  let s = pick(["/api?", "/reverse?", "/status?", "/api/?", "/x?", "/?"]);
  for (let i = int(6); i >= 0; i--) s += `${pick(names)}=${pick(values)}&`;
  return s.replace(/ /g, "+");
};
const agent = new http.Agent({ keepAlive: true, maxSockets: parallel }), statuses = {}, broken = [];
const send = (path) => new Promise((ok) => {
  const req = http.get({ host: url.hostname, port: url.port, path, agent }, (r) => { const parts = []; r.on("data", (d) => parts.push(d)); r.on("end", () => {
    statuses[r.statusCode] = (statuses[r.statusCode] ?? 0) + 1;
    if (r.statusCode === 200) { try { JSON.parse(Buffer.concat(parts)); } catch { broken.push("bad json " + path); } }
    ok(); }); r.on("error", () => { broken.push(path); ok(); }); });
  req.on("error", (e) => { broken.push(`${e.code} ${path}`); ok(); });
});
let sent = 0; const start = performance.now();
await Promise.all(Array.from({ length: parallel }, async () => { while (sent < count) { sent++; await send(make()); } }));
console.log(JSON.stringify({ sent, seconds: Math.round((performance.now() - start) / 1000), statuses, broken: broken.length }));
broken.slice(0, 20).forEach((b) => console.log("  " + b.slice(0, 300)));
agent.destroy();
