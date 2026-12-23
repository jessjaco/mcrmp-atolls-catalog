# Atoll geomorphology polygons

Reef and lagoon polygons for 597 atolls mapped by the Millennium Coral Reef Mapping Project, merged from the six regional DataSuds shapefile datasets into one GeoParquet file in EPSG:4326. Each polygon carries its Level 5 code and the Level 1 to 4 classes, depth class, and reef and land flags from the publisher's code table, plus the publisher's area in km². The `atoll_id` column joins to the atolls and statistics collections. See [AGENTS.md](https://source.coop/numbersandstrings/mcrmp-atolls/geomorphology/AGENTS.md) for column meanings, quirks, and tested queries.

![Coral reefs](https://img.shields.io/badge/Coral_reefs-blue) ![Atolls](https://img.shields.io/badge/Atolls-blue) ![Geomorphology](https://img.shields.io/badge/Geomorphology-blue) ![Lagoon](https://img.shields.io/badge/Lagoon-blue) ![Reef flat](https://img.shields.io/badge/Reef_flat-blue) ![Landsat](https://img.shields.io/badge/Landsat-blue)

## Spatial Coverage

- **Bounding Box**: [37.400874, -29.983579655961048, -33.658277, 28.46090609721506]

## Temporal Coverage

- **Start**: open
- **End**: ongoing

## Schema

| Column | Type | Description |
|--------|------|-------------|
| atoll_id | large_string | Join key to the atolls and statistics collections: lowercase slug of country and atoll name (build). |
| atoll | large_string | Atoll name as spelled in Lat-Long_atolls-598.csv. |
| country | large_string | Country or territory as given in Lat-Long_atolls-598.csv (Pays). |
| region | large_string | First grouping column of the statistics workbook's L5 km2 sheet (Country or Region). |
| archipelago | large_string | Second grouping column of the statistics workbook's L5 km2 sheet (Country or Archipelago). |
| l5_code | int32 | Level 5 class code, the most detailed level (shapefile L5_CODE, gridcode, GRIDCODE or L5_CODE_1). |
| l1_code | int32 | Level 1 code: oceanic or continental reef (code table L1_CODE_N). |
| l1_class | large_string | Level 1 class name (code table L1_ATTRIB_N). |
| l2_code | int32 | Level 2 code: reef complex type, e.g. oceanic or continental atoll (code table L2_CODE_N). |
| l2_class | large_string | Level 2 class name (code table L2_ATTRIB_N). |
| l3_code | int32 | Level 3 code: atoll part, e.g. lagoon, rim, patch (code table L3_CODE_N). |
| l3_class | large_string | Level 3 class name (code table L3_ATTRIB_N). |
| l4_code | int32 | Level 4 code: geomorphological class, e.g. reef flat, forereef, deep lagoon (code table L4_CODE_N). |
| l4_class | large_string | Level 4 class name (code table L4_ATTRIB_N). |
| reef | bool | True for sedimentary or hard-bottom reef areas (code table REEF). |
| land | bool | True for terrestrial area (code table LAND). |
| depth_code | int32 | Depth code (code table DEPTH_CODE). |
| depth_class | large_string | Depth class: shallow, variable, deep or land (code table DEPTH_ATTRIB). |
| rb_depth_code | int32 | ReefBase depth and reef code (code table RB_DEPTH_CODE). |
| rb_depth_class | large_string | ReefBase class combining depth and reef/non-reef, e.g. shallow_reef (code table RB_DEPTH_ATTRIB). |
| area_km2 | double | Polygon area in km² as published (shapefile surf_km2; converted from m² for Cato Reef and Taka Garlarang). |
| source_epsg | int32 | EPSG code of the source shapefile's CRS: 4326 or a WGS 84 UTM zone (build). |
| source_doi | large_string | DOI of the DataSuds dataset the polygon came from (build). |
| source_file | large_string | Source zip archive and shapefile member, as zip/member.shp (build). |
| geometry | binary | Polygon geometry in EPSG:4326, repaired with make_valid. |
| bbox | struct<xmin: double, ymin: double, xmax: double, ymax: double> | Bounding box of the geometry (GeoParquet 1.1 covering column) for spatial filters. |

## Files

| File | Size | Checksum |
|------|------|----------|
| ./mcrmp-atolls-geomorphology.parquet | 97.1 MB | 1220625e3db3... |
| ./mcrmp-atolls-geomorphology.pmtiles | 74.8 MB | 1220174f95e8... |
| ./styles/default.json | 1.5 KB | 1220a900f3b2... |
| ./styles/detailed-geomorphology.json | 1.8 KB | 12209d71d872... |
| ./styles/reef-and-depth.json | 1.5 KB | 1220f832e574... |
| ./mcrmp-atolls-geomorphology.thumb.jpg | 4.3 KB | 1220c3e2d55b... |

## Quick Start

Level 3 classes by area (DuckDB)

```sql
SELECT l3_class, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet')
GROUP BY l3_class
ORDER BY km2 DESC;
```

Load one atoll's polygons (GeoPandas)

```python
import geopandas as gpd

gdf = gpd.read_parquet(
    "https://data.source.coop/numbersandstrings/mcrmp-atolls/geomorphology/mcrmp-atolls-geomorphology.parquet",
    filters=[("atoll_id", "==", "tuamotu-rangiroa")],
)
print(gdf.loc[:, ["l4_class", "area_km2"]].head())
```

## STAC Metadata

- **root**: `../catalog.json`
- **parent**: `../catalog.json`

## Source

[https://dataverse.ird.fr/dataverse/Atolls](https://dataverse.ird.fr/dataverse/Atolls)

## Processing Notes

Source: 597 zipped shapefiles from DataSuds datasets 10.23708/ANJCRV (Asia), JXNMFY (Australia), LHTEVZ (France), OCEC0S (Indian Ocean and Red Sea), 6ZNSA3 (Caribbean and Atlantic), and OS20O0 (Pacific), version 1.1. Steps, in tools/build_data.py: (1) read each shapefile in its own CRS (481 in EPSG:4326, 116 in a WGS 84 UTM zone, recorded in `source_epsg`); (2) take the Level 5 code from whichever of L5_CODE, gridcode, GRIDCODE, or L5_CODE_1 the file uses; (3) repair invalid rings with make_valid and keep polygon parts; (4) reproject to EPSG:4326 and split any ring that crosses the antimeridian (none do in this release); (5) decode Level 1-4 classes, depth classes, and the REEF and LAND flags from Millennium-Codes-Reefbase-2023-Atoll-Codes.xlsx (10.23708/OKTEFB), which agrees with every polygon's own L4 label; (6) assign `atoll_id` by matching each shapefile to the nearest centroid in Lat-Long_atolls-598.csv (all matches one-to-one, within 15 km); (7) write GeoParquet 1.1 with a bbox column, sorted by atoll_id and then Hilbert order, in row groups of 2,000 rows, and PMTiles (zoom 0-14) with tippecanoe, which also carry an `atolls` point layer for low zooms.

## Citation

Andréfouët, S., Paul, M. 2023. Atolls of the world: A reappraisal from an optical remote sensing and global mapping perspective. Marine Pollution Bulletin 194, 115400.

**DOI**: [10.1016/j.marpolbul.2023.115400](https://doi.org/10.1016/j.marpolbul.2023.115400)

## Attribution

Andréfouët, S. (IRD, UMR ENTROPIE), Millennium Coral Reef Mapping Project

## License

[CC-BY-NC-SA-4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

## Contact

Numbers & Strings <jesse@numbersandstrings.com>

## Known Issues

Gilbert Reef 2 (New Caledonia) is listed in the centroid file but has no shapefile upstream, so it has no polygons here. The Cato Reef and Taka Garlarang shapefiles store square metres in their surf_km2 column; the build divides those two by 10^6, after which they match the publisher's statistics. `area_km2` is the publisher's value; for atolls near the antimeridian (Fiji, Tonga) it runs 5-10% above the geodesic area of the same polygon, so recompute area from geometry where that matters (see AGENTS.md). Polygons follow 30 m Landsat pixel edges.

---

*Generated by [Portolan](https://github.com/portolan-sdi/portolan-cli) from STAC metadata and .portolan/metadata.yaml*
