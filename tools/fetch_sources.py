# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Download the MCRMP "Atolls of the World" datasets from DataSuds (IRD Dataverse).

Writes each dataset's original files to sources/<DOI suffix>/ and the dataset
metadata to sources/<DOI suffix>/dataset.json. Files that already exist with the
expected size are skipped.

    uv run tools/fetch_sources.py
"""
from __future__ import annotations

import json
from pathlib import Path

import requests

DATAVERSE = "https://dataverse.ird.fr"
ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    """Fetch every dataset in the Atolls sub-dataverse."""
    for doi in dataset_dois("Atolls"):
        fetch_dataset(doi, ROOT / "sources" / doi.rsplit("/", 1)[-1])


def dataset_dois(dataverse_alias: str) -> list[str]:
    """DOIs of the datasets directly inside a dataverse."""
    response = requests.get(f"{DATAVERSE}/api/dataverses/{dataverse_alias}/contents", timeout=60)
    response.raise_for_status()
    return [
        f"{entry['protocol']}:{entry['authority']}/{entry['identifier']}"
        for entry in response.json()["data"]
        if entry["type"] == "dataset"
    ]


def fetch_dataset(doi: str, out_dir: Path) -> None:
    """Save dataset metadata and download each file in its original format."""
    out_dir.mkdir(parents=True, exist_ok=True)
    response = requests.get(
        f"{DATAVERSE}/api/datasets/:persistentId/", params={"persistentId": doi}, timeout=60
    )
    response.raise_for_status()
    metadata = response.json()["data"]
    (out_dir / "dataset.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False))

    for file_entry in metadata["latestVersion"]["files"]:
        data_file = file_entry["dataFile"]
        # Tabular files are ingested by Dataverse; originalFileName is the uploaded name
        filename = data_file.get("originalFileName", data_file["filename"])
        target = out_dir / filename
        expected_size = data_file.get("originalFileSize", data_file["filesize"])
        if target.exists() and target.stat().st_size == expected_size:
            continue
        download = requests.get(
            f"{DATAVERSE}/api/access/datafile/{data_file['id']}",
            params={"format": "original"},
            timeout=300,
        )
        if not download.ok:
            print(f"WARN {doi} {filename}: HTTP {download.status_code}")
            continue
        target.write_bytes(download.content)
        print(f"fetched {doi} {filename}")


if __name__ == "__main__":
    main()
