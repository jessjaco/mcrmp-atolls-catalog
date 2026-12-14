# AGENTS.md — MCRMP atoll classification codes

Every claim here is quoted from the publisher's files or measured from the
data. Queries were run against the published file before they were written
down, and CI reruns them.

## File

`https://data.source.coop/numbersandstrings/mcrmp-atolls/classification/mcrmp-classification-codes.parquet`

Plain Parquet, 73 rows, one per Level 5 code. The publisher's readme
describes the source workbook as the "Definiton of the Level 1 to Level 5
attributes used for the polygons of the GIS shapefile created by MCRMP".

## Columns

Renamed from the workbook's headers (in parentheses):

| Column | Workbook header |
|---|---|
| `l5_code` | L5_CODE (unique) |
| `source`, `year` | Source, Year |
| `l1_code`, `l1_class` | L1_CODE_N, L1_ATTRIB_N |
| `l2_code`, `l2_class` | L2_CODE_N, L2_ATTRIB_N |
| `l3_code`, `l3_class` | L3_CODE_N, L3_ATTRIB_N |
| `l4_code`, `l4_class` | L4_CODE_N, L4_ATTRIB_N |
| `reef` | REEF (0/1 in the workbook, boolean here) |
| `depth_code`, `depth_class` | DEPTH_CODE, DEPTH_ATTRIB |
| `land` | LAND (0/1 in the workbook, boolean here) |
| `rb_depth_code`, `rb_depth_class` | RB_DEPTH_CODE, RB_DEPTH_ATTRIB |

## Recipes

The hierarchy, one row per Level 4 class:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT l3_class, l4_code, l4_class, count(*) AS level5_codes
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/classification/mcrmp-classification-codes.parquet')
GROUP BY ALL
ORDER BY l3_class, l4_code;
```

## Quirks

- Code 1000 is defined here but no polygon in this release uses it.
- `l4_code` is not unique: several Level 5 codes share a Level 4 class, so
  join Level 4 statistics on `l4_code` only after `SELECT DISTINCT l4_code, l4_class`.
