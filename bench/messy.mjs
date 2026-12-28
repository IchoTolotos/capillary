// Real addresses copied from websites, from MESSY STREETS (https://arxiv.org/abs/2609.01612): the share whose first answer lies in the geohash cell
// of the point the website gives, for cells of about 2500, 20 and 0.6 km, and the share that got any answer.
// Usage: node bench/messy.mjs <sample.tsv: address, geohash> name=url…   or, for the paper's own test, node bench/messy.mjs <gold.jsonl> name=url…
// SHOW=<name> prints what that server got wrong, of a .tsv; MANY=<n> of them; FIRST=<n> asks only the first n.
import { readFileSync } from "node:fs";
const [file, ...list] = process.argv.slice(2);
const servers = list.map((s) => s.split(/=(.*)/s).slice(0, 2));
const lines = readFileSync(file, "utf8").trim().split("\n").slice(0, Number(process.env.FIRST ?? 1e9));
// The paper's test asks for one size of cell per row, in ten runs of a hundred each.
const rows = file.endsWith(".jsonl")
  ? lines.map((l) => { const r = JSON.parse(l); return { q: r.input, cell: r.target, run: r.run, sizes: [r.resolution] }; })
  : lines.map((l) => { const [q, cell] = l.split("\t"); return { q, cell, run: 1, sizes: [1, 4, 6] }; });
const LETTERS = "0123456789bcdefghjkmnpqrstuvwxyz";
function cellOf([lon, lat], length) {
  const x = [-180, 180], y = [-90, 90]; let cell = "", bits = 0, n = 0, east = true;
  while (cell.length < length) {
    const [range, v] = east ? [x, lon] : [y, lat], middle = (range[0] + range[1]) / 2;
    bits = bits * 2 + Number(v >= middle); range[v >= middle ? 0 : 1] = middle; east = !east;
    if (++n === 5) { cell += LETTERS[bits]; bits = n = 0; }
  }
  return cell;
}
const told = (f) => (f ? [f.properties.type, f.properties.street ?? f.properties.name, f.properties.housenumber, f.properties.postcode, f.properties.city, f.properties.state, f.properties.countrycode, f.properties.estimated && "estimated"].filter(Boolean).join(" ") : "nothing");
for (const [name, base] of servers) {
  const answers = new Map(), times = [], asked = [...new Set(rows.map((r) => r.q))];
  let next = 0, early = 0;
  await Promise.all(Array.from({ length: Number(process.env.AT_ONCE ?? 8) }, async () => {
    while (next < asked.length) {
      const q = asked[next++], start = performance.now();
      const r = await fetch(`${base}/api?limit=5&q=${encodeURIComponent(q)}`);
      if (!r.ok) throw new Error(`${name}: ${r.status} for ${q}`);
      const reply = await r.json(); times.push(performance.now() - start); early += Number(!!reply.incomplete);
      answers.set(q, reply.features);
    }
  }));
  const runs = [...new Set(rows.map((r) => r.run))];
  const share = (some, fits) => {
    const each = runs.map((run) => { const mine = some.filter((r) => r.run === run); return (100 * mine.filter(fits).length) / mine.length; });
    const mean = each.reduce((a, b) => a + b) / each.length;
    return mean.toFixed(1) + (runs.length > 1 ? ` ± ${(2 * Math.sqrt(each.reduce((a, b) => a + (b - mean) ** 2, 0) / (each.length - 1) / each.length)).toFixed(1)}` : "");
  };
  const hits = (f, r, size) => !!f && cellOf(f.geometry.coordinates, size) === r.cell.slice(0, size);
  const said = [`any answer ${share(rows, (r) => answers.get(r.q).length > 0)}`];
  for (const size of [1, 4, 6]) {
    const some = rows.filter((r) => r.sizes.includes(size));
    said.push(`cells of ${size}: ${share(some, (r) => hits(answers.get(r.q)[0], r, size))} (in the first five ${share(some, (r) => answers.get(r.q).some((f) => hits(f, r, size)))})`);
  }
  times.sort((a, b) => a - b);
  console.log(`${name}: ${said.join(", ")}; ended early ${early} of ${asked.length}; p50 ${times[times.length >> 1].toFixed(1)} p95 ${times[Math.floor(times.length * 0.95)].toFixed(1)} max ${times.at(-1).toFixed(0)} ms`);
  if (process.env.SHOW !== name || file.endsWith(".jsonl")) continue;
  const size = Number(process.env.SIZE ?? 6); let left = Number(process.env.MANY ?? 60);
  for (const r of rows) {
    const f = answers.get(r.q);
    if (left <= 0 || hits(f[0], r, size)) continue;
    left--;
    const at = f.findIndex((x) => hits(x, r, size));
    console.log(`${at > 0 ? `#${at + 1}` : "--"} ${r.q}  ->  ${told(f[0])}${at > 0 ? `  |  ${told(f[at])}` : ""}`);
  }
}
