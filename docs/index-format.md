# Index file

One read-only file per index. The builder writes it, the server maps it into memory and never changes it.
All numbers are little-endian. `src/index.blood` is the source of truth; raise `VERSION` there with every
change, or an old file opens and breaks in the middle of a search.

- Bytes 0–7: magic. 8–11: version. 16–23: length of the whole file. 64 onwards: offset and length of every
  section. 1024 onwards: length and text of the data date.
- From 4096: **country after country** its entries, details and houses. Then the sections.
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
in groups and streets have numbers that are only good for telling two of one country apart.

Two marks that need a word:

- **Region** (kind 9): islands and regions such as the Allgäu. The dump calls them "other", and so do our answers.
- **Village** (a mark in the standing): houses numbered in their village, like "Berg 47",
  where no street of that name is near. Stored like a street part, but shown only together with a house number;
  without one, the village itself is the answer.

- **Standing**: what a search needs to rule an entry out without looking at it, in 40 bits: points for importance and
  kind (11 bits), kind (4), letters of the shortest name (6), what kind of place it is (4), and the marks of its
  words (15). Every word in a name sets one mark, by its first two letters, so an entry says that "Am" is not in it.
- **Group**: 64 entries in a row with all that belongs to them.

## The share of a country

| What | One item | Content |
|---|---|---|
| Entries | groups | Standing, point, importance, names with their terms, street, houses and area of 64 entries, with all texts. One read, about 5 KB, tells everything about an entry that a search asks |
| Details | 28 bytes | What only a shown entry needs: OSM id, tag, box |
| Houses | 24 bytes | Point, value ("7b" is 7), number as text, OSM id; sorted by street part and number. Czech and Slovak houses like "727/39" stand here twice, by each number |

Entries name a term by the number under which the builder met it first. `RANKS` leads from there to its place in the
alphabet, by which `TERMS` and everything else is sorted.

## Sections

First the **guides**. They are small (27 MB for Germany), lead to everything else, and are loaded when the server
starts:

| Section | One item | Content |
|---|---|---|
| `TERM_FIRST`, `TERM_GUIDE_AT`, `TERM_GUIDE` | u32, u32, text | First term of every page of `TERMS` |
| `ENTRIES_AT` | u64 | Where every group of entries is in the file (upper 40 bits) and its length (lower 24), in units of 8 bytes |
| `BLOCKS` | 24 bytes | For every 64 postings: highest points, shortest name, bits per number, kinds, box, first entry, place in `POSTINGS` |
| `BEGINNINGS` | hash u64, from u32, to u32 | Where the list of a common beginning ("s", "ha") lies in `POSTINGS` |
| `COUNTRIES` | 6 × u32, 2 × u64 | Country code, first entry, end, first house, end, nothing; where its details and its houses are |
| `TYPOS_AT` | u32 | Where the terms of every beginning of a hash are in `TYPOS` |
| `FIRST_HOUSE` | u32 | First house of every group |
| `CELL_GUIDE`, `DOC_CELL_GUIDE` | u64 | Every 256th cell |
| `STRINGS` | 2 bytes length + text | House numbers, tags, streets as addresses write them. A string number is its offset; 0 is empty |
| `RANKS` | u32 | Place in the alphabet of every term |

The rest stays on the disk:

| Section | One item | Content |
|---|---|---|
| `TERMS` | pages of 4 KB | Terms in alphabetical order, each with its numbers: first posting, first range of areas, first posting by street, entries in its areas, points of its best entry. One read per word |
| `POSTINGS` | packed blocks of 64 | Entries by term in the name, then the lists of common beginnings, then named places by term of their street. Each block: distances from one entry to the next, in as many bits as the largest needs (or the numbers as they are, where a block holds several lists); 64 standings; 64 rough places within the box of the block |
| `AREA_RANGES` | 2 × u32 | Entry ranges by term of the area |
| `TYPOS` | u32 | Every term with one letter left out: the first 20 bits of the hash choose the place, each item is the term and as much of the other 12 bits as fits |
| `STANDINGS` | u64 | The standing of every entry, for going through a whole town |
| `OWN_STREETS` | 2 × u32 | House and street, where the address writes the street differently than the map ("Hauptstr." for "Hauptstraße" does not count) |
| `CELLS`, `CELL_HOUSES` | 2 × u64, u32 | Houses by grid cell of 0.002 degrees |
| `DOC_CELLS`, `CELL_DOCS` | 2 × u64, u32 | Named places by the same grid |

## How it is built

The dump holds one country after another, and `build-index.sh` builds while it downloads. Nothing is ever stored twice,
except for a few small lists (step 1), and the memory goes to the largest country, not to the whole map.

1. **Prepare.** While one thread reads a country, others take the next text apart. When the country is complete, a thread joins
   its houses to streets, sorts everything and finds out how much room it takes. What the last step needs goes to a small
   **part** file: postings, standings, grid cells of named places. Several countries can be prepared at once (`prepare`).
2. **Book.** One country after another, in the order of the dump, gets its place in the file and the next free numbers of
   entries, houses, areas, terms and texts from the **ledger** (`Prepared.book`). This takes a moment. It makes the file the
   same every time, however many threads there are.
3. **Finish.** The country writes entries, details and houses to that place, where they stay (`finish`).
4. After the last country, `link.blood` puts all terms in alphabetical order and writes the sections: all that goes across
   countries.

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
   Only if the words are too common for that, the word that narrows the query down most leads.
2. For each block of 64 postings the index knows the best any of its entries can reach. Blocks that cannot beat
   the hits already found are skipped; the most promising ones come first.
3. For the rest, the standing beside each posting rules out most entries without reading anything else.
4. The bound is exact, not an estimate. `capillary-verify` proves it: for random queries with random filters it
   compares the scores with those of a search that skips nothing.
5. A request may look at 250,000 entries at most. After that the reply says `"incomplete": true`.
