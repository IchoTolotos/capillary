"""Draws a fixed random sample of addresses from official address registers. These are independent of OpenStreetMap,
so they are a fair test for geocoders built from it.
Usage: python3 -I sample-registers.py <folder for downloads> <out.tsv> [addresses per country] [de,at,…]
Needs pyproj and pyshp. Addresses of the sources: github.com/openaddresses/openaddresses (public domain); every
register has its own open licence. Writes country, source, street, number, postcode, town, lat, lon.
"""
import csv, gzip, io, os, random, re, subprocess, sys, zipfile
import pyproj, shapefile

UP = "https://data.openaddresses.io/cache/uploads/"
BOSA = "https://opendata.bosa.be/download/best/openaddress-"
BAN = "https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-"
PRG = "https://opendata.geoportal.gov.pl/prg/adresy/PunktyAdresowe/"
NO = "https://nedlasting.geonorge.no/geonorge/Basisdata/MatrikkelenAdresseLeilighetsniva/CSV/Basisdata_"
def cols(street, number, code, town, lat="", lon=""):
    """Every field is a column name, a column number, or a function of the row."""
    def get(r, k):
        v = k(r) if callable(k) else r[k] if isinstance(k, int) else r.get(k, "") if k else ""
        return "" if v is None else str(v).strip()
    return lambda r: [get(r, k) for k in (street, number, code, town, lat, lon)]
join = lambda *ks, sep="": (lambda r: sep.join(x for x in (str(r[k] or "").strip() for k in ks) if x))
hk = cols("str", join("hnr", "adz"), "postplz", "postonm", "nordwert", "ostwert")       # German house coordinates
hk_plain = cols(14, join(15, 16), None, 10, 19, 18)                                      # the same without a header
be = lambda l: cols(f"streetname_{l}", "house_number", "postcode", f"municipality_name_{l}", "EPSG:4326_lat", "EPSG:4326_lon")
prg = cols("NAZWA_ULC", "NUMER_PORZ", "KOD_POCZT", "NAZWA_MSC")
ban = cols("nom_voie", join("numero", "rep"), "code_postal", "nom_commune", "lat", "lon")
no = cols("adressenavn", lambda r: re.sub(r"-[A-Z]\d{4}$", "", r["offisiellAdresseTekstUtenAdressetilleggsnavn"]).split(" ")[-1], "postnummer", "poststed", "Nord", "Øst")
def cz(r):
    m = re.match(r"^([^,]*?)\s*((?:č\.?(?:p|ev)\.?)?\s*\d+(?:\s*/\s*\d+[a-z]?)?)\s*,.*?(\d{5}|\d{3} \d\d)\s+(\w.*)$", r["alternativeIdentifier"])
    return [m[1], re.sub(r"^č\.?(p|ev)\.?\s*", "", m[2]), m[3], m[4], r["Y"], r["X"]] if m else [""] * 6
def lv(r):
    p = [x.strip() for x in r["STD"].split(",")]; n = r["NOSAUKUMS"]
    return [p[0][: -len(n)].strip() if p[0].endswith(n) else "", n, r["ATRIB"], p[1] if len(p) > 1 else "", "", ""]
# country, name, address of the file, projection, how to read a row, options
SOURCES = [
    ("at", "at", UP + "jeffdefacto/2026-12-17-7c89c/AT-addresses_2026-10-01.csv.zip", 4326, cols("STRASSENNAME", "HNR_ADR_ZUSAMMEN", "PLZ", "ZUSTELLORT", "lat", "lon"), {"file": "AT-addresses.csv"}),
    ("be", "be-bru", BOSA + "bebru.zip", 4326, be("fr"), {}), ("be", "be-vlg", BOSA + "bevlg.zip", 4326, be("nl"), {}), ("be", "be-wal", BOSA + "bewal.zip", 4326, be("fr"), {}),
    ("bg", "bg", UP + "jeffdefacto/2025-01-07-a0j8a/bulgaria.zip", 0, cols("strename", "strnum", None, "ekattefn"), {}),
    ("ch", "ch", "https://data.geo.admin.ch/ch.swisstopo.amtliches-gebaeudeadressverzeichnis/amtliches-gebaeudeadressverzeichnis_ch/amtliches-gebaeudeadressverzeichnis_ch_2056.csv.zip", 2056,
     cols("STN_LABEL", "ADR_NUMBER", lambda r: r["ZIP_LABEL"].split(" ")[0], lambda r: r["ZIP_LABEL"].partition(" ")[2], "ADR_NORTHING", "ADR_EASTING"), {"sep": ";"}),
    ("cz", "cz", UP + "iandees/bbd719/CZ_addresses.csv.zip", 4258, cz, {}),
    ("de", "de-bb", UP + "jeffdefacto/2026-08-04-8nmor/adressen-bb.txt.zip", 25833, hk, {"sep": ";"}),
    ("de", "de-nw", "https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/gebref_EPSG25832_ASCII.zip", 25832, hk_plain, {"sep": ";", "file": "gebref.txt", "plain": 1}),
    ("de", "de-mv", UP + "jeffdefacto/2026-11-17-narbu/mv_alkis_addresses.csv.zip", 25833, cols("street", "number", None, "city", "Y", "X"), {}),
    ("de", "de-ni", UP + "jeffdefacto/2026-12-17-gpchb/ni_alkis_addresses_2026-12-11.csv.zip", 25832, cols("street", "number", None, "city", "Y", "X"), {}),
    ("de", "de-bw", "https://opengeodata.lgl-bw.de/data/hk/hk_bw.zip", 25832, cols("str", join("hnr", "adz"), None, "gmd", "nordwert", "ostwert"), {"sep": ";", "file": "adressen-bw.txt"}),
    ("dk", "dk", UP + "jeffdefacto/2026-03-27-yr8up/dk_addresses.csv.zip", 25832, cols("street", "number", "postcode", "city", "y", "x"), {}),
    ("es", "es", UP + "jeffdefacto/2026-11-11-5r8yr/es_addresses.csv.zip", 4258, cols(join("tipo_vial", "nombre_via", sep=" "), "numero", "cod_postal", "municipio", "Y", "X"), {}),
    ("fi", "fi", UP + "jeffdefacto/2026-09-30-z05q7/open_address.csv.zip", 4326, cols(lambda r: r["address_name_fin"] or r["address_name_swe"], join("number_part_of_address_number", "subdivision_letter_of_address_number"), "postal_code", lambda r: r["postal_office_fin"] or r["postal_office_swe"], "y", "x"), {}),
    ("fr", "fr-33", BAN + "33.csv.gz", 4326, ban, {"sep": ";"}), ("fr", "fr-59", BAN + "59.csv.gz", 4326, ban, {"sep": ";"}), ("fr", "fr-75", BAN + "75.csv.gz", 4326, ban, {"sep": ";"}), ("fr", "fr-67", BAN + "67.csv.gz", 4326, ban, {"sep": ";"}),
    ("gr", "gr", UP + "jeffdefacto/2026-09-29-jcosp/gr_countrywide_addresses.csv.zip", 4326, cols("STREET", "NUMBER", None, "CITY", "LAT", "LON"), {}),
    ("is", "is", "https://hmsstgsftpprodweu001.blob.core.windows.net/fasteignaskra/Stadfangaskra.csv", 4326, cols("HEITI_NF", join("HUSNR", "BOKST"), "POSTNR", None, "N_HNIT_WGS84", "E_HNIT_WGS84"), {}),
    ("it", "it-36", UP + "stepps00/2024-11-04-rofou/IT-36.csv.zip", 4326, cols("DEN_STRADA_COMP", join("NUM_CIVICO", "ESP_BARRATO", sep="/"), None, "DEN_COMUNE", "Y", "X"), {}),
    ("li", "li", "https://service.geo.llv.li/download//getfile.php?theme=officialAdress", 2056, cols("STN_NAME", "ADR_NUMBER", "ZIP_ZIP4", "ZIP_NAME"), {}),
    ("lu", "lu", "https://data.public.lu/fr/datasets/r/2a17ddc2-b961-45ce-83a2-be751d3af9b8", 0, cols("rue", "numero", "code_posta", "localite"), {}),
    ("lv", "lv", "https://data.gov.lv/dati/dataset/6b06a7e8-dedf-4705-a47b-2a7c51177473/resource/b643b1b3-223f-4394-9beb-18524f8b0b82/download/aw_shp.zip", 0, lv, {"file": "Ekas.shp"}),
    ("nl", "nl", UP + "jeffdefacto/2026-06-03-bd3bf/verblijfsobject.csv.zip", 4326, cols("openbare_ruimte_naam", join("huisnummer", "huisletter"), "postcode", "woonplaats_naam", "Y", "X"), {}),
    ("no", "no-03", NO + "03_Oslo_25833_MatrikkelenAdresseLeilighetsniva_CSV.zip", 25833, no, {"sep": ";"}), ("no", "no-46", NO + "46_Vestland_25833_MatrikkelenAdresseLeilighetsniva_CSV.zip", 25833, no, {"sep": ";"}),
    ("pl", "pl-24", PRG + "24/24.zip", 0, prg, {"file": "PRG_PunktyAdresowe_24.shp"}), ("pl", "pl-04", PRG + "04/04.zip", 0, prg, {"file": "PRG_PunktyAdresowe_04.shp"}), ("pl", "pl-16", PRG + "16/16.zip", 0, prg, {"file": "PRG_PunktyAdresowe_16.shp"}),
    ("pt", "pt", UP + "jeffdefacto/2026-02-23-921i3/pt_addresses.csv.zip", 4326, cols("street", "house", "postcode", "city", "lat", "lon"), {}),
    ("rs", "rs", UP + "bogdanbebic/2025-07-31-qneo6/kucni_broj_outputs_20250731_171031.zip", 4326, cols("ulica_ime_lat", "kucni_broj_lat", None, "kat_opstina_ime_lat", "latitude", "longitude"), {}),
    ("si", "si", UP + "jeffdefacto/2026-12-21-n471y/si-countrywide-20261219.zip", 3794, cols(lambda r: r["ULICA_NAZIV"] or r["NASELJE_NAZIV"], join("HS_STEVILKA", "HS_DODATEK"), None, "NASELJE_NAZIV", "N", "E"), {}),
    ("sk", "sk", "https://data.slovensko.sk/download?id=d22c42f3-82b5-450d-b8fb-4245d50a31ec", 4326, cols("ULICA", join("SUPISNE_CISLO", "ORIENTACNE_CISLO_CELE", sep="/"), "PSC", "OBEC", "ADRBOD_Y", "ADRBOD_X"), {"sep": ";"}),
]

def download(folder, name, url):
    """Goes to disk once; the server's file date is not checked."""
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        subprocess.run(["curl", "-sSL", "--fail", "-m", "1800", "-A", "capillary-test", "-o", path + ".part", url], check=True)
        os.rename(path + ".part", path)
    return path

def text_of(raw):
    """A text stream; some registers are UTF-8, some Latin-1."""
    head = raw.peek(1 << 16)[: 1 << 16]
    try: head.decode("utf-8"); enc = "utf-8-sig"
    except UnicodeDecodeError as e: enc = "utf-8-sig" if e.start > len(head) - 4 else "latin-1"
    return io.TextIOWrapper(raw, encoding=enc, errors="replace", newline="")

def rows(path, opt):
    """Yields (row, point or None, projection or None)."""
    csv.field_size_limit(1 << 30)
    magic = open(path, "rb").read(4)
    if magic[:2] == b"\x1f\x8b":
        yield from plain(text_of(io.BufferedReader(gzip.open(path), 1 << 17)), opt); return
    if magic != b"PK\x03\x04":
        yield from plain(text_of(open(path, "rb", buffering=1 << 17)), opt); return
    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if not n.startswith("__MACOSX")]
    shps = [n for n in names if n.lower().endswith(".shp") and n.endswith(opt.get("file", ""))]
    if shps:
        base = shps[0][:-4]
        part = lambda e: next((io.BytesIO(z.read(n)) for n in names if n.lower() == (base + e).lower()), None)
        prj = part(".prj"); crs = pyproj.CRS.from_wkt(prj.read().decode("latin-1")) if prj else None
        cpg = part(".cpg"); enc = cpg.read().decode().strip() if cpg else "utf-8"
        for s in shapefile.Reader(shp=part(".shp"), dbf=part(".dbf"), encoding=enc if enc.lower() != "system" else "utf-8", encodingErrors="replace").iterShapeRecords():
            if s.shape.points: yield s.record.as_dict(), s.shape.points[0], crs
        return
    files = [n for n in names if n.lower().endswith((".csv", ".txt"))]
    if "file" in opt: files = [n for n in files if n.endswith(opt["file"])]
    for n in files or [f for f in names if not f.endswith("/")][:1]:
        yield from plain(text_of(io.BufferedReader(z.open(n), 1 << 17)), opt)

def plain(text, opt):
    reader = csv.reader(text, delimiter=";") if opt.get("plain") else csv.DictReader(text, delimiter=opt.get("sep", ","))
    for r in reader: yield r, None, None

def sample(path, epsg, read, opt, want, rnd):
    """Every row has the same chance, so a house with many flats is drawn more often, for all geocoders alike. More
    than wanted, as such rows are the same address."""
    keep, n, errors = [], 0, 0
    for r, point, crs in rows(path, opt):
        try: street, number, code, town, lat, lon = read(r)
        except (IndexError, KeyError, TypeError) as e:
            errors += 1
            if errors > 1000 and errors > n: raise SystemExit(f"{path}: rows do not fit: {e!r} {str(r)[:300]}")
            continue
        if not street or not re.search(r"\d", number) or re.search(r"\d{6}", number) or not (town or code): continue
        n += 1
        at = len(keep) if len(keep) < want * 3 else rnd.randrange(n)
        if at >= want * 3: continue
        item = (street, number, code, town, point or (lon, lat), crs)
        if at == len(keep): keep.append(item)
        else: keep[at] = item
    rnd.shuffle(keep)
    out, seen = [], set()
    for street, number, code, town, (x, y), crs in keep:
        key = (street, number, code, town)
        if key in seen or len(out) == want: continue
        try: x, y = (float(str(v).replace(",", ".")) for v in (x, y))
        except ValueError: continue
        src = crs or (pyproj.CRS.from_epsg(epsg) if epsg else None)
        if src is None: raise SystemExit(f"{path}: no projection")
        t = TRANSFORMS.setdefault(src.to_wkt(), pyproj.Transformer.from_crs(src, 4326, always_xy=True))
        lon, lat = t.transform(x, y)
        if not (-32 < lon < 46 and 27 < lat < 82): continue
        seen.add(key); out.append([street, number, code, town, f"{lat:.6f}", f"{lon:.6f}"])
    return out, n

TRANSFORMS = {}
# One sample to work on and another one, never looked at in detail, to measure with.
SEED = os.environ.get("SEED", "2026-12-26")
def main():
    folder, target = sys.argv[1:3]
    each = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    only = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else None
    parts = {}
    for s in SOURCES: parts[s[0]] = parts.get(s[0], 0) + 1
    lines = []
    for country, name, url, epsg, read, opt in SOURCES:
        if only and country not in only: continue
        try:
            path = download(folder, name, url)
            got, n = sample(path, epsg, read, opt, -(-each // parts[country]), random.Random(f"{SEED} {name}"))
        except (subprocess.CalledProcessError, zipfile.BadZipFile, SystemExit, StopIteration) as e:
            print(f"{name}: failed: {str(e)[:400]}", file=sys.stderr); continue
        print(f"{name}: {len(got)} of {n} addresses, e.g. {got[0] if got else None}", file=sys.stderr, flush=True)
        lines += ["\t".join([country, name] + [re.sub(r"\s+", " ", v) for v in row]) for row in got]
        if os.environ.get("DELETE"): os.remove(path)
    if not lines: raise SystemExit("no addresses; nothing written")
    open(target, "w", encoding="utf-8").write("\n".join(lines) + "\n")
main()
