-- How every register writes an address, for fetch-addresses.sh.

-- "CALLE MAYOR DE LA VILLA" becomes "Calle Mayor de la Villa", other names stay as they are.
CREATE MACRO word(w, first) AS CASE
  WHEN NOT first AND w IN ('de', 'del', 'della', 'delle', 'dello', 'dei', 'degli', 'di', 'da', 'do', 'dos', 'das', 'la', 'las', 'le', 'los', 'el', 'e', 'i', 'y', 'a', 'al', 'alla', 'en', 'na', 'u') THEN w
  WHEN regexp_matches(w, '^[dl]''.') THEN CASE WHEN first THEN upper(w[1]) ELSE w[1] END || '''' || upper(w[3]) || w[4:]
  ELSE upper(w[1]) || w[2:] END;
CREATE MACRO spelled(s) AS CASE WHEN s <> upper(s) OR s = lower(s) THEN s
  ELSE array_to_string(list_transform(string_split(lower(s), ' '), lambda w, i : word(w, i = 1)), ' ') END;
-- Italy writes "LOCALITA'" for "LOCALITÀ".
CREATE MACRO accents(s) AS replace(replace(replace(replace(replace(regexp_replace(s, '([AEIOU])''( |$)', '\1`\2', 'g'), 'A`', 'À'), 'E`', 'È'), 'I`', 'Ì'), 'O`', 'Ò'), 'U`', 'Ù');
CREATE MACRO plain(s) AS trim(trim(regexp_replace(replace(replace(coalesce(s, ''), '"', ''), '''''', ''''), '[\s,]+', ' ', 'g')), '''');
-- "R JOAQUIM" is "RUA JOAQUIM".
CREATE MACRO street_of(land, street) AS CASE
  WHEN land <> 'pt' THEN street
  ELSE coalesce(MAP {'R': 'RUA', 'AV': 'AVENIDA', 'TV': 'TRAVESSA', 'PCT': 'PRACETA', 'PC': 'PRAÇA', 'PÇ': 'PRAÇA', 'ESTR': 'ESTRADA', 'LG': 'LARGO',
    'URB': 'URBANIZAÇÃO', 'BR': 'BAIRRO', 'CAM': 'CAMINHO', 'SIT': 'SÍTIO', 'BC': 'BECO', 'QTA': 'QUINTA', 'CC': 'CALÇADA', 'MTE': 'MONTE', 'AL': 'ALAMEDA',
    'CSL': 'CASAL', 'VR': 'VEREDA', 'CAN': 'CANADA', 'LOTEAM': 'LOTEAMENTO', 'AZ': 'AZINHAGA', 'IMP': 'IMPASSE', 'LAD': 'LADEIRA', 'CPO': 'CAMPO', 'VL': 'VILA',
    'ESC': 'ESCADAS', 'PQ': 'PARQUE', 'JRD': 'JARDIM'}[split_part(upper(street), ' ', 1)], split_part(street, ' ', 1))
    || substr(street, length(split_part(street, ' ', 1)) + 1) END;
-- The name of a village without what only says that it is one.
CREATE MACRO bare(place) AS regexp_replace(place, ' (küla|alevik|alev|linn|vald|pag\.|nov\.)$', '');

-- A "unit" is a flat in most countries, but a part of the number in some.
CREATE MACRO house(land, number, unit) AS CASE
  WHEN land = 'ch' AND contains(number, '.') THEN ''                                   -- a shed or a garage
  WHEN land = 'be' THEN split_part(number, '_', 1)
  WHEN unit = '' THEN regexp_replace(number, '\.$', '')
  WHEN land IN ('cz', 'it') THEN number || '/' || unit                                  -- "727/39", "12/B"
  WHEN land IN ('de', 'es', 'fo', 'is', 'nl') AND regexp_matches(unit, '^[A-Za-z]$') THEN number || unit
  WHEN land = 'nl' THEN number || '-' || unit
  WHEN land = 'de' AND regexp_matches(unit, '^[0-9]+$') THEN number || '/' || unit
  ELSE number END;

CREATE MACRO town_of(land, levels, postal) AS CASE
  WHEN land IN ('at', 'ch', 'cz', 'es', 'fi', 'fr', 'hr', 'is', 'li', 'lu', 'lv', 'nl', 'no', 'pt', 'rs') THEN levels[1]
  WHEN land = 'lt' THEN regexp_replace(levels[1], ' [a-z]+\.$', '')
  WHEN land = 'de' THEN split_part(levels[2], ',', 1)
  WHEN land = 'it' THEN levels[3]
  WHEN land IN ('be', 'dk', 'ee', 'fo', 'pl', 'si', 'sk') THEN levels[2]
  ELSE error('fetch-addresses: nobody has looked at the addresses of ' || land || ' yet') END;
CREATE MACRO district_of(land, levels, postal) AS CASE
  WHEN land IN ('ee', 'pl', 'si', 'sk') THEN levels[3]
  WHEN land IN ('at', 'lv') THEN levels[2]
  WHEN land IN ('cz', 'no') THEN postal
  ELSE '' END;

-- Where there are no streets, the address is the village and a number.
CREATE MACRO addresses(land, files) AS TABLE
  SELECT lat::VARCHAR AS lat, lon::VARCHAR AS lon, number, CASE WHEN street <> '' THEN street WHEN land = 'no' THEN '' WHEN district <> '' THEN bare(district) ELSE bare(town) END AS street, postcode, town, district
  FROM (SELECT lat, lon, plain(house(land, plain(number), plain(unit))) AS number, spelled(accents(street_of(land, plain(street)))) AS street,
    CASE WHEN land = 'lt' THEN replace(plain(postcode), 'LT-', '') ELSE plain(postcode) END AS postcode,
    spelled(accents(plain(town_of(land, levels, postal_city)))) AS town, spelled(plain(district_of(land, levels, postal_city))) AS district
    FROM read_parquet(files) WHERE lat IS NOT NULL AND lon IS NOT NULL);
