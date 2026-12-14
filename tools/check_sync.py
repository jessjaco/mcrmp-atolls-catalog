#!/usr/bin/env python3
"""Fail when the published catalog metadata differs from catalog/ in this checkout.

Fetches every file tools/publish.py would upload from public_base and compares
bytes. Run on a schedule against main, so a merge that did not publish, or a
manual upload that git does not hold, is noticed.

    python3 tools/check_sync.py
"""
from __future__ import annotations

import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from publish import ROOT, is_publishable, load_config  # noqa: E402


def main() -> int:
    """Compare each local catalog file with its published copy."""
    config = load_config()
    base = config["public_base"].rstrip("/")
    publish_dir = ROOT / config["publish_dir"]
    differences = []
    for path in sorted(publish_dir.rglob("*")):
        rel = path.relative_to(publish_dir)
        if not path.is_file() or not is_publishable(rel):
            continue
        status = compare(path, f"{base}/{rel.as_posix()}")
        if status:
            differences.append(f"{status:9} {rel.as_posix()}")
    for line in differences:
        print(line)
    print(f"{len(differences)} file(s) differ from {base}")
    return 1 if differences else 0


def compare(path: Path, url: str) -> str:
    """'' when the published bytes match, else 'missing' or 'differs'."""
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            published = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return "missing"
        raise
    return "" if published == path.read_bytes() else "differs"


if __name__ == "__main__":
    sys.exit(main())
