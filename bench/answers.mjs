// Saves every answer to a list of requests, or compares the answers with saved ones, byte by byte.
// Usage: node bench/answers.mjs <url> <queries.json> <file> [--save]
import http from "node:http";
import { readFileSync, writeFileSync } from "node:fs";
const [, , base, queries, file, mode] = process.argv;
const agent = new http.Agent({ keepAlive: true, maxSockets: 16 });
const lands = readFileSync(new URL("../countries.txt", import.meta.url), "utf8").trim().split(",").map((c) => `&countrycode=${c}`).join("");
const paths = [...new Set(JSON.parse(readFileSync(queries, "utf8")).map((q) => (q.path.startsWith("/api") ? q.path + lands : q.path)))];
const get = (path) => new Promise((ok, bad) => http.get(base + path, { agent }, (r) => {
  const parts = []; r.on("data", (d) => parts.push(d)); r.on("end", () => ok(`${r.statusCode} ${Buffer.concat(parts)}`)); r.on("error", bad);
}).on("error", bad));
const old = mode === "--save" ? null : JSON.parse(readFileSync(file, "utf8")), answers = {};
let next = 0, same = 0, cut = 0, first = 0; const names = (a) => { try { return JSON.parse(a.slice(4)).features.map((f) => JSON.stringify(f)); } catch { return []; } }; const other = [];
await Promise.all(Array.from({ length: 16 }, async () => {
  while (next < paths.length) {
    const p = paths[next++], a = await get(p); answers[p] = a;
    if (!old) continue;
    // Where a search ran out of time or work, the answer may differ.
    if (a.includes('"incomplete"') || old[p]?.includes('"incomplete"')) cut++;
    else if (a === old[p]) same++;
    else { other.push(p); if (names(a).length && names(a)[0] === names(old[p])[0]) first++; }
  }
}));
if (!old) { writeFileSync(file, JSON.stringify(answers)); console.log(`${paths.length} answers saved, ${Object.values(answers).filter((a) => a.includes('"incomplete"')).length} incomplete`); }
else { console.log(`${paths.length} asked: ${same} the same, ${other.length} different (${first} of them with the same first result), ${cut} incomplete`); for (const p of other.slice(0, Number(process.env.SHOW ?? 12))) console.log("  " + decodeURIComponent(p.split("&countrycode")[0])); }
agent.destroy();
