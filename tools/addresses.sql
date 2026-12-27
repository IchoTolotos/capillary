-- How every register writes an address, for fetch-addresses.sh.

-- "CALLE MAYOR DE LA VILLA" becomes "Calle Mayor de la Villa", other names stay as they are.
CREATE MACRO word(w, first) AS CASE
  WHEN NOT first AND w IN ('de', 'del', 'della', 'delle', 'dello', 'dei', 'degli', 'di', 'da', 'do', 'dos', 'das', 'la', 'las', 'le', 'los', 'el', 'e', 'i', 'y', 'a', 'al', 'alla', 'en', 'na', 'u') THEN w
  WHEN regexp_matches(w, '^[dl]''.') THEN CASE WHEN first THEN upper(w[1]) ELSE w[1] END || '''' || upper(w[3]) || w[4:]
  WHEN regexp_matches(w, '^[0-9]+[a-z]$') THEN upper(w)
  ELSE upper(w[1]) || w[2:] END;
CREATE MACRO spelled(s) AS CASE WHEN s <> upper(s) OR s = lower(s) THEN s
  ELSE array_to_string(list_transform(string_split(lower(s), ' '), lambda w, i : word(w, i = 1)), ' ') END;
-- Italy writes "LOCALITA'" for "LOCALITÀ".
CREATE MACRO accents(s) AS replace(replace(replace(replace(replace(regexp_replace(s, '([AEIOU])''( |$)', '\1`\2', 'g'), 'A`', 'À'), 'E`', 'È'), 'I`', 'Ì'), 'O`', 'Ò'), 'U`', 'Ù');
CREATE MACRO plain(s) AS trim(trim(regexp_replace(replace(replace(coalesce(s, ''), '"', ''), '''''', ''''), '[\s,]+', ' ', 'g')), '''');
-- Short forms of the kinds of streets. In Portugal and Colombia the kind comes first, in Canada last.
CREATE MACRO kinds(land) AS CASE land
  WHEN 'us' THEN MAP {'ST': 'Street', 'DR': 'Drive', 'AVE': 'Avenue', 'AV': 'Avenue', 'RD': 'Road', 'CIR': 'Circle', 'CI': 'Circle', 'CT': 'Court', 'LN': 'Lane',
    'BLVD': 'Boulevard', 'BL': 'Boulevard', 'PL': 'Place', 'TER': 'Terrace', 'TERR': 'Terrace', 'TRL': 'Trail', 'WY': 'Way', 'PKWY': 'Parkway', 'PKY': 'Parkway',
    'HWY': 'Highway', 'CV': 'Cove', 'PT': 'Point', 'RDG': 'Ridge', 'SQ': 'Square', 'XING': 'Crossing', 'EXT': 'Extension', 'HTS': 'Heights', 'ALY': 'Alley',
    'PLZ': 'Plaza', 'LNDG': 'Landing', 'HOLW': 'Hollow', 'BND': 'Bend', 'TRCE': 'Trace', 'TPKE': 'Turnpike', 'CRES': 'Crescent', 'EXPY': 'Expressway', 'FWY': 'Freeway',
    'CRK': 'Creek', 'VW': 'View', 'GLN': 'Glen', 'GRV': 'Grove', 'VLG': 'Village'}
  WHEN 'pt' THEN MAP {'R': 'RUA', 'AV': 'AVENIDA', 'TV': 'TRAVESSA', 'PCT': 'PRACETA', 'PC': 'PRAÇA', 'PÇ': 'PRAÇA', 'ESTR': 'ESTRADA', 'LG': 'LARGO',
    'URB': 'URBANIZAÇÃO', 'BR': 'BAIRRO', 'CAM': 'CAMINHO', 'SIT': 'SÍTIO', 'BC': 'BECO', 'QTA': 'QUINTA', 'CC': 'CALÇADA', 'MTE': 'MONTE', 'AL': 'ALAMEDA',
    'CSL': 'CASAL', 'VR': 'VEREDA', 'CAN': 'CANADA', 'LOTEAM': 'LOTEAMENTO', 'AZ': 'AZINHAGA', 'IMP': 'IMPASSE', 'LAD': 'LADEIRA', 'CPO': 'CAMPO', 'VL': 'VILA',
    'ESC': 'ESCADAS', 'PQ': 'PARQUE', 'JRD': 'JARDIM'}
  WHEN 'co' THEN MAP {'CL': 'CALLE', 'KR': 'CARRERA', 'TV': 'TRANSVERSAL', 'DG': 'DIAGONAL', 'AV': 'AVENIDA', 'AC': 'AVENIDA CALLE', 'AK': 'AVENIDA CARRERA',
    'CQ': 'CIRCULAR', 'PJ': 'PASAJE', 'CT': 'CARRETERA'}
  WHEN 'ca' THEN MAP {'ST': 'Street', 'AVE': 'Avenue', 'RD': 'Road', 'DR': 'Drive', 'CRES': 'Crescent', 'CRT': 'Court', 'PL': 'Place', 'BLVD': 'Boulevard',
    'HWY': 'Highway', 'CIR': 'Circle', 'TERR': 'Terrace', 'PKY': 'Parkway', 'SQ': 'Square', 'PVT': 'Private', 'HTS': 'Heights', 'GDNS': 'Gardens', 'RTE': 'Route',
    'PK': 'Park', 'PT': 'Point', 'SIDERD': 'Sideroad', 'N': 'North', 'S': 'South', 'E': 'East', 'W': 'West', 'O': 'Ouest', 'NW': 'Northwest', 'NE': 'Northeast',
    'SW': 'Southwest', 'SE': 'Southeast'}
  ELSE MAP {'': ''} END;
-- OpenStreetMap writes "仁愛路76巷5弄". Some counties have "G-" for 巷, "H-" for 弄 and "I-" for 號.
CREATE MACRO plain_tw(s) AS translate(replace(replace(replace(s, 'G-', '巷'), 'H-', '弄'), 'I-', '號'), '０１２３４５６７８９', '0123456789');
-- "NW 6th CT" becomes "Northwest 6th Court". A letter that is the name stays: "E Street", "S Street NW", "Avenue E", "County Road E".
CREATE MACRO direction(w) AS MAP {'N': 'North', 'S': 'South', 'E': 'East', 'W': 'West', 'NE': 'Northeast', 'NW': 'Northwest', 'SE': 'Southeast', 'SW': 'Southwest'}[upper(w)];
CREATE MACRO is_direction(w) AS regexp_matches(upper(w), '^([NS]?[EW]|[NS]|(NORTH|SOUTH)?(EAST|WEST)|NORTH|SOUTH)$');
CREATE MACRO is_kind(w) AS regexp_matches(upper(w), '^(ST|STREET|AVE?|AVENUE|RD|ROAD|DR|DRIVE|CT|COURT|LN|LANE|PL|PLACE|WY|WAY|BLVD|BOULEVARD|CIR|CIRCLE|TER|TERRACE)$');
-- New York writes "11 Street" for "11th Street".
CREATE MACRO ordinal(w, next) AS CASE WHEN regexp_matches(w, '^[1-9][0-9]?[0-9]?$') AND w::INTEGER < 300 AND is_kind(next) AND upper(next) NOT IN ('RD', 'ROAD')
  THEN w || CASE WHEN w::INTEGER % 100 IN (11, 12, 13) THEN 'th' WHEN w[-1] = '1' THEN 'st' WHEN w[-1] = '2' THEN 'nd' WHEN w[-1] = '3' THEN 'rd' ELSE 'th' END ELSE w END;
CREATE MACRO written_us(ws) AS array_to_string(list_transform(ws, lambda w, i : CASE
  WHEN i = 1 AND len(ws) > 1 AND direction(w) IS NOT NULL
    AND NOT (is_kind(ws[2]) AND (len(ws) = 2 OR len(ws) = 3 AND is_direction(ws[3]))) THEN direction(w)
  WHEN i = len(ws) AND i > 2 AND direction(w) IS NOT NULL AND upper(ws[1]) NOT IN ('COUNTY', 'STATE', 'CR') THEN direction(w)
  WHEN length(w) = 1 AND NOT regexp_matches(w, '[0-9]') THEN upper(w)
  WHEN i > 1 AND (i = len(ws) OR i = len(ws) - 1 AND is_direction(ws[i + 1])) THEN coalesce(kinds('us')[upper(w)], w)
  WHEN upper(w) = 'HWY' THEN 'Highway'
  WHEN i = 1 AND upper(w) = 'CR' AND regexp_matches(ws[2], '^[0-9]') THEN 'County Road'
  WHEN w = 'Us' THEN 'US'
  WHEN regexp_matches(w, '^[0-9]+(ST|ND|RD|TH)$') THEN lower(w)
  WHEN i < len(ws) AND (i = 1 OR i = 2 AND is_direction(ws[1])) THEN ordinal(w, ws[i + 1])
  ELSE w END), ' ');
CREATE MACRO street_of(land, street) AS CASE
  WHEN land IN ('pt', 'co') THEN coalesce(kinds(land)[split_part(upper(street), ' ', 1)], split_part(street, ' ', 1)) || substr(street, length(split_part(street, ' ', 1)) + 1)
  -- "Fennell AVE E" becomes "Fennell Avenue East", but in Quebec the last E is for "Est".
  WHEN land = 'ca' THEN array_to_string(list_transform(string_split(street, ' '), lambda w, i : CASE
    WHEN i = 1 OR (length(w) < 3 AND regexp_matches(street, '^(rue|RUE|avenue|boulevard|chemin|rang|route|montée|place) ')) THEN w
    ELSE coalesce(kinds('ca')[w], w) END), ' ')
  -- All of these say that the street has no name.
  WHEN land = 'br' AND contains(street, 'SEM DENOMINA') THEN ''
  WHEN land = 'mx' AND regexp_matches(upper(street), '(^| )(NINGUNO|SIN NOMBRE)$') THEN ''
  WHEN land = 'jp' AND contains(street, '大字なし') THEN ''
  WHEN land = 'tw' THEN plain_tw(street)
  WHEN land = 'us' THEN written_us(string_split(spelled(regexp_replace(street, '^#[0-9]+ |<Null> *', '', 'g')), ' '))
  ELSE street END;
-- "ACORN MEADOW Street", "Route des TROIS BAIES": single words in capitals.
CREATE MACRO loud(s) AS CASE WHEN regexp_matches(s, '[A-ZÀ-Ý]{3}') THEN
  array_to_string(list_transform(string_split(s, ' '), lambda w : CASE WHEN regexp_matches(w, '^[A-ZÀ-Ý''-]{3,}$') AND NOT regexp_matches(w, '^[IVX]+$') THEN w[1] || lower(w[2:]) ELSE w END), ' ') ELSE s END;
-- The name of a village without what only says that it is one.
CREATE MACRO bare(place) AS regexp_replace(place, ' (küla|alevik|alev|linn|vald|pag\.|nov\.)$', '');

-- A "unit" is a flat in most countries, but a part of the number in some.
CREATE MACRO house(land, number, unit) AS CASE
  WHEN land = 'ch' AND contains(number, '.') THEN ''                                   -- a shed or a garage
  WHEN land = 'be' THEN split_part(number, '_', 1)
  WHEN land = 'co' THEN regexp_replace(replace(number, ' ', '-'), '(^|-)0+([1-9])', '\1\2', 'g')   -- "08 49" for "8-49"
  WHEN land = 'br' THEN split_part(number, ' (', 1)
  WHEN land = 'mx' THEN CASE WHEN regexp_matches(number, 'MZ|LOTE|LT') THEN regexp_extract(number, '^[0-9]+') ELSE number END
  -- "７５號" on the third floor; "１６" and "之９９號".
  WHEN land = 'tw' THEN regexp_extract(plain_tw(number || CASE WHEN unit[1] = '之' THEN unit ELSE '' END), '^[^號]*號?')
  WHEN unit = '' THEN regexp_replace(number, '\.$', '')
  WHEN land IN ('cz', 'it') THEN number || '/' || unit                                  -- "727/39", "12/B"
  WHEN land IN ('de', 'es', 'fo', 'is', 'nl') AND regexp_matches(unit, '^[A-Za-z]$') THEN number || unit
  WHEN land = 'nl' THEN number || '-' || unit
  WHEN land = 'de' AND regexp_matches(unit, '^[0-9]+$') THEN number || '/' || unit
  ELSE number END;

CREATE MACRO town_of(land, levels, postal) AS CASE
  WHEN land IN ('at', 'ch', 'cz', 'es', 'fi', 'fr', 'hr', 'is', 'li', 'lu', 'lv', 'nl', 'no', 'pt', 'rs',
    'gl', 'nc', 'nz', 'pf', 'sg') THEN levels[1]
  WHEN land = 'lt' THEN regexp_replace(levels[1], ' [a-z]+\.$', '')
  WHEN land = 'de' THEN split_part(levels[2], ',', 1)
  WHEN land = 'it' THEN levels[3]
  WHEN land = 'us' THEN CASE WHEN postal <> '' THEN postal ELSE split_part(levels[2], ', ', -1) END
  WHEN land IN ('be', 'dk', 'ee', 'fo', 'pl', 'si', 'sk', 'au', 'br', 'ca', 'cl', 'co', 'hk', 'jp', 'mx', 'tw', 'uy') THEN levels[2]
  ELSE error('fetch-addresses: nobody has looked at the addresses of ' || land || ' yet') END;
CREATE MACRO district_of(land, levels, postal) AS CASE
  WHEN land IN ('ee', 'pl', 'si', 'sk', 'tw') THEN levels[3]
  WHEN land IN ('at', 'lv', 'nz') THEN levels[2]
  WHEN land IN ('cz', 'no') THEN postal
  ELSE '' END;

-- Where there are no streets, the address is the village and a number.
-- A country has far fewer names of streets than houses, so each name is written out once.
CREATE MACRO addresses(land, files) AS TABLE
  WITH given AS NOT MATERIALIZED (SELECT * REPLACE (plain(street) AS street) FROM read_parquet(files) WHERE lat IS NOT NULL AND lon IS NOT NULL),
    names AS (SELECT name, loud(spelled(accents(street_of(land, name)))) AS street FROM (SELECT DISTINCT street AS name FROM given))
  SELECT lat::VARCHAR AS lat, lon::VARCHAR AS lon, number, CASE WHEN street <> '' THEN street WHEN land IN ('no', 'br', 'cl', 'mx', 'jp') THEN '' WHEN district <> '' THEN bare(district) ELSE bare(town) END AS street, postcode, town, district
  FROM (SELECT lat, lon, plain(house(land, plain(number), plain(unit))) AS number, names.street,
    CASE WHEN land = 'lt' THEN replace(plain(postcode), 'LT-', '')
      WHEN land = 'ca' AND length(plain(postcode)) = 6 THEN plain(postcode)[1:3] || ' ' || plain(postcode)[4:] ELSE plain(postcode) END AS postcode,
    loud(spelled(accents(plain(town_of(land, levels, plain(postal_city)))))) AS town, spelled(plain(district_of(land, levels, postal_city))) AS district
    FROM given JOIN names ON given.street = names.name);
