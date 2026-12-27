// Repeats a request that crashes the server while normal requests run, and counts what users notice.
// Usage: node crash-test.mjs <base url> <crash query> <seconds>
import http from "node:http";
const [, , base, crash, secondsArg] = process.argv, url = new URL(base), until = performance.now() + Number(secondsArg) * 1000;
const agent = new http.Agent({ keepAlive: true, maxSockets: 16 });
const get = (path) => new Promise((ok) => http.get({ host: url.hostname, port: url.port, path, agent, timeout: 15_000 }, (r) => { r.resume(); r.on("end", () => ok(r.statusCode)); r.on("error", (e) => ok(e.code)); }).on("timeout", function () { this.destroy(); }).on("error", (e) => ok(e.code)));
const normal = {}, bad = {}; const failures = [], start = performance.now();
const worker = async () => { while (performance.now() < until) { const s = await get("/api?q=K%C3%B6ln&limit=1"); normal[s] = (normal[s] ?? 0) + 1; if (s !== 200) failures.push(Math.round(performance.now() - start)); } };
const attacker = async () => { while (performance.now() < until) { const s = await get(`/api?q=${encodeURIComponent(crash)}`); bad[s] = (bad[s] ?? 0) + 1; await new Promise((r) => setTimeout(r, 20)); } };
await Promise.all([worker(), worker(), worker(), worker(), attacker()]);
console.log(JSON.stringify({ normal, crashing: bad, normalFailuresAtMs: failures.slice(0, 30), lastNormalFailureMs: failures.at(-1) ?? null }));
agent.destroy();
