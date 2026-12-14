# mcrmp-atolls-catalog

The metadata and build scripts for **Atolls of the World (MCRMP)**, a
[Portolan](https://www.portolan-sdi.org/) catalog published on Source
Cooperative at
[source.coop/numbersandstrings/mcrmp-atolls](https://source.coop/numbersandstrings/mcrmp-atolls).

The catalog is a cloud-native mirror of the Millennium Coral Reef Mapping
Project census of 598 atolls, produced by Serge Andréfouët (IRD, UMR ENTROPIE)
and published on [DataSuds](https://dataverse.ird.fr/dataverse/Atolls) under
[CC-BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The
published copy keeps that license. Cite the producer:

> Andréfouët, S., Paul, M. 2023. Atolls of the world: A reappraisal from an
> optical remote sensing and global mapping perspective. Marine Pollution
> Bulletin 194, 115400. https://doi.org/10.1016/j.marpolbul.2023.115400

## What is here

- `catalog/` — the published STAC catalog (metadata only). Data files live in
  the bucket, not in git.
- `metadata/` — hand-written titles, descriptions, provenance and known issues
  that the build turns into STAC and READMEs.
- `tools/` — the pipeline: fetch from DataSuds, convert to GeoParquet and
  PMTiles, write styles, generate STAC, publish.
- `tests/` — gates run in CI, plus a check that runs every query in the
  published agent guides.

See [AGENTS.md](AGENTS.md) for the build steps and how publishing works.

## Contributing

Found a wrong description, a broken query or a data problem?
[Open an issue](https://github.com/jessjaco/mcrmp-atolls-catalog/issues) or a
pull request that edits `metadata/*.yaml` or a `catalog/**/AGENTS.md`. Merged
changes publish automatically. Problems in the source data itself belong with
the producer, through the [DataSuds records](https://dataverse.ird.fr/dataverse/Atolls).
