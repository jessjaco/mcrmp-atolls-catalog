# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow", "pyyaml"]
# ///
"""Generate the published STAC metadata in catalog/ with the Portolan CLI.

The CLI needs the data files next to the metadata, and catalog/ holds only
metadata, so the CLI runs in a fresh workspace (.build/mcrmp-atolls) each time:

1. hard-link staging/ data files into the workspace
2. copy the committed styles and AGENTS.md files from catalog/
3. write .portolan/metadata.yaml at each level from metadata/*.yaml
4. portolan init and add, then merge metadata/stac.yaml (asset titles and
   column descriptions) into each collection, then portolan readme and check
5. copy the generated JSON, READMEs and thumbnails back into catalog/, with
   data hrefs made absolute so they resolve to the bucket copy

Run tools/build_data.py and tools/build_styles.py first.

    uv run tools/build_stac.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
STAGING = ROOT / "staging"
WORKSPACE = ROOT / ".build" / "mcrmp-atolls"
METADATA = ROOT / "metadata"
PORTOLAN = ["uvx", "--quiet", "--from", "portolan-cli==0.10.0", "portolan"]
COLLECTIONS = ["geomorphology", "atolls", "statistics", "classification"]
DATA_SUFFIXES = (".parquet", ".pmtiles")
REPOSITORY = "https://github.com/jessjaco/mcrmp-atolls-catalog"


def main() -> None:
    """Rebuild the workspace, run the CLI, and copy metadata into catalog/."""
    public_base = read_public_base()
    prepare_workspace()
    root = load_level("catalog")
    run_portolan(["init", "--auto", "--id", "mcrmp-atolls", "--title", root["title"],
                  "--license", root["license"]])
    write_portolan_config()
    write_metadata_files()
    run_portolan(["add", "."])
    enrich_collections()
    run_portolan(["readme"])
    run_portolan(["check"], check=False)
    copy_outputs(public_base)


# --- Workspace ------------------------------------------------------------

def prepare_workspace() -> None:
    """Fresh workspace with data hard-linked and committed docs and styles copied."""
    # A second `portolan add --force` in one workspace fails in portolan-cli 0.10.0,
    # so every build starts from an empty directory
    shutil.rmtree(WORKSPACE, ignore_errors=True)
    WORKSPACE.mkdir(parents=True)
    for collection in COLLECTIONS:
        target = WORKSPACE / collection
        target.mkdir()
        for data_file in sorted((STAGING / collection).glob("*")):
            if data_file.suffix in DATA_SUFFIXES:
                os.link(data_file, target / data_file.name)
        copy_if_exists(CATALOG / collection / "AGENTS.md", target / "AGENTS.md")
        styles = CATALOG / collection / "styles"
        if styles.is_dir():
            shutil.copytree(styles, target / "styles")
    copy_if_exists(CATALOG / "AGENTS.md", WORKSPACE / "AGENTS.md")


def copy_if_exists(source: Path, target: Path) -> None:
    """Copy a file when it exists."""
    if source.exists():
        shutil.copy2(source, target)


def run_portolan(args: list[str], check: bool = True) -> None:
    """Run a Portolan CLI command in the workspace."""
    print(f"$ portolan {' '.join(args)}")
    subprocess.run([*PORTOLAN, *args], cwd=WORKSPACE, check=check)


# --- Metadata -------------------------------------------------------------

def load_level(level: str) -> dict:
    """metadata/common.yaml overlaid with metadata/<level>.yaml."""
    merged = yaml.safe_load((METADATA / "common.yaml").read_text())
    merged.update(yaml.safe_load((METADATA / f"{level}.yaml").read_text()))
    return merged


def write_metadata_files() -> None:
    """Write .portolan/metadata.yaml for the root and each collection."""
    levels = {"catalog": WORKSPACE, **{name: WORKSPACE / name for name in COLLECTIONS}}
    for level, directory in levels.items():
        target = directory / ".portolan" / "metadata.yaml"
        target.parent.mkdir(exist_ok=True)
        target.write_text(yaml.safe_dump(load_level(level), sort_keys=False, allow_unicode=True))


def write_portolan_config() -> None:
    """Enable tabular collections (statistics and classification have no geometry)."""
    config = WORKSPACE / ".portolan" / "config.yaml"
    config.write_text(config.read_text() + "\ntabular:\n  enabled: true\n")


def enrich_collections() -> None:
    """Merge metadata/stac.yaml into each collection and set an antimeridian-aware bbox."""
    enrichment = yaml.safe_load((METADATA / "stac.yaml").read_text())
    bbox = antimeridian_bbox(STAGING / "geomorphology" / "mcrmp-atolls-geomorphology.parquet")
    print(f"collection bbox (crosses the antimeridian when west > east): {bbox}")
    for collection in COLLECTIONS:
        path = WORKSPACE / collection / "collection.json"
        stac = json.loads(path.read_text())
        stac["extent"]["spatial"]["bbox"] = [bbox]
        extra = enrichment[collection]
        for key, fields in extra["assets"].items():
            stac["assets"][key].update(fields)
        for column in stac.get("table:columns", []):
            if column["name"] not in extra["columns"]:
                raise ValueError(f"{collection}: column {column['name']} has no description in metadata/stac.yaml")
            column["description"] = extra["columns"][column["name"]]
        write_json(path, stac)


def antimeridian_bbox(geoparquet: Path) -> list[float]:
    """Tightest bbox around all atolls, crossing 180° when that is narrower.

    Atolls span nearly every longitude, so a plain bbox is [-180, 180] and
    clients center it on Africa. STAC allows west > east for a box that
    crosses the antimeridian; this cuts the box at the widest longitude gap
    between atolls instead of at 180°.
    """
    table = pq.read_table(geoparquet, columns=["bbox"])
    xmin = pc.struct_field(table.column("bbox"), "xmin").to_pylist()
    xmax = pc.struct_field(table.column("bbox"), "xmax").to_pylist()
    ymin = min(pc.struct_field(table.column("bbox"), "ymin").to_pylist())
    ymax = max(pc.struct_field(table.column("bbox"), "ymax").to_pylist())
    gap_west, gap_east = widest_longitude_gap(sorted(zip(xmin, xmax)))
    plain_gap = (min(xmin) + 180) + (180 - max(xmax))
    if gap_east - gap_west <= plain_gap:
        return [min(xmin), ymin, max(xmax), ymax]
    return [round(gap_east, 6), ymin, round(gap_west, 6), ymax]


def widest_longitude_gap(intervals: list[tuple[float, float]]) -> tuple[float, float]:
    """(west edge, east edge) of the widest empty longitude band between sorted intervals."""
    best = (0.0, 0.0)
    reach = intervals[0][1]
    for west, east in intervals[1:]:
        if west - reach > best[1] - best[0]:
            best = (reach, west)
        reach = max(reach, east)
    return best


# --- Outputs --------------------------------------------------------------

def copy_outputs(public_base: str) -> None:
    """Copy generated metadata into catalog/, rewriting data hrefs to absolute URLs."""
    root_catalog = json.loads((WORKSPACE / "catalog.json").read_text())
    write_json(CATALOG / "catalog.json", finish_root(root_catalog, public_base))
    write_root_readme(WORKSPACE / "README.md", CATALOG / "README.md", root_catalog["id"])
    copy_agents_stub(WORKSPACE, CATALOG)

    for collection in COLLECTIONS:
        source, target = WORKSPACE / collection, CATALOG / collection
        target.mkdir(exist_ok=True)
        stac = json.loads((source / "collection.json").read_text())
        write_json(target / "collection.json", absolutize_data_hrefs(stac, f"{public_base}/{collection}"))
        readme = replace_quick_start((source / "README.md").read_text(), load_level(collection))
        (target / "README.md").write_text(readme)
        copy_agents_stub(source, target)
        for thumbnail in source.glob("*.thumb.*"):
            shutil.copy2(thumbnail, target / thumbnail.name)


def replace_quick_start(readme: str, metadata: dict) -> str:
    """Swap the README's Quick Start for the examples in metadata/<collection>.yaml.

    portolan-cli 0.10.0 documents an `examples` key in metadata.yaml but its
    README generator ignores it and writes one snippet with a relative href.
    """
    rendered = ["## Quick Start", ""]
    for example in metadata["examples"]:
        language = "sql" if example["engine"] == "duckdb" else example["engine"]
        rendered += [example["description"], "", f"```{language}", example["code"].rstrip(), "```", ""]
    pattern = re.compile(r"## Quick Start\n.*?(?=\n## )", re.DOTALL)
    if not pattern.search(readme):
        raise ValueError("generated README has no Quick Start section to replace")
    return pattern.sub(lambda _: "\n".join(rendered).rstrip() + "\n", readme)


def write_root_readme(source: Path, target: Path, catalog_id: str) -> None:
    """Copy the root README, fixing collection links.

    portolan-cli 0.10.0 prefixes the root README's collection links with the
    catalog id (`](mcrmp-atolls/atolls/)`), which resolves to a missing path.
    Directory links also fail on data.source.coop, which serves no index, so
    each link points at the collection's README.md.
    """
    text = re.sub(rf"\]\({re.escape(catalog_id)}/([^/)]+)/\)", r"](./\1/README.md)", source.read_text())
    target.write_text(text)


def finish_root(stac: dict, public_base: str) -> dict:
    """Add self, vcs and issues links to the root."""
    extra_links = [
        {"rel": "self", "href": f"{public_base}/catalog.json", "type": "application/json"},
        {"rel": "vcs", "href": REPOSITORY, "title": "Source repository"},
        {"rel": "issues", "href": f"{REPOSITORY}/issues", "title": "Issue tracker"},
    ]
    keep = [link for link in stac["links"] if link["rel"] not in {"self", "vcs", "issues"}]
    stac["links"] = keep + extra_links
    return stac


def absolutize_data_hrefs(stac: dict, collection_base: str) -> dict:
    """Point data asset and link hrefs at the bucket copy of each file."""
    def absolute(href: str) -> str:
        if href.startswith("./") and href.endswith(DATA_SUFFIXES):
            return f"{collection_base}/{href[2:]}"
        return href

    for asset in stac.get("assets", {}).values():
        asset["href"] = absolute(asset["href"])
    for link in stac.get("links", []):
        link["href"] = absolute(link["href"])
    return stac


def copy_agents_stub(source: Path, target: Path) -> None:
    """Copy the CLI's AGENTS.md stub only where no hand-written guide exists yet."""
    if not (target / "AGENTS.md").exists():
        shutil.copy2(source / "AGENTS.md", target / "AGENTS.md")


def write_json(path: Path, data: dict) -> None:
    """Write indented JSON with a trailing newline."""
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_public_base() -> str:
    """public_base from catalog.publish.yaml, without a trailing slash."""
    for line in (ROOT / "catalog.publish.yaml").read_text().splitlines():
        if line.startswith("public_base:"):
            return line.split(":", 1)[1].strip().rstrip("/")
    raise ValueError("catalog.publish.yaml sets no public_base")


if __name__ == "__main__":
    main()
