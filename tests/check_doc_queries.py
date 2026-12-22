# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=2.0"]
# ///
"""Run every SQL block in catalog/**/AGENTS.md and fail if one errors or returns no rows.

Queries are read from the published docs themselves, so the docs are the only
copy. Mark a block that should return no rows with an HTML comment on the line
before its fence: <!-- query: no-rows -->

Queries run against the published URLs. To test before an upload, point them at
the local staging directory instead:

    uv run tests/check_doc_queries.py
    uv run tests/check_doc_queries.py --local
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_BASE = "https://data.source.coop/numbersandstrings/mcrmp-atolls"
BLOCK = re.compile(r"(?P<marker><!-- query: no-rows -->\s*\n)?```sql\n(?P<sql>.*?)```", re.DOTALL)


def main() -> int:
    """Run all documented queries and report failures."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="read staging/ instead of the bucket")
    args = parser.parse_args()

    failures = 0
    for doc in sorted((ROOT / "catalog").rglob("AGENTS.md")):
        for number, match in enumerate(BLOCK.finditer(doc.read_text()), start=1):
            sql = match.group("sql")
            if args.local:
                sql = sql.replace(PUBLIC_BASE, str(ROOT / "staging"))
            error = run_query(sql, expect_rows=not match.group("marker"))
            label = f"{doc.relative_to(ROOT)} query {number}"
            print(f"{'FAIL' if error else 'ok  '} {label}{': ' + error if error else ''}")
            failures += bool(error)
    print(f"{failures} failing quer{'y' if failures == 1 else 'ies'}")
    return 1 if failures else 0


def run_query(sql: str, expect_rows: bool) -> str:
    """'' on success, else a short description of the failure."""
    connection = duckdb.connect()
    try:
        # Setup statements (INSTALL, LOAD) come first; the last statement is the query
        statements = [part for part in sql.split(";") if part.strip() and not is_comment_only(part)]
        for statement in statements[:-1]:
            connection.execute(statement)
        rows = connection.execute(statements[-1]).fetchall()
    except duckdb.Error as error:
        return str(error).splitlines()[0]
    finally:
        connection.close()
    if expect_rows and not rows:
        return "returned no rows"
    if not expect_rows and rows:
        return f"expected no rows, got {len(rows)}"
    return ""


def is_comment_only(statement: str) -> bool:
    """True when a statement holds only SQL comments."""
    return all(not line.strip() or line.strip().startswith("--") for line in statement.splitlines())


if __name__ == "__main__":
    sys.exit(main())
