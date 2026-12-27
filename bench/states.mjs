// Types addresses the way people do in countries with states: "350 5th Ave, New York, NY 10118", and counts right first answers.
// Usage: node bench/states.mjs <sample.tsv from tools/sample-dump> <houses per country> name=url…
// COUNTRIES=us,ca,au limits the run; SHOW=<name> prints what that server got wrong; PAUSE=<ms> waits between requests;
// HEADERS=<json> goes with every request.
import { readFileSync } from "node:fs";
const [file, per, ...list] = process.argv.slice(2);
const servers = list.map((s) => s.split(/=(.*)/s).slice(0, 2)), lands = (process.env.COUNTRIES ?? "us,ca,au").split(",");
const pairs = (s) => Object.fromEntries(s.split(",").map((x) => x.split("=").reverse()));
const STATES = {
  us: pairs("AL=Alabama,AK=Alaska,AZ=Arizona,AR=Arkansas,CA=California,CO=Colorado,CT=Connecticut,DE=Delaware,DC=District of Columbia,FL=Florida,GA=Georgia,HI=Hawaii,ID=Idaho,IL=Illinois,IN=Indiana,IA=Iowa,KS=Kansas,KY=Kentucky,LA=Louisiana,ME=Maine,MD=Maryland,MA=Massachusetts,MI=Michigan,MN=Minnesota,MS=Mississippi,MO=Missouri,MT=Montana,NE=Nebraska,NV=Nevada,NH=New Hampshire,NJ=New Jersey,NM=New Mexico,NY=New York,NC=North Carolina,ND=North Dakota,OH=Ohio,OK=Oklahoma,OR=Oregon,PA=Pennsylvania,RI=Rhode Island,SC=South Carolina,SD=South Dakota,TN=Tennessee,TX=Texas,UT=Utah,VT=Vermont,VA=Virginia,WA=Washington,WV=West Virginia,WI=Wisconsin,WY=Wyoming"),
  ca: pairs("AB=Alberta,BC=British Columbia,MB=Manitoba,NB=New Brunswick,NL=Newfoundland and Labrador,NS=Nova Scotia,ON=Ontario,PE=Prince Edward Island,QC=Québec,SK=Saskatchewan,YT=Yukon,NT=Northwest Territories,NU=Nunavut"),
  au: pairs("NSW=New South Wales,VIC=Victoria,QLD=Queensland,WA=Western Australia,SA=South Australia,TAS=Tasmania,ACT=Australian Capital Territory,NT=Northern Territory"),
};
const SHORT = pairs("St=Street,Ave=Avenue,Rd=Road,Blvd=Boulevard,Dr=Drive,Ln=Lane,Ct=Court,Pl=Place,Ter=Terrace,Pkwy=Parkway,Hwy=Highway,Cir=Circle,Trl=Trail,Sq=Square,Cres=Crescent,N=North,S=South,E=East,W=West,NE=Northeast,NW=Northwest,SE=Southeast,SW=Southwest,Mt=Mount");
const short = (s) => s.split(" ").map((w) => SHORT[w] ?? w).join(" ");
const NAMES = { us: "USA", ca: "Canada", au: "Australia" };
let seed = Number(process.env.SEED ?? 11); const rnd = () => ((seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff) / 2147483648);
const wrongLetter = (s) => { const c = [...s], i = 1 + Math.floor(rnd() * (c.length - 2)), k = Math.floor(rnd() * 3); if (k === 0) c.splice(i, 1); else if (k === 1) c.splice(i, 2, c[i + 1] ?? "", c[i]); else c.splice(i, 0, c[i]); return c.join(""); };
const FORMS = {
  "5 street, town, ST 12345": (r, st) => r.postcode && `${r.housenumber} ${r.address.street}, ${r.address.city}, ${st} ${r.postcode}`,
  "5 short st, town, ST 12345": (r, st) => r.postcode && `${r.housenumber} ${short(r.address.street)}, ${r.address.city}, ${st} ${r.postcode}`,
  "5 short st, town, ST": (r, st) => `${r.housenumber} ${short(r.address.street)}, ${r.address.city}, ${st}`,
  "5 short st, town": (r) => `${r.housenumber} ${short(r.address.street)}, ${r.address.city}`,
  "5 short st, town, State, country": (r, st, cc) => `${r.housenumber} ${short(r.address.street)}, ${r.address.city}, ${r.address.state}, ${NAMES[cc]}`,
  "5 short st, 12345": (r) => r.postcode && `${r.housenumber} ${short(r.address.street)}, ${r.postcode}`,
  "short st, town, ST": (r, st) => `${short(r.address.street)}, ${r.address.city}, ${st}`,
  "typo, town, ST 12345": (r, st) => r.postcode && r.address.street.length > 6 && `${r.housenumber} ${wrongLetter(r.address.street)}, ${r.address.city}, ${st} ${r.postcode}`,
};
const plain = (s) => (s ?? "").toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/[^\p{L}\p{N}]/gu, "");
const number = (s) => plain((s ?? "").replace(/(\d)[^\p{L}\p{N}]+(?=\d)/gu, "$1x"));
const metres = (a, b) => Math.hypot((a[1] - b[1]) * 111320, (a[0] - b[0]) * 111320 * Math.cos((a[1] * Math.PI) / 180));
const headers = JSON.parse(process.env.HEADERS ?? "{}"), pause = Number(process.env.PAUSE ?? 0), sums = {}, times = {};
const say = (f) => (f ? [f.properties.type, f.properties.housenumber, f.properties.name ?? f.properties.street, f.properties.city, f.properties.state, f.properties.postcode, f.properties.countrycode].filter(Boolean).join(" ") : "nothing");
for (const l of readFileSync(file, "utf8").split("\n")) {
  const [cc, kind, json] = l.split("\t"); if (kind !== "house" || !lands.includes(cc)) continue;
  const n = (sums[cc] ??= { asked: 0, forms: {} }); if (n.asked >= Number(per)) continue;
  const r = JSON.parse(json).content[0], st = STATES[cc][r.address?.state] ?? (Object.values(STATES[cc]).includes(r.address?.state) ? r.address.state : null); if (!r.address?.street || !r.address.city || !st || !r.housenumber) continue;
  n.asked++;
  for (const [form, make] of Object.entries(FORMS)) {
    const q = make(r, st, cc); if (!q) continue;
    const row = (n.forms[form] ??= { n: 0 }); row.n++;
    for (const [name, base] of servers) {
      const u = new URL("/api", base); u.searchParams.set("q", q); u.searchParams.set("limit", "5"); u.searchParams.set("lang", "en"); for (const x of ["house", "street"]) u.searchParams.append("layer", x);
      const t = performance.now(), a = await fetch(u, { headers }); if (!a.ok) throw new Error(`${name} ${a.status} ${u}`);
      const f = (await a.json()).features[0]; (times[name] ??= []).push(performance.now() - t);
      const same = f && plain(f.properties.street ?? f.properties.name) === plain(r.address.street), far = f ? metres(f.geometry.coordinates, r.centroid) : Infinity;
      // Without a postcode, any suburb of the town with that street will do.
      const sameTown = f && !q.includes(r.postcode) && plain(f.properties.city) === plain(r.address.city);
      const right = form.startsWith("short") ? same && (far < 5000 || sameTown) : f && number(f.properties.housenumber) === number(r.housenumber) && (String(f.properties.osm_id) === String(r.object_id) || (same && far < 1000) || far < 30 || (sameTown && same));
      row[name] = (row[name] ?? 0) + Number(!!right);
      if (!right && process.env.SHOW === name) console.log(`${form}: ${q}  ->  ${say(f)}`);
      if (pause) await new Promise((s) => setTimeout(s, pause));
    }
  }
}
for (const [cc, n] of Object.entries(sums)) for (const [form, row] of Object.entries(n.forms)) console.log(cc, form.padEnd(34), String(row.n).padStart(5), ...servers.map(([s]) => `${s} ${row[s]} (${((100 * row[s]) / row.n).toFixed(1)} %)`));
for (const [n, t] of Object.entries(times)) { t.sort((a, b) => a - b); console.log(n, `p50 ${t[t.length >> 1].toFixed(1)} ms, p95 ${t[Math.floor(t.length * 0.95)].toFixed(1)}, max ${t.at(-1).toFixed(0)}`); }
