# Development

Start with the [local build](../README.md#quick-start). Run commands from the repository root.
The scripts use `../capillary-data` by default. Set `CAPILLARY_DATA` to an absolute path to isolate downloads,
binaries and indexes. For the benchmarks, install Node.js and Python 3. The register sampler also uses pyproj and pyshp.

## Source layout

The [Blood modules](../src) cover four main tasks.

- **Import** — `dump` reads Photon data. `registers`, `streets`, `states` and `categories` join house numbers and tags.
- **Storage** — `build`, `house_numbers`, `intern`, `link`, `packed` and `wire` write the [index](index-format.md). `index`, `geo` and `paging` read it.
- **Search** — `text`, `tidy` and `shorts` normalise input. `search` (`search.blood`, `search_query.blood`,
  `search_collect.blood`, `search_judge.blood`) and `rank` select and order results.
  `reverse` finds nearby features. `trust` estimates confidence.
- **HTTP** — `server`, `params`, `batch` and `reply` handle requests and responses.

## Tests and benchmarks

Run the performance and fault tests on an isolated Linux test machine. They start and replace
named Docker containers. The comparison script evicts index files from the file cache.
Use the Luxembourg index for the fault tests. Build a matching Germany (`de`) or Europe (`eu`)
index for the load test. See [measurements and limitations](results.md).

| Command | What it does |
|---|---|
| `./run.sh blood test --release` | Tests, also with `--asan` and `--tsan` (this one needs `CAPILLARY_DOCKER_ARGS="--security-opt seccomp=unconfined"`) |
| `./run.sh /data/bin/capillary-query /data/index/lux.geo "Echternach"` | Shows hits with their points |
| `./run.sh /data/bin/capillary-verify /data/index/lux.geo 3000` | Compares the fast search with one that looks at everything |
| `bench/europe-all.sh <sample.tsv> 125 <out folder> ours=<url> photon=<url>` | Addresses, names, beginnings and points in every country |
| `node bench/states.mjs <sample.tsv> 400 ours=<url> photon=<url>` | American, Canadian and Australian addresses, as people write them |
| `node bench/forms.mjs <sample.jsonl> 1500 ours=<url> photon=<url>` | German addresses in seven ways |
| `python3 -I tools/sample-registers.py <download folder> <out.tsv>`, then `bench/registers-all.sh <out.tsv> <out folder> ours=<url> photon=<url>` | Random addresses from official registers in 23 countries |
| `node bench/geocoder-tester.mjs <checkout>/geocoder_tester/world ours=<url> photon=<url>` | Community test set, [geocoder-tester](https://github.com/geocoders/geocoder-tester) |
| `node bench/messy.mjs <gold.jsonl> ours=<url> photon=<url>` | Addresses copied from websites, [MESSY STREETS](https://arxiv.org/abs/2609.01612) |
| `python3 -I tools/check_fold.py <NormalizationTest.txt> ./run.sh /data/bin/capillary-tokens` | Accents against Unicode's own test file |
| `bench/compare.sh eu bench/queries-eu.json <folder with photon_data>` | Speed against Photon |
| `bench/server-faults.sh` | Crashes, hangs, damaged files |
| `node bench/fuzz.mjs <url> bench/queries-de.json 60000 8` | Random and malformed requests |
| `MEMORY=2g bench/soak.sh 5 max <folder> eu` | Five minutes of load with a memory log |

The load test requires Bash 5.1 or later and Linux with Pss_Anon support. It writes request summaries to `load.jsonl` and per-process memory samples to `memory.txt`.
RSS counts resident mappings. Use the sum of PSS for both processes to apportion shared pages.
The anonymous column uses Linux Pss_Anon. The test stops its container when it finishes.
