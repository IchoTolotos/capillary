// Compares geocoders on a random sample of every country.
// Usage: node bench/europe.mjs <sample.tsv from tools/sample-dump> <houses per country> <report.json> name=url…
// WORLD=1 asks without a list of countries. FEW=<n> takes at most n towns, regions and points per country; PAUSE=<ms> waits after
// every request, HEADERS=<json> goes with it: for servers that others use, too. ONLY=addresses,streets,names,beginnings,points and COUNTRIES=de,at limit the run; SHOW=<name> prints what that server got
// wrong and the first other one got right.
import { readFileSync, writeFileSync } from "node:fs";
const [file, perCountry, out, ...list] = process.argv.slice(2);
const servers = list.map((s) => s.split(/=(.*)/s).slice(0, 2));
const only = new Set((process.env.ONLY ?? "addresses,streets,names,beginnings,points").split(","));
const few = Number(process.env.FEW ?? Infinity), pause = Number(process.env.PAUSE ?? 0), headers = JSON.parse(process.env.HEADERS ?? "{}");
const lands = process.env.COUNTRIES?.split(",");
const CODES = process.env.WORLD ? [] : readFileSync(new URL("../countries.txt", import.meta.url), "utf8").trim().split(",");
let seed = Number(process.env.SEED ?? 11);
const rnd = () => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) / 2147483648);
const sample = {};
for (const l of readFileSync(file, "utf8").split("\n")) {
  const [cc, kind, json] = l.split("\t");
  if (!json || (lands && !lands.includes(cc))) continue;
  ((sample[cc] ??= {})[kind] ??= []).push(JSON.parse(json).content[0]);
}
const plain = (s) => (s ?? "").toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/ß/g, "ss").replace(/str\.?(?= |$)/g, "strasse").replace(/[^\p{L}\p{N}]/gu, "");
// "7 b" is "7B", but "1/2" is not 12.
const number = (s) => plain((s ?? "").replace(/(\d)[^\p{L}\p{N}]+(?=\d)/gu, "$1x"));
const bare = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").replace(/ß/g, "ss").replace(/ł/g, "l").replace(/Ł/g, "L").replace(/ø/g, "o").replace(/Ø/g, "O").replace(/đ/g, "d").replace(/ı/g, "i").toLowerCase();
const wrongLetter = (s) => { const c = [...s], i = 1 + Math.floor(rnd() * (c.length - 2)), k = Math.floor(rnd() * 3); if (k === 0) c.splice(i, 1); else if (k === 1) c.splice(i, 2, c[i + 1] ?? "", c[i]); else c.splice(i, 0, c[i]); return c.join(""); };
const metres = (a, b) => Math.hypot((a[1] - b[1]) * 111320, (a[0] - b[0]) * 111320 * Math.cos((a[1] * Math.PI) / 180));
const refused = {};
const times = Object.fromEntries(servers.map(([n]) => [n, []]));
async function ask([name, base], path, params) {
  const u = new URL(path, base);
  for (const [k, v] of Object.entries(params)) for (const x of [v].flat()) u.searchParams.append(k, x);
  let start = performance.now(), answer = await fetch(u, { headers });
  // Photon refuses requests now and then while its memory is full. Asked again it answers.
  for (let i = 0; !answer.ok && i < 3; i++) { refused[name] = (refused[name] ?? 0) + 1; await answer.text(); start = performance.now(); answer = await fetch(u, { headers }); }
  if (!answer.ok) throw new Error(`${name}: ${answer.status} for ${u} ${await answer.text()}`);
  const features = (await answer.json()).features;
  times[name].push(performance.now() - start);
  if (pause) await new Promise((s) => setTimeout(s, pause));
  return features;
}
const report = {}; const shown = {};
const say = (f) => (f ? `${f.properties.type} ${f.properties.name ?? f.properties.street} ${f.properties.housenumber ?? ""}, ${f.properties.postcode ?? ""} ${f.properties.city ?? ""} ${f.properties.countrycode}` : "nothing");
function count(test, cc, results, text) {
  const all = ((report[test] ??= {})[cc] ??= { n: 0 });
  all.n++;
  for (const [name, ok] of Object.entries(results.ok)) all[name] = (all[name] ?? 0) + Number(ok);
  const me = process.env.SHOW, other = servers.find(([n]) => n !== me)?.[0];
  if (me && !results.ok[me] && (!other || results.ok[other])) { shown[test] = (shown[test] ?? 0) + 1; if (shown[test] <= Number(process.env.MANY ?? 15)) console.log(`${test} ${cc}: ${text}  ->  ${say(results.first[me])}`); }
}
async function test(name, cc, q, params, right) {
  const results = { ok: {}, first: {} };
  for (const s of servers) { const f = await ask(s, "/api", { q, ...params }); results.first[s[0]] = f[0]; results.ok[s[0]] = right(f); }
  count(name, cc, results, q);
}
const address = { limit: 8, lang: "de", layer: ["house", "street"], countrycode: CODES };
const place = (lang) => ({ limit: 5, lang, countrycode: CODES });
// Nodes, ways and areas are numbered separately.
const isObject = (f, r) => String(f.properties.osm_id) === String(r.object_id) && f.properties.osm_type === r.object_type;
// The very object, or one of the same name near it: a town is often mapped twice, as a point and as an area.
const isPlace = (r, within) => (f) => !!f && (isObject(f, r)
  || (!["house", "street"].includes(f.properties.type) && metres(f.geometry.coordinates, r.centroid) < within && Object.values(r.name).some((n) => n.split(";").some((x) => plain(x) === plain(f.properties.name)))));
for (const cc of Object.keys(sample).sort()) {
  const s = sample[cc];
  if (only.has("addresses")) for (const r of (s.house ?? []).slice(0, Number(perCountry))) {
    const a = r.address, town = a.city, code = r.postcode ? `${r.postcode} ` : "";
    // The very house, or the same number in the same street near it.
    const right = (f) => !!f[0] && number(f[0].properties.housenumber) === number(r.housenumber) && (isObject(f[0], r) || (plain(f[0].properties.street ?? f[0].properties.name) === plain(a.street) && metres(f[0].geometry.coordinates, r.centroid) < 1000)
      // The street may be shown as the map writes it: "Rua Doutor Pita" for "Rua Dr Pita".
      || metres(f[0].geometry.coordinates, r.centroid) < 30);
    if (code) await test("street 5, 123 town", cc, `${a.street} ${r.housenumber}, ${code}${town}`, address, right);
    await test("street 5 town", cc, `${a.street} ${r.housenumber} ${town}`, address, right);
    await test("5 street, town", cc, `${r.housenumber} ${a.street}, ${town}`, address, right);
    await test("no accents, lower case", cc, bare(`${a.street} ${r.housenumber}, ${code}${town}`), address, right);
    const typo = wrongLetter(a.street);
    // Two equal letters swapped and a second space are no typos.
    if ([...a.street].length > 5 && typo.replace(/\s+/g, " ") !== a.street) await test("typo in the street", cc, `${typo} ${r.housenumber}, ${code}${town}`, address, right);
  }
  if (only.has("streets")) for (const r of (s.house ?? []).slice(0, Number(perCountry))) {
    const a = r.address, same = (f) => !!f[0] && plain(f[0].properties.street ?? f[0].properties.name) === plain(a.street) && (metres(f[0].geometry.coordinates, r.centroid) < 10000 || plain(f[0].properties.city) === plain(a.city));
    await test("street, town", cc, `${a.street}, ${a.city}`, address, same);
    await test("street town", cc, `${a.street} ${a.city}`, address, same);
  }
  if (only.has("names")) {
    const names = (r) => [...new Set([r.name?.name, r.name?.["name:de"], r.name?.["name:en"]].filter(Boolean))];
    for (const r of (s.big ?? []).slice(0, few)) for (const n of names(r)) await test("well-known town", cc, n, place(n === r.name["name:en"] ? "en" : "de"), (f) => isPlace(r, 20000)(f[0]));
    for (const r of (s.town ?? []).slice(0, Math.min(50, few))) if (r.name?.name) await test("town, region", cc, `${r.name.name}, ${r.address?.county ?? r.address?.state ?? cc}`, place("de"), (f) => isPlace(r, 20000)(f[0]));
    for (const r of (s.region ?? []).slice(0, Math.min(60, few))) for (const n of names(r)) await test("region or island", cc, n, place(n === r.name["name:en"] ? "en" : "de"), (f) => isPlace(r, 20000)(f[0]));
  }
  if (only.has("beginnings")) for (const r of (s.big ?? []).slice(0, Math.min(48, few))) {
    const n = [...(r.name?.["name:de"] ?? r.name?.name ?? "")], letters = {};
    if (n.length < 3) continue;
    for (const server of servers) {
      letters[server[0]] = n.length + 1;
      for (let k = 2; k <= n.length; k++) { const f = await ask(server, "/api", { q: n.slice(0, k).join(""), ...place("de"), layer: ["city", "district", "locality"] }); if (f.some(isPlace(r, 20000))) { letters[server[0]] = k; break; } }
    }
    const all = ((report["letters until the town is offered"] ??= {})[cc] ??= { n: 0 }); all.n++;
    for (const [k, v] of Object.entries(letters)) all[k] = (all[k] ?? 0) + v;
  }
  if (only.has("points")) for (const r of (s.house ?? []).slice(-Math.min(48, few))) {
    const [lon, lat] = [r.centroid[0] + (rnd() - 0.5) * 0.001, r.centroid[1] + (rnd() - 0.5) * 0.0006], near = {};
    for (const server of servers) { const f = await ask(server, "/reverse", { lon, lat, limit: 1, lang: "de", layer: "house" }); near[server[0]] = f[0] ? metres(f[0].geometry.coordinates, [lon, lat]) : Infinity; }
    // The sample knows a house near the point, too.
    const best = Math.min(metres(r.centroid, [lon, lat]), ...Object.values(near));
    count("nearest house to a point", cc, { ok: Object.fromEntries(Object.entries(near).map(([k, v]) => [k, v < best + 5])), first: {} }, `${lat},${lon} ${JSON.stringify(near)}`);
  }
}
for (const [name, byLand] of Object.entries(report)) {
  const sum = {}; for (const row of Object.values(byLand)) for (const [k, v] of Object.entries(row)) sum[k] = (sum[k] ?? 0) + v;
  const ns = servers.map(([n]) => n);
  console.log(name.padEnd(36), String(sum.n).padStart(6), ...ns.map((n) => ` ${n} ${sum[n]}`.padEnd(16)));
  if (ns.length === 2) {
    const better = name.startsWith("letters") ? 1 : -1;
    const worse = Object.entries(byLand).filter(([, r]) => (r[ns[0]] - r[ns[1]]) * better > 0);
    if (worse.length) console.log("    fewer than", ns[1], "in", worse.map(([cc, r]) => `${cc} ${r[ns[0]]}/${r[ns[1]]} of ${r.n}`).join(", "));
  }
}
for (const [n, t] of Object.entries(times)) { if (!t.length) continue; t.sort((a, b) => a - b); console.log(n, `${t.length} requests, p50 ${t[t.length >> 1].toFixed(2)} ms, p95 ${t[Math.floor(t.length * 0.95)].toFixed(2)}, p99 ${t[Math.floor(t.length * 0.99)].toFixed(2)}, max ${t.at(-1).toFixed(0)}`); }
if (Object.keys(refused).length) console.log("requests refused and asked again", JSON.stringify(refused));
writeFileSync(out, JSON.stringify(report, null, 1));
