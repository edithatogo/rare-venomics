# Local data layout

Logical directories are bronze (originals), silver (qualified observations),
gold (analysis outputs), and reference-cache (pinned public annotations). Create
them only when needed; their contents are ignored by Git.

No patient files belong in this repository. Keep small factual source/rights
registers in research/registries and actual check receipts in
research/qualification. See [medallion layout](../research/medallion-layout.md)
and [initial intake
receipt](../research/qualification/initial-source-receipt.md).

Scientific results now exist within the scopes of the
[accepted Kabuki comparison][kabuki-results] and
[venom and host-response release][venomics-results]. Their immutable receiving
records govern their status; an ignored local data directory is a working cache.
The [storage decision](../research/storage-evolution-2026-12-18.md) keeps the
current file/manifest backend and qualifies optional table formats separately.

[kabuki-results]: ../research/qualification/kabuki-cpg-completion-2026-12-10.md
[venomics-results]: ../research/releases/2026-12-11-venomics-first-results/N2.md
