// Makes the fixed list of 1,000 mixed requests from raw dump samples.
// Usage: node make-queries.mjs <sample.jsonl> <towns.jsonl> <out.json>
import { readFileSync, writeFileSync } from "node:fs";
const [, , sampleFile, townFile, out] = process.argv;
let seed = Number(process.env.SEED ?? 20261225);
const rnd = () => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) / 2147483648);
const names = new Intl.DisplayNames(["de"], { type: "region" }), country = (r) => (r.country_code ? names.of(r.country_code.toUpperCase()) : "Deutschland");
const pick = (xs) => xs[Math.floor(rnd() * xs.length)];
const read = (f) =>
  readFileSync(f, "utf8").split("\n").filter(Boolean).flatMap((l) => {
    try { return JSON.parse(l.trim().replace(/\}\]\}\}\]\}$/, "}]}")).content ?? []; } catch { return []; }
  });
const rows = read(sampleFile).filter((r) => r.centroid);
const towns = read(townFile).filter((r) => r.name?.name && r.centroid).sort((a, b) => b.importance - a.importance);
const houses = rows.filter((r) => r.housenumber && r.address?.street && r.address?.city && r.postcode);
const pois = rows.filter((r) => r.name?.name && r.address_type === "house" && r.address?.city);
const streets = rows.filter((r) => r.name?.name && r.address_type === "street" && r.address?.city);
console.error({ rows: rows.length, towns: towns.length, houses: houses.length, pois: pois.length, streets: streets.length });
const PLACE = "&lang=de&bbox=-25,34,45,72&layer=city&layer=district&layer=locality&limit=16";
const ANY = "&lang=de&bbox=-25,34,45,72&limit=16";
const ADDRESS = "&lang=de&layer=house&layer=street&limit=8";
const list = [];
const add = (kind, q, rest, want) => list.push({ kind, path: `/api?q=${encodeURIComponent(q)}${rest}`, q, want });
const point = (r) => ({ lat: r.centroid[1], lon: r.centroid[0] });
const typo = (s) => {
  const i = 1 + Math.floor(rnd() * Math.max(1, s.length - 2));
  const how = Math.floor(rnd() * 3);
  if (how === 0) return s.slice(0, i) + s.slice(i + 1);
  if (how === 1) return s.slice(0, i) + s[i + 1] + s[i] + s.slice(i + 2);
  return s.slice(0, i) + "e" + s.slice(i + 1);
};
// Users mostly name well-known towns: half of the picks come from the most important tenth.
const town = () => (rnd() < 0.5 ? pick(towns.slice(0, Math.ceil(towns.length / 10))) : pick(towns));
for (let i = 0; i < 250; i++) {
  const t = town(), n = 1 + Math.floor(rnd() * Math.min(9, t.name.name.length));
  add("typing-town", t.name.name.slice(0, n), PLACE);
}
for (let i = 0; i < 120; i++) { const t = town(); add("town", t.name.name, i % 2 ? ANY : PLACE, { ...point(t), metres: 5000 }); }
for (let i = 0; i < 260; i++) {
  const h = pick(houses), a = h.address, n = h.housenumber;
  const street = i % 3 === 0 ? a.street.replace(/straße$/, "str.").replace(/Straße$/, "Str.") : a.street;
  const q = [`${street} ${n}, ${h.postcode} ${a.city}`, `${street} ${n} ${a.city}`, `${a.city} ${street} ${n}`, `${street} ${n}, ${a.city}, ${country(h)}`][i % 4];
  add("address", q, ADDRESS, { ...point(h), metres: 60, number: n });
}
for (let i = 0; i < 120; i++) {
  const s = pick(streets), n = 4 + Math.floor(rnd() * Math.max(1, s.name.name.length - 3));
  add("typing-street", i % 2 ? s.name.name.slice(0, n) : `${s.address.city} ${s.name.name.slice(0, n)}`, ADDRESS);
}
const long = towns.slice(0, 400).filter((t) => t.name.name.length > 4);
for (let i = 0; i < 80; i++) { const t = pick(long); add("typo", typo(t.name.name), PLACE, { ...point(t), metres: 5000 }); }
for (let i = 0; i < 70; i++) { const p = pick(pois); add("named-place", `${p.name.name} ${p.address.city}`, ANY, { ...point(p), metres: 1000 }); }
for (let i = 0; i < 50; i++) { const p = pick(pois), c = pick(houses); add("near", i % 2 ? p.name.name : town().name.name.slice(0, 5), `&lat=${c.centroid[1]}&lon=${c.centroid[0]}&lang=de&limit=8`); }
for (let i = 0; i < 50; i++) {
  const h = pick(houses);
  list.push({ kind: "reverse", path: `/reverse?lon=${h.centroid[0]}&lat=${h.centroid[1]}&limit=6&lang=de&layer=house`, want: { ...point(h), metres: 15 } });
}
for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
writeFileSync(out, JSON.stringify(list, null, 1));
console.error(list.length);
