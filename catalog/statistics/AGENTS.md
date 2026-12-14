# AGENTS.md — Atoll area statistics

Every claim here is quoted from the publisher's files or measured from the
data. Queries were run against the published file before they were written
down, and CI reruns them.

## File

`https://data.source.coop/numbersandstrings/mcrmp-atolls/statistics/mcrmp-atolls-statistics.parquet`

Plain Parquet, no geometry. Long format: one row per atoll, level and class
with a non-zero area.

## Columns

| Column | Meaning |
|---|---|
| `atoll_id` | Join key to `atolls` and `geomorphology` |
| `level` | 4 or 5: the classification level of the row |
| `code` | Level 4 code when `level = 4`, Level 5 code when `level = 5` |
| `class` | Level 4 class name. For `level = 5` rows, the Level 4 class the code belongs to |
| `area_km2` | Surface area in km², as published ("Unit: km2", Readme.txt) |

The publisher's readme describes the source sheets as "Statistics of surface
area for each category of reef and lagoon classes at Level 4 and Level 5 of
the Millennium Coral Reef Mapping Project (MCRMP) classification scheme".

## Recipes

Pick one level per query; Level 4 and Level 5 rows each cover the whole atoll,
so summing both counts every area twice.

```sql
INSTALL httpfs; LOAD httpfs;
-- Total area of each Level 4 class across all atolls
SELECT class, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/statistics/mcrmp-atolls-statistics.parquet')
WHERE level = 4
GROUP BY class
ORDER BY km2 DESC
LIMIT 10;
```

Lagoon share of each atoll, joined to atoll names:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT a.atoll, a.country,
       round(sum(s.area_km2) FILTER (WHERE s.class LIKE '%lagoon%') / sum(s.area_km2), 2) AS lagoon_share
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/statistics/mcrmp-atolls-statistics.parquet') s
JOIN read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/atolls/mcrmp-atolls.parquet') a USING (atoll_id)
WHERE s.level = 4
GROUP BY a.atoll, a.country
ORDER BY lagoon_share DESC
LIMIT 5;
```

## Quirks

- The workbook is named for 598 atolls but has 597 rows. Gilbert Reef 2 (New
  Caledonia) is missing, as it is from the maps.
- Totals match the geomorphology polygons: for 595 atolls the Level 5 areas
  equal the summed `area_km2` of the polygons to within 10^-6 km², and two
  Papua New Guinea atolls to within 0.22 km².
- Zero and empty cells from the workbook are dropped. A class absent for an
  atoll has no row; it is not a row with zero area.
