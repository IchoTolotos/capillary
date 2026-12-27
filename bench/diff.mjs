// Lists requests with a known answer that ours gets wrong or ranks lower than Photon.
import { readFileSync } from "node:fs";
const [, , ours, photon, queries] = process.argv, load = (f) => JSON.parse(readFileSync(f, "utf8"));
const a = load(ours), b = load(photon), q = load(queries);
a.forEach((x, i) => { if (!x || !q[i].want || (x.any && (x.first || !b[i].first))) return;
  console.log(`${x.any ? "rank" : "MISS"} ${x.kind} | ${x.q} | photon ${b[i].first ? "first" : b[i].any ? "in list" : "miss"}\n    ours: ${x.top.slice(0, 2).join("  ||  ")}\n    phot: ${b[i].top.slice(0, 2).join("  ||  ")}`); });
