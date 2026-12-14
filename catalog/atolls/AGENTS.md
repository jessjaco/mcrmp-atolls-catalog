# AGENTS.md — Atoll locations

Every claim here is quoted from the publisher's files or measured from the
data. Queries were run against the published file before they were written
down, and CI reruns them.

## File

`https://data.source.coop/numbersandstrings/mcrmp-atolls/atolls/mcrmp-atolls.parquet`

GeoParquet 1.1, EPSG:4326, `Point` geometry in column `geometry`. One row per
atoll, 598 rows. Map tiles are in `mcrmp-atolls.pmtiles` (layer `atolls`).

## Columns

| Column | Meaning | Source |
|---|---|---|
| `atoll_id` | Unique join key to `geomorphology` and `statistics` | slug of `country` and `atoll` |
| `atoll`, `country` | Names as spelled in the centroid file | Lat-Long_atolls-598.csv (Atoll, Pays) |
| `stats_atoll`, `region`, `archipelago` | Name and grouping as spelled in the statistics workbook | Atolls_Statistics-598.xlsx |
| `mapped` | False only for the atoll with no shapefile upstream | build |
| `mapped_area_km2` | Sum of `area_km2` over the atoll's polygons | geomorphology |
| `reef_area_km2` | Same sum over polygons where `reef` is true | geomorphology |
| `polygon_count` | Number of polygons mapped for the atoll | geomorphology |
| `source_doi`, `source_file` | DataSuds dataset and shapefile of the atoll | build |
| `geometry` | Barycenter of the atoll, "Latitude Longitude (WGS84)" per the publisher's readme | Lat-Long_atolls-598.csv |

## Recipes

The ten largest atolls by mapped area:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT atoll, country, round(mapped_area_km2) AS km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/atolls/mcrmp-atolls.parquet')
WHERE mapped
ORDER BY mapped_area_km2 DESC
LIMIT 10;
```

The atoll with no map:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT atoll_id, atoll, country
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/atolls/mcrmp-atolls.parquet')
WHERE NOT mapped;
```

## Quirks

- `region` is the first column of the workbook's "L5 km2" sheet and mixes
  oceans, countries and combinations (for example `Pacific Ocean`,
  `France/Pacific Ocean`, `Kiribati`). The workbook's "L4 km2" sheet groups
  the same atolls differently; this catalog uses the L5 sheet.
  `country` comes from a different file and uses different labels for the same
  places (for example `FSM` against `Federate States of Micronesia`).
- `region`, `archipelago`, `stats_atoll` and the area columns are null where
  `mapped` is false.
- The statistics workbook was linked to these atolls by area profile, not by
  name. 595 rows match the mapped polygons to within 10^-6 km², and two Papua
  New Guinea rows to within 0.22 km².
