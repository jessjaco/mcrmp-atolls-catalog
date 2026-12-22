"""Write the MapLibre styles for each collection to catalog/<collection>/styles/.

Class lists below were chosen from the measured distributions in the
geomorphology GeoParquet; tests/test_styles.py checks every branch against the
published data. Run with plain python3; no dependencies.

    python3 tools/build_styles.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEOMORPHOLOGY_TILES = "pmtiles://../mcrmp-atolls-geomorphology.pmtiles"
ATOLL_TILES = "pmtiles://../mcrmp-atolls.pmtiles"
OTHER_COLOR = "#bdbdbd"

# Level 3 classes, ordered by mapped area
LEVEL3_COLORS = {
    "Atoll lagoon": "#4fa3d9",
    "Drowned atoll": "#1f3f7a",
    "Atoll rim": "#f2a65a",
    "Atoll rim land": "#3f8f3f",
    "Atoll patch": "#e0607e",
    "Uplifted atoll": "#8c6d46",
    "Atoll patch land": "#9bc53d",
}

# ReefBase depth/reef classes from the code table's RB_DEPTH_ATTRIB column
REEF_DEPTH_COLORS = {
    "deep_non_reef": "#0b2e59",
    "deep_reef": "#6a51a3",
    "variable_depth_non_reef": "#3a7ebf",
    "variable_depth_reef": "#c2549d",
    "shallow_non_reef": "#8fd3e8",
    "shallow_reef": "#ff9a3c",
    "land": "#4c8c2b",
}

# The 13 Level 4 classes that cover most area or most polygons (lagoon pinnacle)
LEVEL4_COLORS = {
    "deep lagoon": "#2b6cb0",
    "drowned lagoon": "#1a365d",
    "shallow lagoon": "#90cdf4",
    "inner slope": "#4299e1",
    "pass": "#805ad5",
    "lagoon pinnacle": "#d53f8c",
    "reef flat": "#ed8936",
    "subtidal reef flat": "#f6ad55",
    "forereef": "#c05621",
    "shallow terrace": "#ecc94b",
    "drowned rim": "#4a5568",
    "drowned inner slope": "#718096",
    "land on reef": "#38a169",
}


def main() -> None:
    """Write every style file."""
    geomorphology = ROOT / "catalog" / "geomorphology" / "styles"
    write(geomorphology / "default.json", category_style(
        "Atoll structure (Level 3)", "l3_class", LEVEL3_COLORS))
    write(geomorphology / "reef-and-depth.json", category_style(
        "Reef and depth", "rb_depth_class", REEF_DEPTH_COLORS))
    write(geomorphology / "detailed-geomorphology.json", category_style(
        "Detailed geomorphology (Level 4)", "l4_class", LEVEL4_COLORS))
    write(ROOT / "catalog" / "atolls" / "styles" / "default.json", atoll_points_style())


def category_style(name: str, column: str, colors: dict[str, str]) -> dict:
    """Polygons colored by a category column, with atoll points at low zoom."""
    fill_color = ["match", ["get", column]]
    for value, color in colors.items():
        fill_color += [value, color]
    fill_color.append(OTHER_COLOR)
    return {
        "version": 8,
        "name": name,
        "sources": {"data": {"type": "vector", "url": GEOMORPHOLOGY_TILES}},
        "layers": [
            {
                "id": f"{column}-fill",
                "type": "fill",
                "source": "data",
                "source-layer": "geomorphology",
                "paint": {"fill-color": fill_color, "fill-opacity": 0.85},
            },
            # Atolls are sub-pixel at world zoom; mark them until polygons are legible
            {
                "id": "atoll-markers",
                "type": "circle",
                "source": "data",
                "source-layer": "atolls",
                "maxzoom": 8,
                "paint": {
                    "circle-radius": ["interpolate", ["linear"], ["zoom"], 0, 2, 7, 5],
                    "circle-color": "#ff6f3c",
                    "circle-stroke-color": "#ffffff",
                    "circle-stroke-width": 0.75,
                    "circle-opacity": ["interpolate", ["linear"], ["zoom"], 6, 1, 8, 0],
                },
            },
        ],
    }


def atoll_points_style() -> dict:
    """Atoll points sized by mapped area; the unmapped atoll is hollow."""
    return {
        "version": 8,
        "name": "Atolls by mapped area",
        "sources": {"data": {"type": "vector", "url": ATOLL_TILES}},
        "layers": [{
            "id": "atolls-circle",
            "type": "circle",
            "source": "data",
            "source-layer": "atolls",
            "paint": {
                "circle-radius": [
                    "interpolate", ["linear"],
                    ["sqrt", ["coalesce", ["get", "mapped_area_km2"], 0]],
                    0, 3, 10, 5, 100, 14,
                ],
                "circle-color": ["case", ["get", "mapped"], "#ff6f3c", "rgba(0,0,0,0)"],
                "circle-stroke-color": ["case", ["get", "mapped"], "#ffffff", "#ff6f3c"],
                "circle-stroke-width": 1,
                "circle-opacity": 0.85,
            },
        }],
    }


def write(path: Path, style: dict) -> None:
    """Write a style as indented JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(style, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
