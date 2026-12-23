# AGENTS.md — Atoll geomorphology polygons

Every claim here is quoted from the publisher's files or measured from the
data. Queries were run against the published file before they were written
down, and CI reruns them.

## File

`https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet`

GeoParquet 1.1, EPSG:4326, `MultiPolygon` geometry in column `geometry`, with a
`bbox` covering column for spatial filters. Rows are sorted by `atoll_id`, then
in Hilbert order within each atoll, and stored in row groups of 2,000 rows, so
a filter on one `atoll_id` reads one or two row groups (three for
`line-kiritimati`, the largest atoll). Map tiles for display are in
`mcrmp-atolls-geomorphology.pmtiles` (layers `geomorphology` and `atolls`).

## Columns

| Column | Meaning | Source |
|---|---|---|
| `atoll_id` | Join key to `atolls` and `statistics` | built here (see root guide) |
| `atoll`, `country` | Atoll and country names from the centroid CSV | Lat-Long_atolls-598.csv |
| `region`, `archipelago` | Grouping from the statistics workbook | Atolls_Statistics-598.xlsx |
| `l5_code` | Level 5 class code, the most detailed level | shapefile (L5_CODE, gridcode, GRIDCODE or L5_CODE_1) |
| `l1_code`, `l1_class` … `l4_code`, `l4_class` | Levels 1-4 of the hierarchy, decoded from `l5_code` | code table |
| `reef` | True for "sedimentary or hard-bottom reef areas" (publisher's REEF attribute) | code table |
| `land` | True for terrestrial area (publisher's LAND attribute) | code table |
| `depth_code`, `depth_class` | `shallow`, `variable`, `deep` or `land` | code table |
| `rb_depth_code`, `rb_depth_class` | ReefBase class combining depth and reef, e.g. `shallow_reef` | code table |
| `area_km2` | Polygon area in km² as published (surf_km2) | shapefile |
| `source_epsg` | CRS of the source shapefile (4326, or a WGS 84 UTM zone) | shapefile |
| `source_doi`, `source_file` | DataSuds dataset and `zip/member.shp` the polygon came from | build |

The publisher describes the hierarchy: "The Level 1 corresponds to the
differentiation between oceanic and continental reefs. Then from Levels 2 to
5, the higher the level, the more detailed the thematic classification is."
In this atoll census Level 2 has few values (`Oceanic atoll`,
`Continental atoll`, `Oceanic uplifted/filled atoll`, and one polygon of
`aquatic land features`), and Level 3 is the first level that describes
the parts of an atoll:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT l3_class, count(*) AS polygons, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet')
GROUP BY l3_class
ORDER BY km2 DESC;
```

## Recipes

Polygons inside a bounding box (here the Tuamotu), using the `bbox` column:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT atoll, count(*) AS polygons
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet')
WHERE bbox.xmin > -149 AND bbox.xmax < -136 AND bbox.ymin > -24 AND bbox.ymax < -14
GROUP BY atoll
ORDER BY polygons DESC
LIMIT 5;
```

Geodesic area, to compare with the published `area_km2`. This needs DuckDB
2.0 or later, where `ST_Area_Spheroid` refuses to guess axis order until
`geometry_always_xy` is set; the file stores longitude first:

```sql
INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;
SET geometry_always_xy = true;
SELECT atoll_id,
       round(sum(area_km2), 1) AS published_km2,
       round(sum(ST_Area_Spheroid(geometry)) / 1e6, 1) AS geodesic_km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet')
WHERE country = 'Fiji'
GROUP BY atoll_id
ORDER BY published_km2 DESC
LIMIT 5;
```

## Quirks

- **Areas near the antimeridian.** For some Fiji and Tonga atolls
  `area_km2` is 5-10% above the geodesic area (query above). Elsewhere, 97% of
  polygons over 1 km² agree within 1%. Use the published value to match the
  statistics collection, and the geodesic value for new analysis.
- **Corrected units.** Cato Reef and Taka Garlarang store square metres in
  the source surf_km2 column. They are divided by 10^6 here.
- **No antimeridian crossings.** No polygon or atoll spans 180°, so longitude
  ranges and bboxes can be used as-is.
- **Pixel edges.** Polygons follow 30 m Landsat pixel edges, so outlines are
  stair-stepped and lengths are overstated.
- **Repaired geometry.** Invalid source rings were repaired with
  `make_valid`, keeping only polygon parts.
