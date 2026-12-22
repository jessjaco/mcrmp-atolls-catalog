# Portolan Conformance

Conformance means passing [rashid](https://github.com/portolan-sdi/rashid),
not claiming to conform, so it runs in CI:

```bash
python3 tests/test_conformance.py
```

That gate fails on any error-severity finding whose rule is not listed below.
The list starts empty and it must never grow without a row here. A known
deviation with an issue number is a debt someone can pay off. A silently
widened allow-list is a false claim about what this catalog conforms to.

## The rashid version floor

The gate needs rashid `>=0.5.2,<0.6.0`. It reads `rashid --version` and fails
outside that range. It also fails when rashid is absent, and prints the install
command. A skip would report a green run for a catalog that no validator read.

The floor is 0.5.2, reviewed with its bundled Portolan v0.3.0 rules.
The CI install step uses the same range as the gate.

The upper bound stops an unreviewed 0.6 rule set from changing what this gate
means. Review the new rules before you raise the bounds.

`tests/test_stac_valid.py` checks STAC schemas and declared extensions with
`stac-node-validator`. Both validator gates fail when their tool is absent.

## Accepted deviations

None.

## Known warnings

Warnings do not fail the gate and need no `ACCEPTED` entry. These are
expected, and should not be "fixed" by changing the catalog:

| Rule | Where | Why it fires | Tracking |
|---|---|---|---|
| PTL-DAT-005 | `atolls`, `geomorphology` | The collection bbox crosses the antimeridian (west 37.40 > east -33.66), which STAC allows. The check compares it with a naive asset union of [-180, 180] and calls it inconsistent, though the crossing box contains every feature. The crossing box makes clients frame the atolls (Indian Ocean to Caribbean, centered on the Pacific) instead of Africa. | upstream issue not yet filed |
| PTL-PRO-002 | all collections (info) | No `canonical` link. DataSuds publishes no STAC catalog to point at. | none needed |

<!--
When you accept one, add a row and a section explaining it, like this:

| Rule | Where | Why accepted | Tracking |
|---|---|---|---|
| PTL-VIZ-001 | all thumbnails | WebP is not yet permitted; the size saving is 4x | portolan-spec#121 |

Then add the rule id to ACCEPTED in tests/test_conformance.py. Both, or
neither.
-->
