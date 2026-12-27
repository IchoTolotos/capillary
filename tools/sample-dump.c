// Takes a fixed random sample of a dump: per country so many houses, streets, towns, big towns, regions and named
// places. Writes "country<TAB>class<TAB>line", without the geometry. The same dump gives the same sample.
// Another number at the end gives another sample.
// Usage: gcc -O2 -o sample-dump sample-dump.c; zstdcat dump.jsonl.zst | ./sample-dump de,at,ch [number] > sample.tsv
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
enum { HOUSE, STREET, TOWN, BIG, REGION, OTHER, CLASSES };
static const char *names[CLASSES] = {"house", "street", "town", "big", "region", "other"};
static const int most[CLASSES] = {400, 60, 100, 60, 2000, 40};
typedef struct { unsigned long h; char *s; } Row;
static Row *rows[26 * 26][CLASSES]; static int used[26 * 26][CLASSES]; static char wanted[26 * 26];
static void keep(int c, int k, unsigned long h, const char *s, size_t n) {
  if (!rows[c][k]) rows[c][k] = calloc(most[k], sizeof(Row));
  Row *r = rows[c][k]; int at = used[c][k];
  if (at < most[k]) used[c][k]++;
  else { at = 0; for (int i = 1; i < most[k]; i++) if (r[i].h > r[at].h) at = i; if (r[at].h <= h) return; free(r[at].s); }
  r[at].h = h; r[at].s = malloc(n + 4); memcpy(r[at].s, s, n); strcpy(r[at].s + n, s[n] == ',' ? "}]}" : "");
}
static int by_chance(const void *a, const void *b) { unsigned long x = ((const Row *)a)->h, y = ((const Row *)b)->h; return x < y ? -1 : x > y; }
#define HAS(x) (memmem(p, n, x, sizeof(x) - 1) != 0)
int main(int argc, char **argv) {
  unsigned long salt = argc > 2 ? strtoul(argv[2], 0, 10) : 0;
  for (char *a = argc > 1 ? argv[1] : ""; *a; a += a[2] ? 3 : 2) {
    if (a[0] < 'a' || a[0] > 'z' || a[1] < 'a' || a[1] > 'z' || (a[2] && a[2] != ',')) { fprintf(stderr, "countries are written like de,at\n"); return 2; }
    wanted[(a[0] - 'a') * 26 + a[1] - 'a'] = 1;
  }
  size_t cap = 64 << 20, len = 0; char *b = malloc(cap);
  for (;;) {
    if (len == cap) { fprintf(stderr, "a line is longer than 64 MiB\n"); return 1; }
    ssize_t got = read(0, b + len, cap - len);
    if (got < 0) return 1;
    if (got == 0) break;
    len += got; char *p = b, *e = b + len, *q;
    for (; (q = memchr(p, '\n', e - p)); p = q + 1) {
      size_t n = q - p;
      char *cc = memmem(p, n, "\"country_code\":\"", 16), *id = memmem(p, n, "\"object_id\":", 12);
      if (!cc || !id) continue;
      int c = (cc[16] - 'a') * 26 + cc[17] - 'a';
      if (cc[16] < 'a' || cc[16] > 'z' || cc[17] < 'a' || cc[17] > 'z' || !wanted[c]) continue;
      unsigned long h = (strtoul(id + 12, 0, 10) + salt) * 0x9e3779b97f4a7c15ul; h ^= h >> 29; h *= 0xbf58476d1ce4e5b9ul; h ^= h >> 32;
      char *cut = memmem(p, n, ",\"geometry\":", 12); size_t m = cut ? (size_t)(cut - p) : n;
      char *imp = memmem(p, n, "\"importance\":", 13); double importance = imp ? atof(imp + 13) : 0;
      if (HAS("\"address_type\":\"street\"")) { if (HAS("\"city\":")) keep(c, STREET, h, p, m); }
      else if (HAS("\"address_type\":\"state\"") || HAS("\"address_type\":\"county\"") || HAS("\"osm_value\":\"region\"") || HAS("\"osm_value\":\"island\"")) keep(c, REGION, h, p, m);
      else if (HAS("\"address_type\":\"city\"") && HAS("\"name\":")) { keep(c, TOWN, h, p, m); if (importance > 0.45) keep(c, BIG, h, p, m); }
      else if (HAS("\"housenumber\":") && HAS("\"street\":") && HAS("\"city\":")) keep(c, HOUSE, h, p, m);
      else if (HAS("\"name\":{")) keep(c, OTHER, h, p, m);
    }
    len = e - p; memmove(b, p, len);
  }
  if (len) { fprintf(stderr, "the dump ends in the middle of a line\n"); return 1; }
  for (int c = 0; c < 26 * 26; c++) for (int k = 0; k < CLASSES; k++) { qsort(rows[c][k], used[c][k], sizeof(Row), by_chance); for (int i = 0; i < used[c][k]; i++)
    printf("%c%c\t%s\t%s\n", 'a' + c / 26, 'a' + c % 26, names[k], rows[c][k][i].s); }
  return 0;
}
