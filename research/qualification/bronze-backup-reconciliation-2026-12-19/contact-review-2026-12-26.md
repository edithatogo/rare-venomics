# Bronze contact review

The [file decisions](study-decisions-2026-12-26.md) cover 252 locations.
Twenty are text files. The original check counted 12 populated fields in
two investigation records. Both records remain excluded. Eighteen other
text files appear in the [reviewed manifest][manifest]. Keep the previous
measurements with the reader that produced them.

## What to recheck

On protected main, use the [read-only discovery workflow][discovery].
Set `retry_public_study_files` to true and `recovery_start` to
`contact-review`. It selects the original slots r34 through r43 and r149
through r158, totalling 2,300,125 bytes. Numeric starts still select every
remaining job through r158. Compare each returned locator, size and digest
with the earlier receipt. A retry counts once. Do not infer the new
observations from historical counts.

The [reader][reader] checks row labels and column headers for contact
fields, including coordinators. It returns counts only. An ambiguous
layout or unreadable file leaves the check incomplete. A newly populated
or incomplete selection needs disclosure review. A zero count by itself
cannot establish permission to share a file.

## Review and limits

[Independent reviewers][review] tested missing labels, ambiguous layouts
and unsupported claims of source unavailability. The [archive reader][archive]
requires affirmative matching evidence before a source can be classed
as unavailable. Neither a failed transfer nor an incomplete inventory
establishes that state.

The [discovery report][report] uses the 26 December coverage file. It
lists 44 releases on the publication path and seven for reuse. The
report, backup plan and audit reproduced the sealed producer output.
All 18 source decisions remain open. This review changes no release,
private custody requirement or scientific selection.

[manifest]: ../../releases/2026-12-26-bronze-inventory/manifest.json
[discovery]: ../../../.github/workflows/reusable-discovery-intake.yml
[reader]: ../../../scripts/bronze_study_check.py
[review]: contact-review-2026-12-26.json
[archive]: ../../../tools/hf-release/envenomation_archive.py
[report]: ../../registries/discovery-intake-latest.json
