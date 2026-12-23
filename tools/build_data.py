# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "antimeridian>=0.4",
#   "geopandas>=1.1",
#   "openpyxl",
#   "pyarrow",
#   "pyogrio",
#   "scipy",
#   "unidecode",
# ]
# ///
"""Build the cloud-native files for the MCRMP atolls catalog from sources/.

Run tools/fetch_sources.py first. Writes to staging/, which mirrors the
catalog/ tree and is uploaded with tools/upload_data.py:

    staging/geomorphology/mcrmp-atolls-geomorphology.parquet
    staging/geomorphology/mcrmp-atolls-geomorphology.pmtiles
    staging/atolls/mcrmp-atolls.parquet
    staging/atolls/mcrmp-atolls.pmtiles
    staging/statistics/mcrmp-atolls-statistics.parquet
    staging/classification/mcrmp-classification-codes.parquet

    uv run tools/build_data.py
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

import antimeridian
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.optimize import linear_sum_assignment
from unidecode import unidecode

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources"
STAGING = ROOT / "staging"
DOCS_DATASET = "OKTEFB"
DOI_PREFIX = "10.23708"


def main() -> None:
    """Build every collection's data files."""
    codes = read_codes()
    centroids = read_centroids()
    polygons = read_all_shapefiles()
    polygons = assign_atolls(polygons, centroids)
    polygons = decode_classes(polygons, codes)
    statistics, stats_atolls = read_statistics(codes)
    stats_atolls = match_statistics_to_atolls(stats_atolls, statistics, polygons)
    atolls = build_atolls(centroids, stats_atolls, polygons)
    polygons = polygons.merge(
        atolls.loc[:, ["atoll_id", "region", "archipelago"]], on="atoll_id", how="left"
    )
    statistics = statistics.merge(
        stats_atolls.loc[:, ["stats_row", "atoll_id"]], on="stats_row"
    ).drop(columns="stats_row")

    write_geomorphology(polygons, atolls)
    write_atolls(atolls)
    write_table(statistics.loc[:, STATISTICS_COLUMNS], STAGING / "statistics" / "mcrmp-atolls-statistics.parquet")
    write_table(codes, STAGING / "classification" / "mcrmp-classification-codes.parquet")


# --- Classification codes -------------------------------------------------

CODE_COLUMNS = {
    "L5_CODE": "l5_code",
    "Source": "source",
    "Year": "year",
    "L1_CODE_N": "l1_code",
    "L1_ATTRIB_N": "l1_class",
    "L2_CODE_N": "l2_code",
    "L2_ATTRIB_N": "l2_class",
    "L3_CODE_N": "l3_code",
    "L3_ATTRIB_N": "l3_class",
    "L4_CODE_N": "l4_code",
    "L4_ATTRIB_N": "l4_class",
    "REEF": "reef",
    "DEPTH_CODE": "depth_code",
    "DEPTH_ATTRIB": "depth_class",
    "LAND": "land",
    "RB_DEPTH_CODE": "rb_depth_code",
    "RB_DEPTH_ATTRIB": "rb_depth_class",
}


def read_codes() -> pd.DataFrame:
    """The publisher's Level 1-5 code table, one row per Level 5 code."""
    codes = pd.read_excel(SOURCES / DOCS_DATASET / "Millennium-Codes-Reefbase-2023-Atoll-Codes.xlsx")
    codes = codes.rename(columns=CODE_COLUMNS).loc[:, list(CODE_COLUMNS.values())]
    for column in codes.columns:
        if column.endswith("_code") or column == "year":
            codes[column] = codes.loc[:, column].astype("int32")
        elif column.endswith("_class") or column == "source":
            codes[column] = codes.loc[:, column].astype(str).str.strip()
    codes["reef"] = codes.loc[:, "reef"].astype(bool)
    codes["land"] = codes.loc[:, "land"].astype(bool)
    return codes


# --- Atoll centroids ------------------------------------------------------

def read_centroids() -> pd.DataFrame:
    """Publisher centroids (barycenters) with a stable atoll_id slug."""
    centroids = pd.read_csv(
        SOURCES / DOCS_DATASET / "Lat-Long_atolls-598.csv",
        sep="\t", decimal=",", encoding="utf-8",
    )
    centroids = centroids.rename(
        columns={"Atoll": "atoll", "Pays": "country", "Longitude": "longitude", "Latitude": "latitude"}
    )
    for column in ("atoll", "country"):
        centroids[column] = centroids.loc[:, column].str.strip()
    centroids["atoll_id"] = (centroids.loc[:, "country"] + "-" + centroids.loc[:, "atoll"]).map(slugify)
    assert centroids.loc[:, "atoll_id"].is_unique
    return centroids


def slugify(text: str) -> str:
    """Lowercase ASCII slug with hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", unidecode(text).lower()).strip("-")


# --- Shapefiles -----------------------------------------------------------

# Each shapefile names the Level 5 code column differently
L5_ALIASES = ("L5_CODE", "gridcode", "GRIDCODE", "L5_CODE_1")


def read_all_shapefiles() -> gpd.GeoDataFrame:
    """Every atoll shapefile, reduced to L5 code and source area, in EPSG:4326."""
    frames = []
    for dataset_dir in sorted(path for path in SOURCES.iterdir() if path.is_dir()):
        for zip_path in sorted(dataset_dir.glob("*.zip")):
            for member in shapefile_members(zip_path):
                frames.append(read_shapefile(zip_path, member, dataset_dir.name))
    return gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=4326)


def shapefile_members(zip_path: Path) -> list[str]:
    """Paths of .shp files inside a zip archive."""
    with zipfile.ZipFile(zip_path) as archive:
        return [
            name for name in archive.namelist()
            if name.lower().endswith(".shp") and "__MACOSX" not in name
        ]


def read_shapefile(zip_path: Path, member: str, dataset: str) -> gpd.GeoDataFrame:
    """One atoll shapefile with harmonized columns and repaired geometry."""
    frame = gpd.read_file(f"zip://{zip_path}!{member}")
    l5_column = next(column for column in L5_ALIASES if column in frame.columns)
    area_column = "surf_km2" if "surf_km2" in frame.columns else "surf_km"
    source_epsg = frame.crs.to_epsg()

    centroid = gpd.GeoSeries([frame.geometry.union_all().centroid], crs=frame.crs).to_crs(4326).iloc[0]
    out = gpd.GeoDataFrame(
        {
            "l5_code": frame.loc[:, l5_column].round().astype("int32"),
            "area_km2": source_area_km2(frame, area_column),
            "source_l4_class": frame.loc[:, "L4_ATTRIB_" if "L4_ATTRIB_" in frame else "L4_ATTRIB"],
            "source_epsg": np.int32(source_epsg),
            "source_doi": f"{DOI_PREFIX}/{dataset}",
            "source_file": f"{zip_path.name}/{member}",
            "file_lon": centroid.x,
            "file_lat": centroid.y,
        },
        geometry=frame.geometry.make_valid(),
        crs=frame.crs,
    )
    out = out.loc[~out.geometry.is_empty]
    out = out.set_geometry(out.geometry.map(polygonal_part))
    out = out.to_crs(4326)
    # Reprojected rings that cross 180° jump from -180 to 180; split them there
    out = out.set_geometry(out.geometry.map(fix_antimeridian), crs=4326)
    return out


def source_area_km2(frame: gpd.GeoDataFrame, area_column: str) -> pd.Series:
    """The publisher's per-polygon area, corrected when a file stores m² instead of km².

    Two files (Cato Reef, Taka Garlarang) hold square metres in surf_km2. The
    file's total is compared with its geometry area, measured in a local UTM
    zone because some files are in geographic coordinates.
    """
    area = frame.loc[:, area_column].astype("float64")
    geometry_km2 = frame.geometry.to_crs(frame.geometry.estimate_utm_crs()).area.sum() / 1e6
    if area.sum() / geometry_km2 > 1e5:
        return area / 1e6
    return area


def polygonal_part(geometry: shapely.Geometry) -> shapely.Geometry:
    """Keep only polygon parts (make_valid can return lines alongside polygons)."""
    polygons = shapely.get_parts(geometry)
    polygons = [part for part in polygons if part.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.multipolygons(shapely.get_parts(polygons))


def fix_antimeridian(geometry: shapely.Geometry) -> shapely.Geometry:
    """Split a polygon at the antimeridian and return a MultiPolygon."""
    fixed = shapely.geometry.shape(antimeridian.fix_shape(shapely.geometry.mapping(geometry)))
    return fixed if fixed.geom_type == "MultiPolygon" else shapely.multipolygons([fixed])


# --- Atoll identity -------------------------------------------------------

def assign_atolls(polygons: gpd.GeoDataFrame, centroids: pd.DataFrame) -> gpd.GeoDataFrame:
    """Give each shapefile the atoll_id of the nearest publisher centroid."""
    files = polygons.loc[:, ["source_file", "file_lon", "file_lat"]].drop_duplicates("source_file")
    distance_km = haversine_km(
        files.loc[:, "file_lon"].to_numpy()[:, None], files.loc[:, "file_lat"].to_numpy()[:, None],
        centroids.loc[:, "longitude"].to_numpy()[None, :], centroids.loc[:, "latitude"].to_numpy()[None, :],
    )
    files["atoll_id"] = centroids.loc[:, "atoll_id"].to_numpy()[distance_km.argmin(axis=1)]
    files["match_km"] = distance_km.min(axis=1)
    if files.loc[:, "atoll_id"].duplicated().any():
        raise ValueError("two shapefiles matched the same atoll centroid")
    if files.loc[:, "match_km"].max() > 25:
        raise ValueError("a shapefile is more than 25 km from its nearest atoll centroid")
    files = files.merge(centroids.loc[:, ["atoll_id", "atoll", "country"]], on="atoll_id")
    polygons = polygons.drop(columns=["file_lon", "file_lat"])
    return polygons.merge(files.loc[:, ["source_file", "atoll_id", "atoll", "country"]], on="source_file")


def haversine_km(lon1, lat1, lon2, lat2):
    """Great-circle distance in kilometres."""
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    half_chord = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * np.arcsin(np.sqrt(half_chord))


def decode_classes(polygons: gpd.GeoDataFrame, codes: pd.DataFrame) -> gpd.GeoDataFrame:
    """Attach Level 1-4 classes and flags from the code table, keyed on l5_code."""
    unknown = set(polygons.loc[:, "l5_code"]) - set(codes.loc[:, "l5_code"])
    if unknown:
        raise ValueError(f"L5 codes missing from the code table: {sorted(unknown)}")
    decoded = polygons.merge(codes.drop(columns=["source", "year"]), on="l5_code", how="left")
    mismatch = decoded.loc[:, "source_l4_class"].str.strip() != decoded.loc[:, "l4_class"]
    print(f"polygons whose shapefile L4 label differs from the code table: {int(mismatch.sum())}")
    return decoded.drop(columns="source_l4_class")


# --- Statistics -----------------------------------------------------------

STATISTICS_COLUMNS = ["atoll_id", "level", "code", "class", "area_km2"]
STATS_KEYS = ["region", "archipelago", "stats_atoll"]


def read_statistics(codes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long-form area table (Level 4 and 5) and the statistics sheet's atoll list."""
    workbook = SOURCES / DOCS_DATASET / "Atolls_Statistics-598.xlsx"
    level5 = read_stats_sheet(workbook, "L5 km2")
    level4 = read_stats_sheet(workbook, "L4 km2")
    stats_atolls = level5.loc[:, ["stats_row", *STATS_KEYS]].drop_duplicates("stats_row")

    level5 = melt_areas(level5)
    level5["code"] = level5.loc[:, "class"].astype(float).astype("int32")
    level5 = level5.drop(columns="class").merge(
        codes.loc[:, ["l5_code", "l4_class"]].rename(columns={"l5_code": "code", "l4_class": "class"}), on="code"
    )
    level5["level"] = np.int8(5)

    level4 = melt_areas(level4)
    l4_lookup = codes.loc[:, ["l4_code", "l4_class"]].drop_duplicates()
    level4["class"] = level4.loc[:, "class"].str.strip()
    level4 = level4.merge(l4_lookup.rename(columns={"l4_code": "code", "l4_class": "class"}), on="class", how="left")
    if level4.loc[:, "code"].isna().any():
        raise ValueError(f"unknown L4 classes: {level4.loc[level4.loc[:, 'code'].isna(), 'class'].unique()}")
    level4["code"] = level4.loc[:, "code"].astype("int32")
    level4["level"] = np.int8(4)
    return pd.concat([level4, level5], ignore_index=True), stats_atolls


def read_stats_sheet(workbook: Path, sheet: str) -> pd.DataFrame:
    """One statistics sheet with renamed key columns and no total column."""
    frame = pd.read_excel(workbook, sheet_name=sheet)
    frame.columns = [str(column).strip() for column in frame.columns]
    frame = frame.rename(columns={
        "Country or Region": "region", "Country or Archipelago": "archipelago", "Atoll": "stats_atoll",
    }).drop(columns="Total général", errors="ignore")
    for column in STATS_KEYS:
        frame[column] = frame.loc[:, column].astype(str).str.strip()
    frame["stats_row"] = np.arange(len(frame))
    return frame


def melt_areas(frame: pd.DataFrame) -> pd.DataFrame:
    """Wide class columns to (stats_row, class, area_km2) rows, dropping empty cells."""
    long = frame.melt(id_vars=["stats_row", *STATS_KEYS], var_name="class", value_name="area_km2")
    return long.loc[long.loc[:, "area_km2"].notna() & (long.loc[:, "area_km2"] > 0)]


def match_statistics_to_atolls(
    stats_atolls: pd.DataFrame, statistics: pd.DataFrame, polygons: gpd.GeoDataFrame
) -> pd.DataFrame:
    """Pair each statistics row with the atoll whose mapped L5 areas it reproduces.

    Atoll names are spelled differently in the statistics workbook and the
    centroid CSV, so rows are matched on their per-class area profile instead.
    """
    level5 = statistics.loc[statistics.loc[:, "level"] == 5]
    stats_profile = level5.pivot_table(index="stats_row", columns="code", values="area_km2", aggfunc="sum")
    map_profile = polygons.pivot_table(index="atoll_id", columns="l5_code", values="area_km2", aggfunc="sum")
    all_codes = stats_profile.columns.union(map_profile.columns)
    stats_profile = stats_profile.reindex(columns=all_codes, fill_value=0).fillna(0)
    map_profile = map_profile.reindex(columns=all_codes, fill_value=0).fillna(0)

    # Total absolute area difference between every statistics row and every mapped atoll
    difference = np.abs(stats_profile.to_numpy()[:, None, :] - map_profile.to_numpy()[None, :, :]).sum(axis=2)
    # One-to-one assignment minimizing total difference. Two rows (Cato Reef,
    # Taka Garlarang) do not reproduce any shapefile, so a per-row nearest
    # match would collide.
    stats_index, map_index = linear_sum_assignment(difference)
    matched = pd.DataFrame({
        "stats_row": stats_profile.index.to_numpy()[stats_index],
        "atoll_id": map_profile.index.to_numpy()[map_index],
        "area_difference_km2": difference[stats_index, map_index],
    })
    print("statistics match, worst area differences (km2):")
    print(matched.sort_values("area_difference_km2").tail(5).to_string(index=False))
    return stats_atolls.merge(matched, on="stats_row", how="left")


# --- Atoll points ---------------------------------------------------------

def build_atolls(
    centroids: pd.DataFrame, stats_atolls: pd.DataFrame, polygons: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """One point per atoll with names, grouping, and mapped totals."""
    mapped = polygons.groupby("atoll_id").agg(
        mapped_area_km2=("area_km2", "sum"),
        polygon_count=("area_km2", "size"),
        source_doi=("source_doi", "first"),
        source_file=("source_file", "first"),
    ).reset_index()
    reef_area = (
        polygons.loc[polygons.loc[:, "reef"]].groupby("atoll_id")["area_km2"].sum()
        .rename("reef_area_km2").reset_index()
    )
    atolls = (
        centroids
        .merge(stats_atolls.loc[:, ["atoll_id", *STATS_KEYS]], on="atoll_id", how="left")
        .merge(mapped, on="atoll_id", how="left")
        .merge(reef_area, on="atoll_id", how="left")
    )
    atolls["mapped"] = atolls.loc[:, "polygon_count"].notna()
    atolls["polygon_count"] = atolls.loc[:, "polygon_count"].astype("Int32")
    columns = [
        "atoll_id", "atoll", "stats_atoll", "country", "region", "archipelago", "mapped",
        "mapped_area_km2", "reef_area_km2", "polygon_count", "source_doi", "source_file",
    ]
    return gpd.GeoDataFrame(
        atolls.loc[:, columns],
        geometry=gpd.points_from_xy(atolls.loc[:, "longitude"], atolls.loc[:, "latitude"]),
        crs=4326,
    )


# --- Writers --------------------------------------------------------------

GEOMORPHOLOGY_COLUMNS = [
    "atoll_id", "atoll", "country", "region", "archipelago",
    "l5_code", "l1_code", "l1_class", "l2_code", "l2_class", "l3_code", "l3_class",
    "l4_code", "l4_class", "reef", "land", "depth_code", "depth_class",
    "rb_depth_code", "rb_depth_class", "area_km2",
    "source_epsg", "source_doi", "source_file", "geometry",
]


def write_geomorphology(polygons: gpd.GeoDataFrame, atolls: gpd.GeoDataFrame) -> None:
    """GeoParquet and PMTiles for the reef polygons.

    The PMTiles also carry an atoll point layer, which the styles show at low
    zooms where reef polygons are too small to see.
    """
    polygons = gpd.GeoDataFrame(polygons.loc[:, GEOMORPHOLOGY_COLUMNS], crs=4326)
    crossing = polygons.loc[polygons.geometry.map(lambda geom: len(shapely.get_parts(geom)) > 1)
                            & (polygons.bounds.loc[:, "maxx"] - polygons.bounds.loc[:, "minx"] > 180)]
    print(f"polygons split at the antimeridian: {len(crossing)} in atolls {sorted(crossing.loc[:, 'atoll_id'].unique())}")
    out_dir = STAGING / "geomorphology"
    # Keep each atoll's polygons together in small row groups, so a filter on
    # atoll_id reads one to three groups of about 2 MB instead of the whole file
    write_geoparquet(
        polygons, out_dir / "mcrmp-atolls-geomorphology.parquet",
        sort_by=["atoll_id"], row_group_size=2_000,
    )
    tile_cols = ["atoll", "l3_class", "l4_class", "rb_depth_class", "reef", "land", "depth_class", "area_km2"]
    write_pmtiles(
        {
            "geomorphology": polygons.loc[:, [*tile_cols, "geometry"]],
            "atolls": atolls.loc[atolls.loc[:, "mapped"], ["atoll", "country", "geometry"]],
        },
        out_dir / "mcrmp-atolls-geomorphology.pmtiles",
        ["-Z0", "-z14", "-r1"],
    )


def write_atolls(atolls: gpd.GeoDataFrame) -> None:
    """GeoParquet and PMTiles for the atoll points."""
    out_dir = STAGING / "atolls"
    write_geoparquet(atolls, out_dir / "mcrmp-atolls.parquet")
    tile_cols = ["atoll_id", "atoll", "country", "region", "mapped", "mapped_area_km2", "reef_area_km2"]
    write_pmtiles(
        {"atolls": atolls.loc[:, [*tile_cols, "geometry"]]},
        out_dir / "mcrmp-atolls.pmtiles",
        ["-Z0", "-z10", "-r1"],
    )


def write_geoparquet(
    frame: gpd.GeoDataFrame, path: Path, sort_by: list[str] | None = None, row_group_size: int = 20_000
) -> None:
    """GeoParquet 1.1 with a bbox covering column, sorted by sort_by then Hilbert distance."""
    path.parent.mkdir(parents=True, exist_ok=True)
    hilbert = frame.geometry.hilbert_distance(total_bounds=(-180, -90, 180, 90))
    frame = (
        frame.assign(hilbert=hilbert)
        .sort_values([*(sort_by or []), "hilbert"], kind="stable")
        .drop(columns="hilbert")
    )
    frame.to_parquet(
        path, compression="zstd", schema_version="1.1.0", write_covering_bbox=True,
        index=False, row_group_size=row_group_size,
    )
    print(f"wrote {path.relative_to(ROOT)} ({len(frame)} rows, {path.stat().st_size / 1e6:.1f} MB)")


def write_table(frame: pd.DataFrame, path: Path) -> None:
    """Plain Parquet table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, compression="zstd", index=False)
    print(f"wrote {path.relative_to(ROOT)} ({len(frame)} rows)")


def write_pmtiles(layers: dict[str, gpd.GeoDataFrame], path: Path, tippecanoe_args: list[str]) -> None:
    """Tile one or more named layers with tippecanoe via FlatGeobuf inputs."""
    with tempfile.TemporaryDirectory() as tmp:
        args = ["tippecanoe", "-o", str(path), "--force", "--quiet", *tippecanoe_args]
        for name, frame in layers.items():
            fgb = Path(tmp) / f"{name}.fgb"
            frame.to_file(fgb, driver="FlatGeobuf")
            args += ["-L", json.dumps({"file": str(fgb), "layer": name})]
        args += ["--coalesce-densest-as-needed", "--extend-zooms-if-still-dropping", "--no-tiny-polygon-reduction"]
        subprocess.run(args, check=True)
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
