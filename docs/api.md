# HTTP API

Run the [quick start](../README.md#quick-start) first. The examples use the Luxembourg index
and the shell variable `url` from that guide.

## Autocomplete and geocoding

```sh
curl -fsSG "$url/autocomplete" --data-urlencode 'q=Luxem' --data 'limit=3'
curl -fsSG "$url/geocode" --data-urlencode 'q=Rue de la Gare 5, Bettange-sur-Mess'
curl -fsSG "$url/structured" --data-urlencode 'street=Rue de la Gare' \
  --data 'housenumber=5&postcode=4975&country=LU'
```

`/api` and `/autocomplete` treat the last word as a possible prefix.
`/geocode` and `/structured` use the full input and return a confidence score.
Send `q` or provide individual fields from `street`, `housenumber`, `district`, `postcode`, `city`,
`county`, `state` and `country`. A two-letter country code restricts results to that country.

Search responses use GeoJSON `FeatureCollection` objects. Read `features[0]` for the best match
when the array is nonempty. Point coordinates are in `[longitude, latitude]` order.

- **Confidence** estimates the probability that a result is within 1 km of the intended point.
  The score ranges from 0 to 0.99. See [calibration results](results.md#confidence).
- **Estimated house numbers** carry `properties.estimated: true`. Capillary interpolates between
  known numbers on the same side of the street, at most 10 numbers and 250 m apart.
  It skips interpolation for numbers with letters and for addresses in Japan.
  Even a high confidence score cannot confirm that an estimated house exists.
- **Street matches** can carry `closest_housenumber` when the requested number is missing.
  A result may also be a postcode or town when the requested street cannot be found.
- **Partial results** carry `"incomplete": true` at the collection level when the search reaches
  a time, work or word limit. Check this flag before interpreting an empty response.

## Options

| Parameter | Behaviour |
| --- | --- |
| `limit` | Positive integer, capped at 50. Defaults to 15 for autocomplete, 5 for geocoding and 1 for reverse or each batch item. |
| `lang` | Choose labels with `default` (local), `de`, `en` or `fr`. Search also recognises other names present in the map. |
| `layer` | Repeat to include multiple types. Values are `house`, `street`, `locality`, `district`, `city`, `county`, `state`, `country` and `other`. |
| `lat`, `lon` | Pass both to favour nearby matches. For reverse lookup they specify the search point. |
| `countrycode` | Repeat two-letter codes to restrict forward searches to several countries. |
| `bbox` | Restrict forward results to `west,south,east,north`. |
| `houses=1` | Offer houses for a matching street in a forward search. |
| `match=name` | Require a whole name, without prefix completion or typo correction. |

## Batch

```sh
curl -fsS "$url/batch?lang=fr" -H 'Content-Type: application/json' \
  --data '["Luxembourg",{"street":"Rue de la Gare","housenumber":5,"postcode":"4975"}]'
```

Send up to 100 strings or objects in a JSON array, with a maximum body of 256 KiB.
Query parameters apply to every item. The response is an array in input order.
Each entry holds a geocoding result or an error object with a `message`. A malformed batch can fail as a whole.

## Reverse and postcode lookup

```sh
curl -fsS "$url/reverse?lat=49.6116&lon=6.1319&limit=3"
curl -fsS "$url/api?postcode=4975&countrycode=LU"
```

Reverse lookup accepts `lat`, `lon`, `limit`, `lang` and `layer`. It returns nearby houses and named
places. Unlike Photon, it rejects `layer=street`. Within 1 km of either pole it may miss a place.

For a postcode lookup on `/api`, supply exactly one country code and omit `q`.
The point and `extent` are derived from indexed addresses. Extents use `[west, north, east, south]`.

## Operations

Unknown query parameters and malformed values return HTTP 400. A forward query can contain up to
800 decoded bytes. The entire request target, including path and encoded parameters, is limited to 4,000 bytes.

`GET /status` performs a search and reports the software version, map import date, entries and house count.
The container runs two processes on the same port. Each writes Prometheus metrics to `<name>.prom`
every 15 seconds. The recovery files `<name>.record` and `refused` can contain request text even during
normal operation. Restrict access to the state directory. A request previously identified as causing a
crash can return HTTP 503.
