"""Checks our simplified words against Unicode's own test file, NormalizationTest.txt.

Usage: python3 -I tools/check_fold.py <NormalizationTest.txt> <command that runs capillary-tokens...>
The same text can be written in several ways (e.g. "é" as one or two characters). Columns 1 to 3 of the file are
such spellings; all must give the same words.
"""
import collections, subprocess, sys, unicodedata

path, command = sys.argv[1], sys.argv[2:]
rows = []
for line in open(path, encoding="utf-8"):
    line = line.split("#")[0].strip()
    if line and not line.startswith("@"):
        rows.append(["".join(chr(int(c, 16)) for c in f.split()) for f in line.split(";")[:5]])
breaks = "\n\r\x0b\x0c\x1c\x1d\x1e\x85  "
rows = [r for r in rows if not any(c in breaks for f in r for c in f)]
# "x" on both sides: a mark alone is no word.
text = "\n".join("x" + f + "x" for r in rows for f in r[:3]) + "\n"
out = subprocess.run(command, input=text.encode(), stdout=subprocess.PIPE, check=True).stdout.decode().split("\n")[:-1]
assert len(out) == len(rows) * 3, (len(out), len(rows) * 3)
# Latin, Greek and Cyrillic, with any accents, are the scripts of the languages we index.
OURS = {"LATIN", "GREEK", "CYRILLIC", "COMBINING", "OHM", "KELVIN", "ANGSTROM"}
ours, others = [], collections.Counter()
checked = 0
for i, r in enumerate(rows):
    scripts = {unicodedata.name(c, "?").split()[0] for c in unicodedata.normalize("NFD", r[0])}
    differs = len(set(out[i * 3 : i * 3 + 3])) > 1
    if scripts <= OURS:
        checked += 1
        if differs:
            ours.append((r[0], out[i * 3 : i * 3 + 3]))
    elif differs:
        others[min(scripts - OURS)] += 1
print(f"Latin, Greek, Cyrillic: {len(ours)} of {checked} differ", ours[:10])
print("Other scripts are kept as written; lines that differ:", others.most_common(8))
sys.exit(len(ours) > 0)
