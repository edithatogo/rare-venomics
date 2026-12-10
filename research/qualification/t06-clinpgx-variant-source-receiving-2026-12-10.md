# ClinPGx variant annotation source receiving

10 December 2026, Australia/Brisbane.

## Received source and decision

The exact public ClinPGx variant annotation archive was received and its
complete four-table structure was checked. This closes a source-byte and
literal-schema increment. Public payload distribution and scientific
admission remain unselected. The [paired receipt][receipt] binds the source,
all seven archive members, observed results and limitations.

The [official downloads page][downloads] exposed the selected ZIP. A direct
HTTPS attempt returned 403 and was retained. The visible download action
first opened an optional survey; its explicit skip-and-download control
then supplied the archive. No role, institution or other identifying
information was submitted. The earlier download wait timed out before
that survey step; it was not a corrupt-file result.

The original ZIP is 4,332,334 bytes, with seven unique members and complete
ZIP CRC verification. Its SHA-256 is:

```text
26d19d72d9c2542bed65c92a3773f08e4cd28b46aa30fcb8397d8b935a4d55fa
```

The bundled creation marker is dated 5 December 2026 and reports
00:52:03 PST. The download URL is mutable; this receipt pins the observed
bytes without inventing an immutable upstream release. The exact original
is retained privately.

## Actual structural results

All four complete TSV files were parsed with strict standard-library CSV
handling. The receiving replay also passed under the repository's pinned
Python 3.15.2. All five pages of the bundled README were inspected.

| Source table | Rows | Columns |
| --- | ---: | ---: |
| Phenotype annotations | 14,609 | 25 |
| Drug annotations | 13,096 | 22 |
| Functional annotations | 2,198 | 23 |
| Study parameters | 36,209 | 17 |

The annotation files contain 29,903 unique, nonblank annotation IDs and
9,247 distinct literal PMID strings. All PMID fields are nonblank numeric
strings. The study-parameter IDs are also unique and nonblank. There are
no malformed row widths or unresolved annotation references.

The literal Gene field has 2,084 distinct nonblank values and 2,085 values
including blank. Exactly 810 annotation rows have a blank Gene field.
These are source-field counts, not a count of independently curated genes.

Study parameters reference 28,631 annotation IDs. The remaining 1,272
annotations have no study-parameter row and remain explicitly observed
missing coverage. No value was imputed. The [source help][help] describes
three distinct annotation templates and non-exhaustive literature curation.

Annotation records, study-parameter rows and publications are different
units. These counts do not establish independent people, cohorts or
replicated studies. Different publications can also share participants.

## Exact terms and distribution boundary

The current [provider policy][policy] was read in the rendered official
page. Its last-modified literal is `11/06/2026`; no date-format assumption
was needed. ClinPGx/PharmGKB and CPIC have distinct terms.

The bundled notice names CC BY-SA 4.0 and also specifies prior recipient
agreement and available proof for redistributed changed or reused products,
plus a no-sale condition. Those source-specific statements are retained
alongside the differently worded web policy. The licence label alone is
not treated as permission for an unrestricted mirror.

The selected payload is not registered in the public publisher. Independent
review must resolve the exact downstream distribution conditions,
attribution and compatibility before any such registration. The downloads
page separately excludes related-project datasets from this data-use
agreement; none of those datasets was acquired.

## CPIC receiving and overlap

Both already registered CPIC releases were independently received from
the successful protected publisher run 48476135659. All 24 inputs in that
run were remotely verified. The two CPIC manifests were separately read
and rehashed at this immutable Hub revision:

```text
53d72b8aff5ebf4cb7a3e1b278d4120f304e56a8
```

This supersedes a current blanket write-access hold for those exact
published releases while preserving the earlier failed transfer history.
PR #132 is merged; its bounded native corpus replay need not be re-created
gene by gene. This receiving did not rerun that historical replay.

Exact whole-field gene matching finds source coverage for all 15 received
CPIC workbook genes in the new archive. This is lexical scope overlap.
It does not show reference equality, independent evidence, clinical
agreement or resolved publication/cohort overlap. CPIC's CC0 designation
does not apply to the newly received ClinPGx archive.

## Next bounded work

Receive an independent review of this exact archive and aggregate receipt.
Resolve the source-specific distribution conditions and version-preserving
retention, then name an evidence-provenance consumer before implementing
another adapter. Preserve annotation and PMID relationships without
converting table counts into biological independence.

No public raw payload, production consumer, allele caller, prescribing
rule, clinical inference or toxin-function workflow is added. V02's animal
and human-event linkage questions remain independently qualified by their
source owners. Milestone states and dependencies, scientific admission and
N1 are unchanged.

[receipt]: t06-clinpgx-variant-source-receiving-2026-12-10.json
[downloads]: https://www.clinpgx.org/downloads
[help]: https://www.clinpgx.org/page/downloadVariantAnnotationsHelp
[policy]: https://www.clinpgx.org/page/dataUsagePolicy
