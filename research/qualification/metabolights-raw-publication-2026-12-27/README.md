# MetaboLights original preservation: independent receiving

This candidate registers the 224 already measured, individually reviewed
MetaboLights RAW originals through the existing immutable publisher. It has
a separate receiving chain from the held PXD016503 proposal. Source
qualification, candidate registration, hosted receiving and immutable
publication are recorded as separate events.

## Fixed selection

| Stage | Added originals | Selected archive objects | Archive releases |
| --- | ---: | ---: | ---: |
| Exact 26 December baseline | 0 | 31 | 5 |
| First MTBLS9306 decision | 35 | 66 | 6 |
| Remaining MTBLS9306 decision | 25 | 91 | 7 |
| Fourteen MTBLS5430 groups | 164 | 255 | 21 |

The pipeline has 67 input releases. The two MTBLS9306 tranches preserve
60 provider paths and 54 distinct payload hashes, totalling 5,588,731,771
bytes. The MTBLS5430 groups preserve 164 paths and payload hashes,
totalling 51,490,431,664 bytes. Original inventory groups 3 through 16
remain separate whole-file releases, each below 4 GB. No original is
deduplicated out of its provider-path inventory.

The exact source decisions remain unchanged:

- [First 35 RAW review][first-review].
- [Remaining 25 RAW review][remaining-review].
- [Grouped 164 RAW review][grouped-review].

These decisions bind the retained provider metadata, observed SHA256 and
size, actual per-file measurement receipts and opaque review flags. They
preserve failed and cancelled historical run contexts while crediting
only individually verified objects. The accepted source terms are
EMBL-EBI Terms of Use; no article licence or CC0 grant is inferred for
these originals.

## Independent receiving boundary

The first transition starts at the exact
`coverage-2026-12-26.json` digest:

`2f81424c8b9012c2cda63d603b1b0e279280989e81e30a3f3c267f6f93371dad`

The three source-specific transitions preserve the other 17 records at
each stage. Their active snapshot is
[coverage-metabolights-raw-2026-12-27.json][coverage]. The original
MTBLS5430 source proposal and [release map][original-map] are immutable;
a separate [publication map][publication-map] binds the current manifest
statuses without changing group order, notices, object identities,
actual receipts or byte limits.

PXD016503 remains the exact historical zero-selection record, with
`expected_files: null` and `complete: false`. Its draft release is absent
from current pipeline registration and the active archive manifest set.
The three PXD draft planning JSON files remain unselected. The separate
RAW planning profile rebinds only the retained catalogue's administrative
pipeline identity; its scientific study definitions and three accepted
historical profile amendments remain unchanged.

The initial PXD qualification was received by the root integrator from
[run 52112616047][pxd-run], attempt 1, job 161138893550. One of twelve
data originals qualified; three transfers had premature EOF or size
mismatches, one had an unexpected transfer error, and seven were
unattempted after the 900-second budget. The independent 1,330-byte
README qualified. The final current-main check also failed after an
external documentation-only merge. Both cleanup flags were true.

Root verified artifact 17978106876, 28,752 bytes, with SHA256:

`71cb22aa3e37afe293fd190333f5f2aec9acac01fd9f28d4816114111927ec38`

The 157,255-byte receipt member has SHA256:

`3b96f53ea7a8b7e43a2588393a84712bd5da8f9bbf5954cbdbf48ba294807e54`

That unsuccessful source receiving event is retained. It supplies no
PXD publication or completeness credit. The original 80-path inactive
proposal is preserved at commit
`2587aa9c2323857f2561eacbc789b99457176501`; its map is Git blob
`7bfe992860728da88347804d203f487d7ad97d4f`.

## Publication and completeness

The existing publisher processes bounded releases independently. It
checks actual free space plus the existing 2 GB reserve, verifies
immutable remote readback, and then removes successful release caches.
Failed cache state and receipts remain available for inspection before
a retry. Existing no-overwrite, byte, time and disk bounds are unchanged.

Current manifest status `source_qualified_awaiting_publication` describes
the candidate's verified source inputs. It does not claim a hosted pass,
publication or scientific admission. Successful immutable publisher
readback is required before any newly registered original gains
verified archive credit.

MTBLS9306 selects 67 of the 70 public deposit files; two ZIPs and the
contact TXT remain source-linked. Its three selected article objects
remain separate. MTBLS5430 selects 177 of 178 deposit files; the contact
TXT remains source-linked and the previously selected article ZIP is
separate. Both source completeness flags stay false and their whole
source denominators remain unknown. No complete dataset or whole
archive backup is claimed.

## Validation and integration

The new metadata-only regressions exercise RAW receiving without a PXD
receipt, exact predecessor and source review bindings, immutable group
boundaries, actual receipt identity, duplicate payload paths, notices,
and refusal of premature completeness. Existing publisher, archive,
dataset and Bronze regressions retain the historical fixtures and test
independent partial publication credit. These are authored tests;
execution evidence must come from the current hosted candidate.

Actual PR520 preflight formatting findings are repaired in their owned
source and documentation paths. The publisher's only additional code
repair is the explicit `tuple[str, ...]` URL-list annotation; its verifier
pins that exact publisher. The pending PXD NOTICE receives formatting
and its own metadata hash update, with all original payload identities
still pending and registration inactive.

The integrator must overlay these exact files onto the current reviewed
main, preserving concurrent work and separately reviewed source
recovery changes, then receive fresh hosted checks before ordinary
protected integration or publication. No local project execution,
original request, workflow dispatch or publication occurred during
preparation of this contribution.

[first-review]: ../mtbls9306-raw-preservation-2026-12-27/file-release-review.json
[remaining-review]: ../mtbls9306-raw-remaining-2026-12-27/file-release-review.json
[grouped-review]: ../mtbls5430-raw-preservation-2026-12-27/file-release-review.json
[coverage]: ../envenomation-archive-2026-12-18/coverage-metabolights-raw-2026-12-27.json
[original-map]: ../mtbls5430-raw-preservation-2026-12-27/release-map.json
[publication-map]: ../mtbls5430-raw-preservation-2026-12-27/publication-map.json
[pxd-run]: https://github.com/edithatogo/rare-venomics/actions/runs/52112616047
