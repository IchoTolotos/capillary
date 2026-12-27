// Types real German addresses in the ways people do, and counts how often the first hit is right.
// Usage: node forms.mjs <sample.jsonl> <count> <name=base url>...
import { readFileSync } from "node:fs";
const [, , file, countArg, ...servers] = process.argv;
let seed = Number(process.env.SEED ?? 7);
const rnd = () => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) / 2147483648);
const rows = readFileSync(file, "utf8").split("\n").filter(Boolean).flatMap((l) => {
  try { return JSON.parse(l.trim().replace(/\}\]\}\}\]\}$/, "}]}")).content ?? []; } catch { return []; }
}).filter((r) => r.housenumber && r.address?.street && r.address?.city && r.postcode && r.centroid);
const picked = Array.from({ length: Math.min(Number(countArg), rows.length) }, () => rows.splice(Math.floor(rnd() * rows.length), 1)[0]);
const plain = (s) => (s ?? "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ß/g, "ss").replace(/str\.?(?= |$)/g, "strasse").replace(/[^\p{L}\p{N}]/gu, "");
const number = (s) => plain((s ?? "").replace(/(\d)[^\p{L}\p{N}]+(?=\d)/gu, "$1x"));
const wrongLetter = (s) => { const i = 1 + Math.floor(rnd() * (s.length - 2)); const k = Math.floor(rnd() * 3); return k === 0 ? s.slice(0, i) + s.slice(i + 1) : k === 1 ? s.slice(0, i) + s[i + 1] + s[i] + s.slice(i + 2) : s.slice(0, i) + s[i] + s.slice(i); };
const forms = {
  "street 5 town": (r) => `${r.address.street} ${r.housenumber} ${r.address.city}`,
  "street 5, 12345 town": (r) => `${r.address.street} ${r.housenumber}, ${r.postcode} ${r.address.city}`,
  "street 5 in town": (r) => `${r.address.street} ${r.housenumber} in ${r.address.city}`,
  "street 5, 2. Etage, 12345 town": (r) => `${r.address.street} ${r.housenumber}, 2. Etage, ${r.postcode} ${r.address.city}`,
  "street 5, 12345 town, Deutschland": (r) => `${r.address.street} ${r.housenumber}, ${r.postcode} ${r.address.city}, Deutschland`,
  "typo in straße": (r) => (/stra(ß|ss)e$/i.test(r.address.street) ? `${r.address.street.replace(/stra(ß|ss)e$/i, "")}${wrongLetter("straße")} ${r.housenumber} ${r.address.city}` : null),
  "typo in the street": (r) => `${wrongLetter(r.address.street)} ${r.housenumber}, ${r.postcode} ${r.address.city}`,
};
const metres = (a, b) => Math.hypot((a[1] - b[1]) * 111320, (a[0] - b[0]) * 111320 * Math.cos((a[1] * Math.PI) / 180));
for (const [form, make] of Object.entries(forms)) {
  const queries = picked.map((r) => [r, make(r)]).filter(([, q]) => q);
  if (!queries.length) { console.log(`${form.padEnd(36)} no such address in the sample`); continue; }
  let line = `${form.padEnd(36)} ${String(queries.length).padStart(5)}`;
  for (const server of servers) {
    const [name, base] = server.split(/=(.*)/s); let right = 0; const times = [], bad = [];
    for (const [r, q] of queries) {
      const start = performance.now(), reply = await (await fetch(`${base}/api?q=${encodeURIComponent(q)}&lang=de&limit=8`)).json(); times.push(performance.now() - start);
      const f = reply.features[0], p = f?.properties ?? {};
      // Right: same number in the same street, within 1,000 m of the address meant.
      const ok = f && number(p.housenumber) === number(r.housenumber) && plain(p.street ?? p.name) === plain(r.address.street) && metres(f.geometry.coordinates, r.centroid) < 1000;
      if (ok) right++; else bad.push(`${q}  ->  ${p.street ?? p.name ?? "nothing"} ${p.housenumber ?? ""}, ${p.postcode ?? ""} ${p.city ?? ""}`);
    }
    times.sort((a, b) => a - b);
    line += ` | ${name} right ${String(right).padStart(5)}  p99 ${times[Math.floor(times.length * 0.99)].toFixed(1).padStart(5)} ms  max ${times.at(-1).toFixed(0).padStart(4)}`;
    if (process.env.SHOW === name) bad.slice(0, 12).forEach((b) => console.log("   " + b));
  }
  console.log(line);
}
