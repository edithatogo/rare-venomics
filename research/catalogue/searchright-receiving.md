# Receiving reusable Searchright dataset metadata

Searchright owns public source discovery, native query execution, pagination,
bounded retries and normalized source receipts. Rare Venomics receives its
versioned export, applies a reviewed candidate filter and preserves the exact
metadata snapshot through the existing Hugging Face publisher. The Python
receiver is an offline projection at the existing publication boundary; it adds
no HTTP client, provider implementation, scheduler or upload protocol.

This is a bounded increment of `T08.api_catalogue` and
`T09.metadata_publication`. Their earlier accepted scopes remain historical;
this increment needs its own source-bound checks and receiving evidence. It
does not change scientific milestone readiness.

## Reviewed inputs

[The collection manifest](../registries/searchright-collection.json) records
18 independent native queries: Kabuki, Sotos, ADNP, Fabry, Gaucher and Niemann
Pick in OmicsDI, GEO DataSets and DataCite. These words are an explicit initial
subscription, not an exhaustive disease ontology or a recall guarantee.
DataCite applies its Dataset resource filter; GEO queries explicitly select
series entries. The source-specific queries are retained without claiming that
the providers interpret them equivalently.

[The filter profile](../registries/searchright-catalogue-profile.json) pins the
full Searchright Git revision and fixed collection manifest path. The receiver
requires exactly one source outcome per approved request, including failures.
The provider, label, native query, policy, initial cursor, page size and run
identities must match the reviewed declaration. Source receipt counts must
match all exported observations before filtering.

The producer revision pin identifies the actual checkout used to create the
export. It must advance to the reviewed Searchright revision that contains the
collection implementation before live operation. The receiving revision is
separate: it identifies the Rare Venomics checkout and its filtering and
publication code. A source receipt's existing BLAKE3 result digest remains a
producer digest. The archive additionally binds the exact UTF-8 export bytes by
SHA-256; it does not reinterpret the producer digest as SHA-256.

The unchanged publisher retains its historical GitHub source name,
`edithatogo/rare-omics-atlas`, which redirects to the same Rare Venomics
repository. The receiving receipt retains the canonical
`edithatogo/rare-venomics` identity. The catalogue publication receipt records
both names explicitly; the frozen publisher and scientific reviews stay intact.

## Candidate decisions

The current profile selects human methylation candidates using title, subject
and literal source assay labels, and either reported taxonomy ID `9606` or the
exact source organism label
`Homo sapiens`. It preserves the source's literal labels and original taxonomy
IDs. Recognizing an approved label does not fill a missing taxonomy ID.
Contradictory reported taxonomy IDs and organism labels hold the candidate for
resolution instead of choosing whichever assertion matches the profile.
`assay_labels` retain source-declared GEO assay type or OmicsDI omics type.
Matching a label only selects metadata for enrichment; it does not confirm a
molecular modality, platform or downstream analysis eligibility.

| Observation | Receiving decision |
| --- | --- |
| Complete, matching text and organism | Candidate: native enrichment |
| Matching text with no reported taxonomy | Held: taxonomy unreported |
| Matching observation from a partial source | Held: source incomplete |
| Non-dataset, exclusion or taxonomy mismatch | Excluded: recorded rule |
| Failed query | Failure retained; no records or successful-zero count |
| Missing record or unknown receipt | Reject the complete export |
| Duplicate observation or altered query | Reject the complete export |

Source failure does not discard unrelated successful sources. Query exhaustion
means only that the provider exhausted that particular query in that run.
Budget truncation remains partial. The receiver's own size/count boundaries
fail explicitly instead of publishing a truncated projection.
The export limit is 32 MiB and 10,000 observations; reviewed profiles retain
the existing shared loader's 4 MiB default. The current 18-query profile admits
at most 500 records per request, so its record budget fits the receiving bound.

Each observation is identified by `(source_receipt_id, record_id)`. Repeated
observations across queries remain visible. The same accession in two source
receipts is not a second cohort, and two differently named accessions are not
assumed independent. Dataset DOIs and source-reported relationships remain
distinct from publication PMIDs/DOIs. A DataCite relation mentioning a GEO
accession does not become a primary GEO dataset identity.

DataCite relationship arrays retain at most the first 128 entries in the source's
order after the producer validates every returned entry. For a reported array,
`related_identifiers_total` records its original length and
`related_identifiers_truncated` records whether the projection omits entries.
The receiver requires both markers together, validates their types and agreement
with the retained count, and preserves them in each catalogue row's
`source_metadata`. A truncated projection has
`relationship_status: source_reported_incomplete_unverified`; complete linkage
interpretation remains held. An exhausted dataset query can still be complete,
and an otherwise matching row can remain a metadata discovery candidate.

A false truncation marker describes only the received source array. It does not
verify the relationships or assert complete biological linkage. Historical
exports without the marker pair remain accepted without an invented total or
completeness claim. An absent or null source array is distinct from an explicitly
reported empty array, whose markers are zero and false. The exact source export
and these projected markers remain within the same immutable snapshot.

`reported_sample_count` retains the unit `source_samples`. It is not an
independent participant count. Organism, platform, assay and source query
translation remain unverified source assertions. Missingness stays explicit.
Rights status and molecular file availability remain `unverified` in every
candidate. The receiver never grants source redistribution or scientific
admission.

## Fixed snapshot and replay

The snapshot identity binds the exact source export, reviewed filter and
collection profiles, producer revision, receiver revision and receiver code
digest. The directory is immutable; replay verifies every existing byte and
rejects changed files, extra files or linked paths.

| File | Retained content |
| --- | --- |
| `source-export.json` | Exact sanitized export before local filtering |
| `filter-profile.json` | Exact reviewed Rare Venomics filter bytes |
| `collection-profile.json` | Exact reviewed queries and budgets |
| `catalogue.jsonl` | All observations and candidate/held/excluded reasons |
| `sources.json` | Every source outcome, receipt, query and policy |
| `accessions.json` | Unique candidate GEO/PRIDE IDs for native enrichment |
| `receipt.json` | Provenance pins, counts and explicit non-admission flags |
| `manifest.json` | Fixed paths, bytes, SHA-256 values and metadata basis |

The payload destination is
`silver/catalogue/searchright/<profile_id>/<full_snapshot_sha256>/` within
`edithatogo/rare-omics-atlas`. The shorter publisher release identifier retains
the first 48 snapshot hex digits to fit the existing publisher contract; the
complete digest remains in all payload paths and the receiving receipt.

The original public metadata export and both profiles are included so later
reviewed filters can operate after a GitHub Actions artifact expires. Original
source API responses, article abstracts, contacts, participant attributes and
molecular payloads are not part of this export. The archive is a reusable
dataset catalogue, not a copy of each provider's entire database.

Use the receiver with exact identities:

```sh
python scripts/searchright_catalogue_receive.py \
  --export /absolute/path/source-export.json \
  --export-sha256 "$EXPORT_SHA256" \
  --producer-revision "$SEARCHRIGHT_REVISION" \
  --profile research/registries/searchright-catalogue-profile.json \
  --source-revision "$RARE_VENOMICS_REVISION" \
  --output-dir /absolute/path/new-snapshot
```

The receiving command does not publish. The trusted existing publisher checks
its reviewed source checkout, regenerates the entire bundle from the exact
export and tracked profiles, compares all bytes, and uses its established
immutable commit and readback path. A standalone fixture can verify software
behavior; it cannot qualify a live source or public transfer. Publication
requires a real live receipt and the existing current-main verification gates.

## Next-step boundary

`accessions.json` is source metadata input. The existing Rust catalogue still
owns exact GEO/PRIDE resolution, assay/platform tables and downloadable file
metadata. When extending a previously registered accession set, subtract those
already present before passing additions to its existing interface. Retain the
native catalogue's explicit failures and provenance.

The existing publisher workflow runs native enrichment in a separate read-only
job after the discovery bundle is retained. It selects at most 100 new
GEO/PRIDE accessions per run, records already registered and pending accessions,
and labels each new seed as an unverified discovery candidate. Pending
accessions need a subsequent reviewed batch; they are not counted as enriched.
The job has an independent 20-minute limit and cannot block catalogue
publication. Its metadata tables and outcomes remain 14-day Actions artifacts
in this increment. The source export, profiles and filtered catalogue are the
immutable Hub archive; native enrichment is not silently promoted into it.

New candidate metadata can be added automatically under the reviewed profiles.
Actual file acquisition continues through the existing per-object rights,
resource and reviewed-manifest route. Analysis still requires native source and
assay identity, tissue/platform compatibility, molecular eligibility, technical
QC, overlap assessment, the applicable frozen protocol and method admission.
No discovery row creates an admitted study, a person-level linkage or an
analysis job on its own.

The prior lysosomal preflight script remains historical evidence for its
one-off discovery. New source-search logic belongs in Searchright; local
Rare Venomics work should extend the reviewed subscription or domain filter
instead of adding another provider loop.

## Qualification scope

The receiver test suite exercises successful replay, all-source failure,
partial-source retention, cross-query duplicate observations, source namespace
boundaries, explicit unknown taxonomy, exact byte manifests, CLI rejection and
malformed/unreviewed input. It uses synthetic normalized records, not measured
provider completeness or scientific cohorts. The package's qualification record
retains actual command results and source digests; hosted source execution and
immutable Hub readback require their own receipts.
