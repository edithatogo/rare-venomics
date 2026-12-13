# Venom source relationships and reference contracts

Date: 13 December 2026 (Australia/Brisbane).
Owner: `WP-VENOM-SOURCE-CONTRACTS-02`; baseline
`773ef60b935503f61aeda56c67ab11a3d5234c90`.

This increment preserves source relationships already reviewed for V01 and
corrects source interpretation in the T06 reference helper. It adds no clinical
or biological finding and changes no frozen analysis or scientific admission.
The existing Python owners are extended because the actual private mapping and
reference helper need these contracts. A new framework or language port would
add no capability to this boundary.

## V01: retain every reviewed source association

The legacy mapping accepts one nullable `report_id` per document. The completed
source review retained richer associations privately, but nine documents with
multiple supplied reports had to be projected to null in that legacy intake.
This was a representation limitation. The executed evaluation retained every
document in one conservative group, so it did not split these relationships or
invalidate the completed comparison.

The mapping-only `v01-source-mapping-v3` replaces `report_id` with an explicit
`report_associations` array. All other unit fields retain their meanings. Each
association has exactly `report_id`, `relationship`, `basis` and `uncertainty`.
The relationship is either `supplied_citation` or `possible_report`.

| Relationship | Meaning | Dependence treatment |
| --- | --- | --- |
| `supplied_citation` | Reviewed association to a source-supplied citation, including a cited communication; external full-report verification is a separate question | Shared report identities constrain conservative grouping |
| `possible_report` | A named candidate association whose support remains uncertain | Also constrains grouping; requires nonblank uncertainty and a conservative grouping basis |
| Empty array | No resolved supplied/candidate report association in this mapping; uncertainty must explain the limit | Other source, event or person relationships still constrain grouping |

Neither category establishes a unique clinical event, patient, biological unit,
first reporter or care sequence. Duplicate associations, unsupported categories,
extra fields, blank identifiers, missing bases and malformed uncertainty fail
validation. `reviewed_report` requires supplied-citation evidence. A possible
association cannot be converted into confirmed identity by choosing that basis.

V3 builds connected components across source keys, every report association and
explicitly reviewed event/person identifiers. Excluded documents remain in the
relationship graph. An excluded document associated with A and B therefore
continues to connect admitted A-only and B-only documents. Admitted documents in
each component must share a group, and each group must have one partition.
Report, source, event and person namespaces remain distinct.

Preparation opts into this representation with `--mapping-version 3`; its
default remains the existing review-kind mapping version. Packet, first-pass,
adjudication and reference schema versions are unchanged. Human v1 and agent v2
mappings retain their existing behavior. The evaluator accepts v3 only through
the canonical validator and exact original-file, packet and adjudication hash
bindings. Re-pinning an outer reference does not adjudicate changed mapping bytes.

### Actual private preservation

The [aggregate receipt](v01-additive-mapping-validation.json) records a new
private serialization of the original rich mapping. It does not receive a new
reference or rerun extraction.

| Observation | Count |
| --- | ---: |
| Documents | 861 |
| Supplied-source associations retained | 840 |
| Documents with one association | 820 |
| Documents with two / three associations | 7 / 2 |
| Documents with no resolved association | 32 |
| Associations on the nine multi-report documents | 20 |
| Original identity levels: cited document / supplied message | 839 / 1 |
| Evaluation dependence groups | 1 |
| Historical private files verified unchanged | 184 |

Every association set agrees with the original rich ledger. All nonreport unit
fields, event/person nulls, review declarations, group assignments, uncertainty
and evaluation assignments are retained. All external report identities remain
unresolved. The original reviewer declaration describes the already reviewed
source decisions; serialization is not a new independent adjudication.
Only aggregate validation and byte identities are selected for publication.
Private mapping rows, citation literals and narratives remain private.

## T06: source hits are not automatically gene assignments

The [initial review](t06-initial-findings.json) and
[six executed counterexamples](t06-initial-probe-results.json) show that the old
helper coerced fractional and boolean counts, accepted negative counts, converted
a missing ClinVar response to zero, trusted an injected response digest and
overwrote an existing README after all 29 requests.

The saved reference also lists Q9BQ89 under the F10 query. The official
[UniProt entry](https://www.uniprot.org/entry/Q9BQ89) identifies its primary gene
as FAM110A and includes F10 as a synonym; the
[Reactome interactor record](https://www.reactome.org/content/detail/interactor/Q9BQ89)
retains the same alias. A `gene_exact` search can therefore return a synonym
match. The helper had discarded the gene metadata and described hits as anchors.
The [source identity note](t06-source-identity.json) records the retrieval mode
and exact limits. No replacement live API snapshot is claimed.

The successor output schema is version 2. It preserves primary names, synonyms,
taxon, review status and query hits, while separately listing human reviewed
primary-gene matches. Missing identity metadata remains unresolved. Wrong-species
and unreviewed entries cannot enter that primary-gene list. Reactome and ChEMBL
outputs are explicitly bounded search candidates; their biological relevance or
compound use has not been adjudicated. ClinVar and openFDA totals remain counts
for the exact queries, not independent causal-variant or clinical conclusions.

The helper requires explicit provider objects/lists and canonical nonnegative
integer counts. It checks response size, request identity, status, completed
timezone-aware timestamp and SHA-256 against the exact buffer parsed. Digests
are observed integrity receipts, not prospectively expected source pins.
Duplicate JSON keys and error-shaped responses fail closed. Genuine empty lists
and canonical zero counts remain valid observations.

Outputs require a fresh directory, checked before source IO and again before
writing. The default is now an artifact directory instead of the historical
qualification directory. Concurrent creation or a parent-link change fails
without overwriting the existing destination. A late filesystem failure may
leave a partial fresh directory; it raises and is not a completed reference
receipt. No atomic multi-file transaction is claimed.

The three historical T06 JSON receipts remain byte-identical. Their original
README now points to this correction. The old source metadata is preserved as
historical evidence, rather than rewritten to appear to have captured fields
that were not originally retained.

## Verification and receiving boundary

Separate agent sessions reviewed the V01 and T06 changes. Their executed probes,
source hashes, findings, repairs and limitations are retained beside this report.
The V01 review found an unhandled malformed-schema type; explicit type validation
and CLI privacy regressions repair it. The initial failure remains recorded.
The T06 reviewer executed 36 additional adversarial cases beyond its focused
unit tests. These are actual agent reviews from the same model family, not
independent human clinical validation.

The full local baseline did not pass: native Rust/Cargo, workflow and secret
scanning tools are unavailable in this runtime. Actual failures remain in
`local-baseline-attempt.json`; the post-change receipt retains its own result.
Engineering acceptance requires the existing installed native-hook replay on
the exact current-base merge tree, full hosted gates, changed-blob read-back and
receiving-main checks. The existing trusted publisher owns publication of the
reviewed manifest. No new consumer, uploader, workflow or scientific run is added.

The [PR241 receiving receipt](pr241-receiving.json) reconciles the prior
molecular-reference package and releases its path reservations in this
substantive increment. Other live T02, SeSAMe and assurance work is preserved.

## Remaining scientific limits

This work resolves representation and validation defects. Missing event/person
identity, external report confirmation, first-reporting and care-sequence
evidence remain unknown where the sources do not establish them. The two-positive
clinical documentation comparison is unchanged. No additional human clinical
pairs are admitted. T06 Day7 measurement-export, assay-linked QC/missingness,
physical batch interpretation, post-QC design and prospective freeze requirements
remain. A source contract repair cannot supply those data.
