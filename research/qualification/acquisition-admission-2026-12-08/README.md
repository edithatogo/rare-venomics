# Acquisition, publication and admission reconciliation — 8 December 2026

## Decision

The initial three-archive acquisition and the seven registered publication
releases have executed. Full acquisition of the 29-accession catalogue and
scientific admission have not. The source catalogue, byte preservation,
technical qualification and scientific gates have different acceptance criteria.
The [machine receipt](receipt.json) binds the observations below to exact
artifacts and revisions; [Conductor](../../../conductor/dependencies.json)
remains the sole mutable milestone record.

## Observed acquisition and publication

Audited GitHub main: `652f78bdec2781545a9acdba6526ce3ab169d34e`,
[PR #149](https://github.com/edithatogo/rare-venomics/pull/149).
Actual [publication run 47860380862](https://github.com/edithatogo/rare-venomics/actions/runs/47860380862)
and independent immutable Hub read-back establish:

| Source or output | Actual completed scope |
|---|---|
| GEO originals | GSE97362, GSE116300 and GSE218186; all three original archives, 3,828,981,760 source bytes; release at `3e9eba78afc01860a424dda8032aa61b0c0c14f7` |
| Synthetic T07 input | 28 selected native synthetic files, receiving contract and notice; release at `431a10a62c9ccaf34fa268907efa54284218daff` |
| CPIC history | Two exact CC0 history/licence files and notice; release at `f0b716ea13225c37622028a948359acaba2f9bfc` |
| Engineered lysosomal models | 13 exact CC BY 4.0 workbooks and attribution; release at `7329bfc92115991525eae2517f412a5956bebe53` |
| Catalogue and V01 | Original immutable catalogue and four V01 public metadata/aggregate objects verified for reuse; V01 is not clinical event data |
| Current notices | Exact-preimage replacement of the three registered notices, verified at `d942d13b421aa25b50903229aee1a19f8ecf4926` |
| Engineering output | 20 verified objects at `ae04195dbe4dd5c8cb8c751a98a3d88fd5b2c37b`; two passed checks, 164 held scientific cells, zero failed cells |

The notice revision in the publication receipt is authoritative. All release
object counts include manifests, notices or provenance where applicable; they
are not independent cohort counts. The downloaded original and repeat ZIPs
match GitHub's published SHA-256 and pass CRC checks. Independent live read-back
checked 102 paths/sizes, all 89 small-object Git OIDs and 13 LFS objects. The
original publisher verified LFS SHA-256 against acquired bytes; the audit did
not download the bulk archives again.

The output execution status is **partial**, with `scientific_admission: false`.
Its successful transfer is a separate `published_verified` receipt. Preserve
the original interpretation's pre-publication state rather than rewrite it.
The repeat establishes `already_published_verified` for the same analysis ID.
No schedule-triggered run on this exact source revision was observed; the
schedule is configured, and repeated execution is proven idempotent.

## Fresh catalogue acquisition

[Catalogue run 47859547649](https://github.com/edithatogo/rare-venomics/actions/runs/47859547649)
completed 29/29 accessions and 114/114 requests with zero failed requests. Its
retained, hash-verified tables contain 2,532 series-assay membership rows,
2,465 distinct assay accessions and 4,514 file metadata rows. These are source
listings, not downloaded file counts or independent participant counts. This
December projection is retained in Actions; the published engineering audit
consumed the immutable November snapshot. The new receipt explicitly reports
publication and scientific admission false.

The 29 accession dispositions are three registered original mirrors, 20
conditional source-linked selections, one unresolved legacy rights selection
(PXD003403), three pending direct-file qualifications, one conditional public
GEO array selection with controlled EGA material excluded, and one selected
metadata-only record. The 19 additional source groups are tracked separately.
New reviewed manifests are selections until their own actual transfer and
immutable read-back succeed.

## Received technical comparator and unchanged scientific holds

[PR #107](https://github.com/edithatogo/rare-venomics/pull/107) had already passed
its native MethylAid comparator and strict checks on the candidate and receiving
main. The exact receiving runs are
[native 47523134598](https://github.com/edithatogo/rare-venomics/actions/runs/47523134598)
and [strict 47523134590](https://github.com/edithatogo/rare-venomics/actions/runs/47523134590).
The current test blob is unchanged. Its previously pending narrative is
superseded by the [received technical record](../t07-methylaid-comparator-2026-12-05.md).
No unchanged native workload needs to be rerun just to correct its status.

There are still **257 held declarations, 84 review-scope exclusions and zero
scientifically admitted cohorts** across the 341-assay declaration ledger.
Actual assay/person/specimen/family mappings, native-control eligibility,
material overlap and age semantics, justified prospective sample policy,
approved cohort processing/QC and post-QC estimability remain unresolved.
N1 is not frozen. The fixture's 89.5911% combined usable-M result still fails
the proposed 95% criterion; successful technical comparison does not validate
or lower that threshold. V01 event access/clinical QC/institutional decisions
and V02 animal/specimen/exposure linkage remain separate.

## Permissions and ownership

| Required action | Observed permission or missing requirement | Owner and next action |
|---|---|---|
| Reviewed GitHub changes | Repository access exists; protected merge checks apply | Integrator stages a PR and receives actual installed native-hook replay, strict, privacy, dependency and coverage checks on the current-base tree |
| Selected public-source publication to the atlas | Trusted Publisher OIDC has actually succeeded | Existing T09 workflow; no new static HF token, blanket owner-device or blanket author-consent requirement |
| Correct the canonical estate entry | Connector direct commit and PR creation both denied; supported browser fallback has no signed-in session | Credential operator supplies a route with write access to `datasets/edithatogo/dataset-estate-registry`, or applies the [validated single-row correction](estate-row-correction.json); other 78 entries stay unchanged |
| Admit scientific human-data analysis | Actual institutional classification and applicable conditions absent | Responsible institution/authorised investigator receives the [existing determination packet](../../source-access-ethics.md); do not self-issue an exemption |
| Resolve assay/control/age/independence holds | Missing source and scientific evidence, not API permission | T01 and T07 curate the exact selected cohorts and prospective policy; retain unresolved rows |
| Expand additional sources | Exact file identity, byte pins and applicable source terms required | Existing source owners; PXD003403 legacy terms, controlled/gated sources and unknown file identities remain held only where relevant |

The estate's current main remains `bc551011281caabca9cc2d6e37a72459d8367242`.
The prepared correction fixes the stale metadata-only status and old GitHub
origin. It passes the existing schema, preserves all 78 other rows and is
**unpublished**. This is the remaining external publication permission; it is
not evidence that the working atlas OIDC publisher lacks access.

## Verification and engineering N2

Exact audited main [Strict CI 47859547481](https://github.com/edithatogo/rare-venomics/actions/runs/47859547481)
passed all 34 checks, 302 harness tests and 84 publisher tests; changed-line
coverage was 1,075/1,117 (96.24%). The independent local pre-change strict
attempt failed because pinned native tools were missing and uv differed. Its
failure and receipt hash are retained in the machine record; neither that
attempt nor historical hosted success qualifies a new candidate. Use the
existing API-stage/native-hook replay lane for the new reviewed tree.

Engineering N2: the existing publisher, immutable input reception, two fixed
adapters and source-bound result interpretation form a verified bounded loop.
No new statistical method, independent human cohort, clinical result or journal
novelty follows. The complete held family and original failures are retained.
The new source-preservation batch extends the input inventory only; scientific
cells remain held. Full T09 archival waits for its actual estate acceptance;
T01/T07/V01/V02 scientific parents remain open.
