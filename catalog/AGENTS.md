# AGENTS.md — Atolls of the World (MCRMP)

Guidance for AI agents and automated clients working with this catalog.

**One rule survives every edit to this file.** Every claim here is either quoted
from a source or measured from the data. If you cannot point at where a fact
came from, it does not belong in this file. An agent acting on an invented join
key or an invented column name produces a confident wrong answer, and nothing
downstream catches it.

## What this catalog holds

A mirror of the Millennium Coral Reef Mapping Project (MCRMP) census of 598
atolls, produced by Serge Andréfouët (IRD, UMR ENTROPIE) and published on
[DataSuds](https://dataverse.ird.fr/dataverse/Atolls) under CC-BY-NC-SA 4.0.
The root is `https://data.source.coop/numbersandstrings/mcrmp-atolls/catalog.json`.

| Collection | File | One row per |
|---|---|---|
| [geomorphology](geomorphology/AGENTS.md) | `geomorphology/mcrmp-atolls-geomorphology.parquet` (GeoParquet) | mapped reef or lagoon polygon |
| [atolls](atolls/AGENTS.md) | `atolls/mcrmp-atolls.parquet` (GeoParquet, points) | atoll |
| [statistics](statistics/AGENTS.md) | `statistics/mcrmp-atolls-statistics.parquet` (Parquet) | atoll, level and class |
| [classification](classification/AGENTS.md) | `classification/mcrmp-classification-codes.parquet` (Parquet) | Level 5 code |

The two map collections also publish PMTiles for display.

## How to read it

All files are Parquet over HTTPS and support range requests, so DuckDB reads
only the columns and row groups a query needs.

```sql
INSTALL httpfs; LOAD httpfs;
-- Atolls per region, with total mapped area
SELECT region, count(*) AS atolls, round(sum(mapped_area_km2)) AS mapped_km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/atolls/mcrmp-atolls.parquet')
WHERE mapped
GROUP BY region
ORDER BY mapped_km2 DESC;
```

## Join keys

`atoll_id` (string) is the key across collections. It is unique in `atolls`,
repeats once per polygon in `geomorphology`, and once per class in
`statistics`. It is a lowercase slug of the publisher's country and atoll
name, built by this catalog, not by the publisher.

The classification table joins on code: `geomorphology.l5_code` to
`classification.l5_code` (unique there), and `statistics.code` to
`classification.l5_code` when `level = 5` or to `classification.l4_code`
when `level = 4` (not unique: several Level 5 codes share a Level 4 code).

```sql
INSTALL httpfs; LOAD httpfs;
-- Reef area by Level 3 class for one atoll, from the polygons
SELECT l3_class, round(sum(area_km2), 2) AS km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet')
WHERE atoll_id = 'tuamotu-rangiroa'
GROUP BY l3_class
ORDER BY km2 DESC;
```

## Quirks that produce silently wrong answers

- **598 atolls, 597 mapped.** Gilbert Reef 2 (New Caledonia) is in the
  publisher's centroid list but has no shapefile and no statistics row. Filter
  `atolls` on `mapped` before averaging per-atoll values.
- **Names differ between files.** The centroid CSV and the statistics workbook
  spell some atolls differently. `atolls.atoll` keeps the CSV spelling and
  `atolls.stats_atoll` the workbook's. Join on `atoll_id`, never on a name.
- **`area_km2` is the publisher's value.** It matches the statistics workbook,
  but for some atolls near the antimeridian (Fiji, Tonga) it is 5-10% above the
  geodesic area of the polygon. See the geomorphology guide for a recompute.
- **Level 5 has no names.** In `statistics`, rows with `level = 5` carry the
  Level 4 class of their code in `class`, so a Level 5 class name repeats.
  Group Level 5 rows by `code`.

## Structure

Assets and structural links resolve relative to the object that carries them,
except data files (`.parquet`, `.pmtiles`), which use absolute URLs under the
root above. The root carries an absolute `self` link. Catalog metadata is
maintained in the [source repository](https://github.com/jessjaco/mcrmp-atolls-catalog),
where problems can be reported as issues.
