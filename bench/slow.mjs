// The slowest requests of a list, best of three. Usage: node bench/slow.mjs <url> <queries.json> [count]
import { readFileSync } from "node:fs";
const [base, file, count = 25] = process.argv.slice(2);
const rows = [];
for (const q of JSON.parse(readFileSync(file, "utf8"))) {
  let best = 1e9, incomplete = false;
  for (let i = 0; i < 3; i++) { const t = performance.now(); const r = await fetch(base + q.path); if (!r.ok) throw new Error(`${r.status} for ${q.path}`); const j = await r.json(), took = performance.now() - t; if (took < best) { best = took; incomplete = !!j.incomplete; } }
  rows.push([best, q.kind, incomplete ? "incomplete" : "", decodeURIComponent(q.path).slice(0, 110)]);
}
rows.sort((a, b) => b[0] - a[0]);
console.log(rows.filter((r) => r[2]).length, "incomplete");
for (const r of rows.slice(0, Number(count))) console.log(r[0].toFixed(1), ...r.slice(1));
