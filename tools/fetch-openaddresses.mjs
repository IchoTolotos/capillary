#!/usr/bin/env node
// Addresses of cities and countries that publish their own and that Overture lacks, from https://openaddresses.io.
// Only the sources of openaddresses.tsv: country, source, licence, whom to name. Somebody has read the licence of each.
// Usage: OPENADDRESSES_TOKEN_FILE=<file> fetch-openaddresses.mjs <countries, like gr,se> <folder>
// Leaves <folder>/<country>/<number>.geojson.gz. The token is free: https://batch.openaddresses.io/profile
import { createWriteStream, mkdirSync, readFileSync } from "node:fs";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

const [countries, folder] = process.argv.slice(2);
const wanted = countries.split(",");
const sources = readFileSync(new URL("openaddresses.tsv", import.meta.url), "utf8").trim().split("\n").map((line) => line.split("\t")).filter(([land]) => wanted.includes(land));
const file = process.env.OPENADDRESSES_TOKEN_FILE;
if (!file) throw new Error("OPENADDRESSES_TOKEN_FILE has to name a file with a token of openaddresses.io");
const headers = { authorization: `Bearer ${readFileSync(file, "utf8").trim()}` };

async function get(path) {
  const answer = await fetch(`https://batch.openaddresses.io/api/${path}`, { headers, signal: AbortSignal.timeout(600_000) });
  if (!answer.ok) throw new Error(`${path}: ${answer.status}`);
  return answer;
}

await Promise.all(sources.map(async ([land, source]) => {
  const found = (await (await get(`data?source=${encodeURIComponent(source)}&layer=addresses`)).json()).filter((d) => d.source === source && d.layer === "addresses");
  if (found.length !== 1) throw new Error(`${source}: ${found.length} results`);
  mkdirSync(`${folder}/${land}`, { recursive: true });
  await pipeline(Readable.fromWeb((await get(`job/${found[0].job}/output/source.geojson.gz`)).body), createWriteStream(`${folder}/${land}/${found[0].job}.geojson.gz`));
  console.error(`${source}: job ${found[0].job} of ${found[0].updated}`);
}));
