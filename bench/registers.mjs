// Compares geocoders on addresses from official registers (tools/sample-registers.py). The truth is the point in the
// register, not what either geocoder knows. Both are judged by the same rule: the first answer has the same house
// number and lies near that point.
// Usage: node bench/registers.mjs <sample.tsv> <out.json> name=url…  COUNTRIES=us,ca asks for those instead of countries.txt; SHOW=<name> prints what only the others got right.
import { readFileSync, writeFileSync } from "node:fs";
const [file, out, ...list] = process.argv.slice(2);
const servers = list.map((s) => s.split(/=(.*)/s).slice(0, 2));
const CODES = (process.env.COUNTRIES ?? readFileSync(new URL("../countries.txt", import.meta.url), "utf8").trim()).split(",");
// "7 b" is "7B" and "7-9" is "7/9", but "1/2" is not 12.
const number = (s) => (s ?? "").toLowerCase().replace(/(\d)[^\p{L}\p{N}]+(?=\d)/gu, "$1/").replace(/[^\p{L}\p{N}/]|(?<!\d)\/|\/(?!\d)/gu, "").replace(/^0+(?=.)/, "");
const metres = (a, lat, lon) => Math.hypot((a[1] - lat) * 111320, (a[0] - lon) * 111320 * Math.cos((lat * Math.PI) / 180));
const NEAR = 150;
let seed = 26122026;
const rnd = () => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) / 2147483648);
const wrongLetter = (s) => { const c = [...s], i = 1 + Math.floor(rnd() * (c.length - 2)), k = Math.floor(rnd() * 3); if (k === 0) c.splice(i, 1); else if (k === 1) c.splice(i, 2, c[i + 1] ?? "", c[i]); else c.splice(i, 0, c[i]); return c.join(""); };
const refused = {};
async function ask(name, base, q) {
  const u = new URL("/api", base);
  u.searchParams.set("q", q); u.searchParams.set("limit", "5"); u.searchParams.set("lang", "de");
  for (const l of ["house", "street"]) u.searchParams.append("layer", l);
  for (const c of CODES) u.searchParams.append("countrycode", c);
  for (let i = 0; ; i++) {
    const r = await fetch(u);
    if (r.ok) return (await r.json()).features;
    if (i === 3) throw new Error(`${name}: ${r.status} ${u}`);
    refused[name] = (refused[name] ?? 0) + 1; await r.text();
  }
}
const table = {}, shown = {};
const add = (test, cc, ok, reachable) => {
  for (const key of [cc, "all"]) {
    const row = ((table[test] ??= {})[key] ??= { n: 0, known: 0 });
    row.n++; row.known += Number(reachable);
    for (const [k, v] of Object.entries(ok)) row[k] = (row[k] ?? 0) + Number(v);
  }
};
for (const line of readFileSync(file, "utf8").trim().split("\n")) {
  const [cc, , street, no, code, town, lat, lon] = line.split("\t");
  const place = [code, town].filter(Boolean).join(" ");
  const tests = { "street number, postcode town": `${street} ${no}, ${place}` };
  if (code && town) tests["street number town"] = `${street} ${no} ${town}`;
  // Two equal letters swapped are no typo.
  const typo = [...street].length > 5 ? wrongLetter(street) : street;
  if (typo !== street) tests["typo in the street"] = `${typo} ${no}, ${place}`;
  for (const [test, q] of Object.entries(tests)) {
    const ok = {}, first = {}; let reachable = false;
    for (const [name, base] of servers) {
      const f = await ask(name, base, q);
      const fits = (x) => !!x && number(x.properties.housenumber) === number(no) && metres(x.geometry.coordinates, +lat, +lon) < NEAR;
      ok[name] = fits(f[0]); reachable ||= f.some(fits); first[name] = f[0]?.properties;
    }
    add(test, cc, ok, reachable);
    const me = process.env.SHOW;
    if (me && !ok[me] && Object.values(ok).some(Boolean)) {
      shown[test] = (shown[test] ?? 0) + 1;
      const p = first[me];
      if (shown[test] <= Number(process.env.MANY ?? 40)) console.log(`${test} ${cc}: ${q}  ->  ${p ? `${p.street ?? p.name} ${p.housenumber ?? ""}, ${p.postcode ?? ""} ${p.city ?? ""} ${p.countrycode}` : "nothing"}`);
    }
  }
}
for (const [test, by] of Object.entries(table)) {
  const { n, known, ...right } = by.all, [a, b] = servers.map(([s]) => s);
  console.log(`${test.padEnd(32)} asked ${n}, found by at least one ${known}; right: ${Object.entries(right).map(([k, v]) => `${k} ${v}`).join("  ")}`);
  if (b) console.log("   ", Object.entries(by).filter(([c]) => c !== "all").map(([c, r]) => `${c} ${r[a]}/${r[b]} of ${r.n}`).join(", "));
}
if (Object.keys(refused).length) console.log("refused and asked again", JSON.stringify(refused));
writeFileSync(out, JSON.stringify(table, null, 1));
