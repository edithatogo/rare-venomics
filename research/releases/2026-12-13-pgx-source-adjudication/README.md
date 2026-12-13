# PGx source-adjudication evidence release

This release preserves the complete eligible aggregate evidence for the
13 December 2026 continuation of the held PGxCorpus source review. It uses
the existing `edithatogo/rare-omics-atlas` Hugging Face dataset and trusted
publisher. It adds no consumer, model execution or clinical admission.

All 36 selected relations and 31 source notes received two actual separate
agent first passes and a third-agent adjudication. The reference retains
26 resolved interpretations and ten unresolved relations. Its complete
reference and evaluation procedure were frozen before comparison with the
two unchanged saved baselines. Original author annotations and the earlier
2,835-relation benchmark remain unchanged.

The public methods and results are selected for this release's `analysis/`
directory on Hugging Face. Their Git source directory is
`research/analyses/pgx-source-adjudication-2026-12-13`. The manifest identifies
every exact source path, byte count, SHA-256, Git blob and Hub destination.
The generated publisher provenance identifies the actual receiving Git
revision and publication context. Internal method-document links follow the
receiving Git layout; use its recorded source revision when a relative link
does not resolve in the Hub copy.

Read [NOTICE.md](NOTICE.md) and the complete original corpus licence in the
analysis files. The authors' source and its licence are distinct from the
repository's code licence. Source sentences, annotation-note payloads,
individual review decisions, source crosswalks and prediction rows remain
private. The released reference hashes preserve their evidence identity.

The fixed cues agree with 23/26 resolved interpretations; always affirmed
agrees with 12/26. Incorrect affirmation among nonaffirmed interpretations is
2/14 versus 14/14. These are selected-subset agreements with an agent
reference, not human clinical accuracy or evidence of general improvement.
No resolved hypothetical-negated example was available. Full confusion
matrices, every selected relation-type stratum and undefined metrics remain
in the results.

Only a successful trusted-main publication and complete immutable Hub
read-back establish storage. A prepared manifest or local dry-run alone is
not a publication receipt. Scientific and clinical limits remain unchanged
by storage or passing repository checks.
