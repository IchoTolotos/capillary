#!/usr/bin/env node
// The official addresses of one German state from basemap.de Web Vektor (© GeoBasis-DE / BKG, CC BY 4.0). Overture has every
// state but Bavaria. Usage: fetch-basemap.mjs <state, like BY> <area.geojson> > addresses.tsv
// Writes lines like those of fetch-addresses.sh: latitude, longitude, number, street, postcode (never known here), town, district.
import { readFileSync } from "node:fs";
import { once } from "node:events";

const [state, file] = process.argv.slice(2);
const url = "https://sgx.geodatenzentrum.de/gdz_basemapde_vektor/tiles/v2/bm_web_de_3857/15";
const size = 2 ** 15, atOnce = 12;
const area = JSON.parse(readFileSync(file, "utf8"));
const rings = (area.type === "Polygon" ? [area.coordinates] : area.coordinates).flat();

const column = (lon) => ((lon + 180) / 360) * size;
const row = (lat) => ((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * size;
const longitude = (x) => (x / size) * 360 - 180;
const latitude = (y) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / size))) * 180) / Math.PI;

// All tiles the area touches: those its border passes, and row by row those between.
function tiles() {
  const found = new Set(), crossings = new Map();
  for (const ring of rings) for (let i = 1; i < ring.length; i++) {
    const [ax, ay, bx, by] = [column(ring[i - 1][0]), row(ring[i - 1][1]), column(ring[i][0]), row(ring[i][1])];
    const steps = Math.ceil(Math.max(Math.abs(bx - ax), Math.abs(by - ay)) * 8) + 1;
    for (let s = 0; s <= steps; s++) found.add(`${Math.floor(ax + ((bx - ax) * s) / steps)}/${Math.floor(ay + ((by - ay) * s) / steps)}`);
    for (let y = Math.ceil(Math.min(ay, by) - 0.5); y + 0.5 < Math.max(ay, by); y++) {
      if (!crossings.has(y)) crossings.set(y, []);
      crossings.get(y).push(ax + ((y + 0.5 - ay) / (by - ay)) * (bx - ax));
    }
  }
  for (const [y, xs] of crossings) {
    xs.sort((a, b) => a - b);
    for (let i = 0; i + 1 < xs.length; i += 2) for (let x = Math.floor(xs[i]); x <= xs[i + 1]; x++) found.add(`${x}/${y}`);
  }
  return [...found].sort();
}

// The parts of a protobuf message: [field number, number or bytes].
function* fields(bytes) {
  let at = 0;
  const varint = () => { let n = 0, m = 1, b; do { b = bytes[at++]; n += (b & 127) * m; m *= 128; } while (b > 127); return n; };
  while (at < bytes.length) {
    const key = varint(), kind = key & 7;
    if (kind === 0) yield [key >> 3, varint()];
    else if (kind === 2) { const n = varint(); yield [key >> 3, bytes.subarray(at, (at += n))]; }
    else if (kind === 1 || kind === 5) at += kind === 1 ? 8 : 4;
    else throw new Error(`unknown protobuf kind ${kind}`);
  }
}
function numbers(bytes) {
  const out = [];
  for (let at = 0; at < bytes.length; ) { let n = 0, m = 1, b; do { b = bytes[at++]; n += (b & 127) * m; m *= 128; } while (b > 127); out.push(n); }
  return out;
}
const text = (bytes) => Buffer.from(bytes).toString("utf8");
const signed = (n) => (n % 2 ? -(n + 1) / 2 : n / 2);

function* addresses(tile, x, y) {
  for (const [n, layer] of fields(tile)) {
    if (n !== 3) continue;
    let name = "", extent = 4096;
    const keys = [], values = [], features = [];
    for (const [k, v] of fields(layer)) {
      if (k === 1) name = text(v); else if (k === 2) features.push(v); else if (k === 3) keys.push(text(v));
      else if (k === 4) { let value = ""; for (const [t, s] of fields(v)) value = t === 1 ? text(s) : String(s); values.push(value); }
      else if (k === 5) extent = v;
    }
    if (name !== "Adresse") continue;
    for (const f of features) {
      let tags = [], geometry = [];
      for (const [k, v] of fields(f)) if (k === 2) tags = numbers(v); else if (k === 4) geometry = numbers(v);
      const a = {};
      for (let i = 0; i < tags.length; i += 2) a[keys[tags[i]]] = values[tags[i + 1]];
      const px = signed(geometry[1]), py = signed(geometry[2]);
      // What lies beyond the edge is in the next tile as well.
      if (px < 0 || py < 0 || px >= extent || py >= extent) continue;
      yield { ...a, lat: latitude(y + py / extent), lon: longitude(x + px / extent) };
    }
  }
}

async function load(tile) {
  for (let turn = 0; ; turn++) {
    try {
      const reply = await fetch(`${url}/${tile}.pbf`, { signal: AbortSignal.timeout(30_000) });
      if (reply.status === 404) return new Uint8Array();
      if (reply.ok) return new Uint8Array(await reply.arrayBuffer());
      throw new Error(`status ${reply.status}`);
    } catch (error) {
      if (turn === 6) throw new Error(`${tile}: ${error.message}`);
      await new Promise((done) => setTimeout(done, 500 * 2 ** turn));
    }
  }
}

const list = tiles(), clean = (s) => (s ?? "").replace(/[\t\n\r]+/g, " ").trim();
let next = 0, done = 0, count = 0;
await Promise.all(Array.from({ length: atOnce }, async () => {
  while (next < list.length) {
    const tile = list[next++], [x, y] = tile.split("/").map(Number);
    let lines = "";
    for (const a of addresses(await load(tile), x, y)) {
      if (a.land !== state || !a.hausnummer || !a.strasse) continue;
      lines += [a.lat.toFixed(7), a.lon.toFixed(7), clean(a.hausnummer), clean(a.strasse), "", clean(a.ort), clean(a.ortsteil)].join("\t") + "\n";
      count++;
    }
    if (lines && !process.stdout.write(lines)) await once(process.stdout, "drain");
    if (++done % 10_000 === 0) console.error(`${done} of ${list.length} tiles, ${count} addresses`);
  }
}));
console.error(`${done} tiles, ${count} addresses`);
