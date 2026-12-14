# Agent guide: mcrmp-atolls-catalog

## This Repository

The git-backed Portolan catalog for the Source Cooperative product
[numbersandstrings/mcrmp-atolls](https://source.coop/numbersandstrings/mcrmp-atolls):
a mirror of the IRD Millennium Coral Reef Mapping Project atoll census from
[DataSuds](https://dataverse.ird.fr/dataverse/Atolls). Created from
portolan-sdi/portolan-catalog-template.

### Build pipeline

Edit the inputs, never the generated output:

| Step | Command | Reads | Writes |
|---|---|---|---|
| 1 | `uv run tools/fetch_sources.py` | DataSuds API | `sources/` (ignored) |
| 2 | `uv run tools/build_data.py` | `sources/` | `staging/` data (ignored) |
| 3 | `python3 tools/build_styles.py` | palettes in the script | `catalog/*/styles/*.json` |
| 4 | `uv run tools/build_stac.py` | `staging/`, `metadata/*.yaml`, styles, `catalog/**/AGENTS.md` | `catalog/**/{catalog,collection}.json`, `README.md`, thumbnails |

Generated, do not hand-edit: every `catalog.json`, `collection.json` and
`README.md` under `catalog/`, and the style JSON. Hand-written: `metadata/*.yaml`
and every `catalog/**/AGENTS.md`.

### How the catalog publishes

Publish on merge. `.github/workflows/publish.yml` runs `tools/publish.py
--confirm` on each push to `main` that changes `catalog/**`, with credentials
from a GitHub OIDC exchange at the Source Cooperative data proxy (environment
`source-coop`, variable `SOURCE_SA_ID`). Data files are not in git; upload
them after a rebuild with `tools/upload_data.py --confirm`, using
`AWS_ENDPOINT_URL_S3=https://data.source.coop` and credentials from
`source-coop creds --format env`. This catalog uses `tools/publish.py`, never
`portolan push`.

### Checks beyond tests/run_all.py

- `uv run tests/check_doc_queries.py` runs every SQL block in
  `catalog/**/AGENTS.md` against the published files (`--local` reads
  `staging/`). Fix the doc or the data when one fails; never delete the query
  to make it pass.
- `python3 tools/check_sync.py` fails when the bucket's metadata differs from
  `catalog/`.

### The publish boundary

`catalog/` is the published catalog. Everything in it is published, and
nothing outside it ever is. Do not move a file into `catalog/` to make it
publish, and do not add a path outside `publish_dir` to `tools/publish.py`.
The boundary is the only thing standing between a scratch file and a public
bucket, and it holds because it is structural rather than a list of
exclusions.

### Data never enters git

Never commit a GeoParquet, COG, PMTiles, Zarr, or COPC file. If a gate needs
bytes to check, generate them in CI. Git keeps every version of a binary
forever and deleting it later reclaims nothing.

### The conformance allow-list

`ACCEPTED` in `tests/test_conformance.py` ships empty. Never add an entry
without a matching row in `docs/conformance.md` giving the rule, where it
fires, why it is accepted, and the issue tracking its removal.

### Published agent guides

Every claim in a `catalog/**/AGENTS.md` is either quoted from a source or
measured from the data. An invented join key or column name produces a
confident wrong answer that nothing downstream catches.

### The links back to this repository

`catalog/catalog.json` ships a `vcs` link and an `issues` link. Both hrefs are
setup placeholders, so `tests/test_setup.py` catches a half-edited repository.
The Portolan spec recommends these two links for a git-backed catalog. See
[git-backed catalogs](https://github.com/portolan-sdi/portolan-spec/blob/main/specs/best-practices/git-backed-catalogs.md),
which merged in August 2026.

Keep both hrefs absolute. The repository sits outside the published catalog,
so a relative href resolves against the public base URL. Each placeholder
holds a `://`, because `tests/test_links.py` treats an href without one as a
path and looks for it on disk.
