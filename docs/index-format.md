# Index file

Capillary 0.14.0+ uses index format 14. Rebuild older indexes with the matching importer before switching servers. Each index is one read-only file. The builder writes it, the server maps it into memory and never changes it.
All numbers are little-endian. `src/index.blood` is the source of truth; raise `VERSION` there with every
change, or an old file opens and breaks in the middle of a search.

- Bytes 0–7: magic. 8–11: version (`14`). 16–23: length of the whole file. 24–31: how many houses there are.
  32: bytes per term inside packed names (`3` when under 8M terms, `4` for planet). 64 onwards: offset and length of every
  section (34 sections). 1024 onwards: length and text of the data date.
- From 4096: **country after country** its entries with their details, then its houses. Then the sections.
- The header is written last, so a file that was cut off is never accepted. `read_layout` also checks that all
  sections fit together.

## Words used here

- **Entry**: something that can be found. Either a named place, or a *street part*: one street inside one area,
  together with its houses. Houses are not entries; they belong to their street part.
- **Area**: one combination of country, postcode, state, county, town, district and locality.
- **Term**: one simplified word (`hauptstraße` gives `haupt` and `strasse`).

Areas are sorted by country, state, county, town and so on, and entries by area. So everything in one
country, state or town is one range of entry numbers.

Every country begins with a new group of 64 entries, so the last group of the country before may be shorter: its first
word says how many entries it has (`Db.has`). The numbers in between belong to no entry, and no list names them. Texts
have no numbers at all: two are the same if their hash is (`text_key`). Streets have numbers that are only good for telling two of one country apart.

Additional terms used in the layout

- **Region** (kind 9): islands and regions such as the Allgäu. The dump calls them "other", and so do our answers.
- **Village** (a mark in the standing): houses numbered in their village, like "Berg 47",
  where no street of that name is near. Stored like a street part, but shown only together with a house number;
  without one, the village itself is the answer.

- **Standing**: what a search needs to rule an entry out without looking at it, stored flat as a 64-bit word in `STANDING_RAW`:
  points for importance and kind (11 bits), kind (4), letters of the shortest name (6), what kind of place it is (5), and
  a 30-bit double-Bloom word filter (`mark1`/`mark2` across the letters of its words), so a single load rules out entries
  whose names cannot hold a query word.
- **Hint**: the little that the lists say about an entry besides its number: at least so many points less than the best of its
  block, at least so many letters more than the shortest name there.
- **Foreign name**: a name in a language that no answer is written in ("Мюнхен" for Munich). It finds its place, but is never shown.
- **Group**: 64 entries in a row with all that belongs to them.

## The share of a country

| What | One item | Content |
|---|---|---|
| Entries | groups | Standing, point, importance, names with their terms, street, houses and area of 64 entries, with all texts. One read, about 4 KB, tells everything about an entry that a search asks |
| Details | about 14 bytes | What only a shown entry needs: OSM id, tag, box. They lie right behind their group |
| Houses | about 8.5 bytes | Blocks of 64: point, value ("7b" is 7), number as text, OSM id; sorted by street part and number. Czech and Slovak houses like "727/39" stand here twice, by each number |

## How things are packed

`src/packed.blood` has all of it. Nothing gets lost: every number reads back as it was.

- **Houses (`1e-5` deg LEB128 delta blocks).** A block of 64 houses stores a quantized base point (`1e-5` deg, ~1.1 m),
  lowest value, a 64-bit plain-number mask, and delta-varint coordinates, values, OSM IDs and non-plain string offsets.
- **Entries** are packed in groups of 64: nine numbers each, in as many bits as the largest of the group needs, then the
  deduplicated areas of the group (Morton-sorted, 24-bit offsets), then the names. Names that repeat within a group use a
  compact shared-name redirect (`SHARED_NAME = 0x40`), and POI categories carry searchable synonym terms.
- **The lists** of entries (`POSTINGS`) hold only the distance from one entry to the next and two hints of at most 7 bits together.
  Each entry's flat 64-bit standing lives in `STANDING_RAW`, and its quantized bounding box lives in `PLACES` (once per entry,
  however many words lead to it).
- **Plain house numbers** are not stored as text: that of house 17 is "17". `STRINGS` begins with all numbers below 100,000, so their place there is
  known. The others, like "7b", are named by the block.
- **Place boxes** in `PLACES` pack the 64 entries of a group relative to the group's bounding box in at most 8 bits each way.
- **Short numbers** (details and grid cells) are groups of three bits, each with a fourth that says whether another follows.
- **Hashes** (`text.hash` and `text_key`) use `std.hash.mix64(std.hash.fnv1a(bytes))`.

Entries name a term by the number under which the builder met it first. `RANKS` (3 or 4 bytes per entry depending on vocabulary
size) packs each term's alphabetical rank together with its 5-bit letter length, by which `TERMS` and everything else is sorted.

## Sections

First the **guides**. They are small, lead to everything else, and are loaded when the server starts:

| Section | One item | Content |
|---|---|---|
| `TERM_FIRST`, `TERM_GUIDE_AT`, `TERM_GUIDE` | u32, u32, text | First term of every page of `TERMS` |
| `ENTRIES_AT` | u64 | Where every group of entries is in the file (upper 40 bits) and its length (lower 24), in units of 8 bytes |
| `BLOCKS` | 24 bytes | For every 64 postings: highest points, shortest name, bits per number and hint, kinds, box, first entry, place in `POSTINGS` |
| `BEGINNINGS` | hash u64, from u32, to u32 | Where the list of a common beginning ("s", "ha") lies in `POSTINGS` |
| `COUNTRIES` | 6 × u32, u64 | Country code, first entry, end, first house, end, its first place in `HOUSES_AT`; where its houses are |
| `TYPOS_AT` | u32 | Where the terms of every hash bucket start in `TYPOS` (adaptive power-of-two table from 1,024 to 1,048,576 buckets) |
| `FIRST_HOUSE` | u32 | First house of every group |
| `HOUSES_AT` | u32 | Where every block of houses is, counted from the first of the country, and where the last one ends |
| `PLACES_AT` | u32 | Where the packed place boxes of every group are in `PLACES` |
| `CELL_GUIDE`, `DOC_CELL_GUIDE` | 2 × u64 | First cell key and byte offset of every bundle of 32 fine grid cells (`5000` units, ~55 × 37 m) |
| `STRINGS` | 2 bytes length + text | House numbers, tags, streets as addresses write them. A string number is its offset; 0 is empty |
| `RANKS` | 3 or 4 bytes | Alphabetical rank and 5-bit letter length of every term |

The rest stays on the disk (or mapped in RAM, with `FAMOUS_BLOOM` and `TERM_BLOOM` decoded once and shared across workers):

| Section | One item | Content |
|---|---|---|
| `TERMS` | pages of 4 KB | Terms in alphabetical order, grouped in mini-blocks of 8 (`TERM_MINI`) for fast binary search within a page, each with its posting, area-range and street-posting spans, area count and best standing |
| `POSTINGS` | packed blocks of 64 | Entries by term in the name, then the lists of common beginnings, then named places by term of their street. Each block: distances from one entry to the next, in as many bits as the largest needs (or the numbers as they are, where a block holds several lists); 64 hints |
| `AREA_RANGES` | 2 × u32 | Entry ranges by term of the area |
| `TYPOS` | 3 or 4 bytes | Every term with one letter left out: the bucket chooses the slice, each item packs the term and remaining hash tag bits |
| `PLACES` | packed groups of 64 | Where in the box of its group every entry lies, in at most 8 bits each way |
| `OWN_STREETS` | 2 × u32 | House and street, where the address writes the street differently than the map ("Hauptstr." for "Hauptstraße" does not count) |
| `CELLS`, `DOC_CELLS` | bundles of 32 cells | Houses (`CELLS`) and non-street POIs (`DOC_CELLS`) by fine grid cell (~55 × 37 m) |
| `NUMBER_AT` | u32 | Byte offsets into `NUMBER_DOCS` for 16,384 lists, followed by the end offset |
| `NUMBER_DOCS` | variable | Increasing entry IDs per number, stored as unsigned base-128 gaps from zero, low seven bits first |
| `STREET_DOCS`, `STREET_GEOM_AT`, `STREET_GEOM` | u32, u64, varint | Sorted doc IDs of streets with polyline geometry, byte offsets, and `1e-5` deg delta-varint polylines relative to each street's rounded quantized entry coordinate |
| `STANDING_RAW` | u64 | Flat 64-bit standing and 30-bit double-Bloom word marks per entry (1-cycle load, zero bit-unpacking) |
| `FAMOUS_BLOOM`, `FAMOUS_TYPOS` | Bloom, u64 | Cache-line-blocked `sketch.Bloom` and sorted `(hash32 << 32) \| term` table for famous-term typo fast-path |
| `TERM_BLOOM` | Bloom | Cache-line-blocked `sketch.Bloom` of all exact terms in `TERMS` to skip disk lookups for unknown words |
| `STREET_CELL_GUIDE`, `STREET_CELLS` | u64, bundles of 32 | Coarse ~222 × 148 m spatial grid dedicated exclusively to streets |

## House numbers in broad searches

A short prefix such as `9024. So` can match millions of streets. Capillary combines the word matches
for `9024` with the entries listed under that number. This covers numbers used in street names, addresses
and districts. If the number is absent, a street can still rank as a missing-house result. The search lowers
its maximum score before fetching the street record. It keeps the usual postcode rules.

Values from 0 through 9,999 have individual lists. Larger values share the remaining 6,384 lists by
remainder. Suffixes, multiple entrances and collisions may give the same entry ID. Each list stores it
once. The final address check still reads the actual number. Street parts use the same numeric values
as the house records, including both numbers of a Czech or Slovak address. Named places use the first
run of digits after ignoring blanks and dots, matching the text comparison. The shortcut only runs when
one value covers every interpretation of the number.

## How it is built

The dump holds one country after another, and `build-index.sh` builds while it downloads. Nothing is ever stored twice,
except for a few small lists (step 1), and the memory goes to the largest country, not to the whole map.

1. **Prepare.** While one thread reads a country, others take the next text apart. When the country is complete, a thread joins
   its houses to streets, sorts everything and finds out how much room it takes. What the last step needs goes to a small
   **part** file: postings, standings, house-number lists and grid cells. Several countries can be prepared at once (`prepare`).
2. **Book.** One country after another, in the order of the dump, gets its place in the file and the next free numbers of
   entries, houses, areas, terms and texts from the **ledger** (`Prepared.book`). This takes a moment. It makes the file the
   same every time, however many threads there are.
3. **Finish.** The country writes entries, details and houses to that place, where they stay (`finish`).
4. After the last country, `link.blood` puts all terms in alphabetical order and writes the sections: all that goes across
   countries. For each house-number list the linker adjusts the first gap of every country to the global
   entry order and copies its remaining gaps unchanged.

A house joins only streets of its own country.

### Addresses of official registers

When a country is complete and there is a file with the addresses of its register, `registers.blood` adds them before step 1 goes on:

1. They join streets like the houses of the map. Those that find none meet the houses of the map that have the same street name.
2. An address is **known** if the map has the number on that street, within 300 m and with the same postcode. Some registers have no
   postcodes; then the distance alone decides.
3. After that, an address may correct the postcode of a house that is left, within 100 m. Not before: on a street through two towns both have a
   number 17. A street of which no house has its postcode gets that of its nearest house.
4. All others are **added**. Their town, district and state come from the map: from their street, or, if it has not got their postcode, from the nearest
   place that has, up to 2.5 km away. So no town is there twice in two spellings.
5. Often the register has another name for the town: in Finland the map puts a house into its village, and the register into the town that its post goes to.
   If at least one in 50 addresses of an area has such a name, it helps to find everything in that area, but no answer shows it.

"121 Street NW" and "121 Street Northwest" are one street.

Some names are on tens of thousands of houses all over a country ("Rua B" in Brazil). So places are sorted by latitude, those with a postcode also by
postcode, and `nearest` goes outwards from the same latitude until nothing nearer can come.

Houses of a register have no OpenStreetMap id (0), and answers leave it out.

## Made for the disk

A disk needs about 0.1 ms for a read, and hardly more for 32 reads at once. So the number of *rounds* counts: how often a
search must wait before it knows what to read next. A search says all it needs next through `capillary.paging` and only
then looks at it. An ordinary address takes five rounds and about 20 reads:

1. The page of every word in `TERMS`.
2. Areas of every word, and all short lists.
3. Of the long lists, only the parts inside the areas that are left.
4. The groups of the entries that have all words.
5. The houses of those streets.

Never read something in a loop that also uses it. That turns one round into hundreds; load for the whole loop first.

## Why a search is fast

1. The lists alone say which entries have all words in their name, their street or their area (`look_at_common`).
   Of a long list only those blocks are read that reach into what the words before have left. If the words are too
   common for that, the word that narrows the query down most leads. When that finds nothing good soon, the lists are
   tried after all, with much higher limits.
2. For each block of 64 postings the index knows the best any of its entries can reach. Blocks that cannot beat
   the hits already found are skipped; the most promising ones come first.
3. For the rest, the hints beside each posting rule out most entries without reading anything else. What is left waits:
   the standing of an entry is read only when no better hit was found by then. It says which words are not in the name.
   Such a word has to be in the area, and if not too many areas have it, the search knows them all: then it need not look at the entry.
4. A postcode decides like any other word, wherever it is right. Only in countries where a wrong one is forgiven
   there is a second look, at entries without it, and by then the bound counts the points that costs.
5. The bound is exact, not an estimate. `capillary-verify` proves it: for random queries with random filters it
   compares the scores with those of a search that skips nothing.
6. A request may look at 250,000 entries at most. After that the reply says `"incomplete": true`.
