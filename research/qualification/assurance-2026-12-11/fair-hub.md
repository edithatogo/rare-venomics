# A04 and A08 qualification — 11 December 2026

The [machine record](fair-hub.json) separates actual checks, advisory gaps and
the remaining integrated receiving boundary. This contribution belongs to the
single A01–A08 package. It does not admit a new scientific consumer or publish
any data by itself.

## FAIR software: actual evidence and remaining gaps

The received CFF and CodeMeta bytes require no correction. The CFF passes the
official 1.2.0 schema at `396f738fb025b1d8acdb02a56ffc923f95dc8999`;
four missing-required-field fixtures fail as expected. PyLD 3.3.0 expands
CodeMeta using the exact 3.0 context at
`19a4de2deb55ab7c907984bc9333f45eb5f50412`. The loader rejects an unexpected
remote context. All expected property IRIs survive expansion. These are format
and bounded semantic checks, not a registration, DOI or peer-review award.

Actual howfairis 0.14.2 evaluated received source
`6074b9fb3fa28931b7521069782aab98ae49dde1` using `--branch` and no credentials.
It reports **3/5**: public repository, recognised licence and citation metadata
are positive; a recognised registry badge and quality checklist badge are
negative. Its raw exit code is **1**, from the missing FAIR badge
call to action.
The [unaltered output](fair-hub-howfairis-exact.log) and
[execution receipt](fair-hub-howfairis-exact.json) retain that distinction.
No badge was added to change the exit code.

The earlier hosted 2/5 baseline assessed the previous default branch. The
PR #207 receiving-main advisory run `48642702753` failed with HTTP 403 while
asking GitHub for the default branch, so it supplies no new score. Exact-branch
selection avoids that lookup. The upstream pinned action exposes only the
repository URL and installs dependencies into a mutable Docker base; it has not
been given credentials. A credential-free, pinned CLI receipt on the integrated
hosted workflow remains the receiving requirement.

The first local CLI attempt used `--ignore-repo-config`. Upstream combines that
flag with its default remote filename and asserts before
assessment. That failure is retained.
The second attempt uses normal configuration semantics at the
exact source, where no `.howfairis.yml` was present.
The score is not an external certification or an owner
acceptance decision.

### Manual checklist and Python component applicability

The machine record assesses all **15 ARDC v0.2 questions**, selecting 14 exact
answer identifiers and leaving software release versioning (`i:q1`) unassessed.
Independent review found that an immutable Git SHA does not demonstrate an
incremented software version at every release; the earlier selected answer was
withdrawn. Each question retains its evidence statement. This manual assessment
uses a separate agent context and does not claim a numerical FAIR score.
Immutable revisions identify source snapshots, while release versioning,
long-term archival persistence and compatibility semantics remain unproved.
The validated CFF and CodeMeta supply machine-readable code licence information;
original data retain their own terms.

The operational Python publisher has pinned dependencies,
documented installation, dry-run and publication commands,
tests, licence and citation metadata. Its
`[tool.uv] package = false` declaration is intentional: it is
not an independently distributed Python package.
The [pyOpenSci scope guidance][pyopensci] informs the
documentation and test review. No wheel, PyPI release, submission or pyOpenSci
acceptance was invented to complete this control.

## Hub: exact read-back and corrected metadata

The existing `pipeline.py inventory-inputs` route actually verified **30/30
registered releases**: **171 downloaded SHA-256 checks** and **78 LFS SHA-256
metadata checks**. Generated provenance is also checked
by the existing receiver. The registry declares **220 object
entries**, including repeated historical paths; it does not
describe 220 unique files. Current releases bind Hub revision
`c6087dabbe1b82aa214d73f6dab1fb4985c90521`, and historical reuse releases retain
their recorded revisions. No large raw-original download is claimed.

The proposed metadata release reuses the existing publisher's exact preimage
guard for the current README: 7,098 bytes, SHA-256 beginning `aaa8a885`.
Its four payloads are the corrected card, release inventory,
Croissant projection and notice.
The existing publisher's actual local dry-run verifies all six
resulting objects, including generated manifest and provenance. Actual upload
must use `pipeline.py publish-inputs`: the standalone publisher deliberately
rejects notice replacements. A fixed metadata-only publication plan binds this
one manifest with no consumers; the canonical scientific input registry stays
unchanged. Plan validation, the observed preimage comparison and the existing
guarded-notice regression pass. The current-base production dry-run remains for
the integrated hosted candidate. The root integrator owns this fixed route in
`publish-hf.yml`; there is no second uploader, scheduler or output-triggered
scientific analysis.

The card preserves the historical 29-accession catalogue and adds the separately
received **35-accession** snapshot: 3,605 memberships, 3,538 distinct assay
accessions, 5,535 file records and 138 requests, with no failed accessions.
These are source catalogue counts, not independent people or cohorts. The
Viewer remains disabled and the card retains mixed, source-specific rights.

### Croissant and BioCroissant

The new projection validates with **mlcroissant 1.1.1** against Croissant 1.1.
The actual consumer reads all **30 inline release metadata records**, and every
value matches the deterministic projection. Missing and extra columns are
rejected. Eight fixed field identifiers are unique. Identical duplicate RDF
identifiers normalise to the same node; an initial expectation that the upstream
parser would reject them was corrected and retained in the attempt record.

Two preparation failures are preserved: the first lacked the JSON-LD `@json`
context for inline records; the second used unqualified column
keys. The repaired candidate uses the upstream full context
and exact field identifiers. It retains
two warnings: a publication date and a release version have not been claimed
before publication. The actual Hub revision is recorded as the identifier.
No raw archive, assay or clinical-data loader is introduced.

At inspected BioCroissant commit
`96ea8442268eee08a35e28e5736a8c418fc5e70a`, both the [schema][bio-schema] and
[validator][bio-validator] explicitly remain skeletons. There is no implemented
upstream extension to qualify. Croissant acceptance therefore does not imply
BioCroissant conformance. An external F-UJI assessment is optional and has not
been submitted; durable identifiers and external service acceptance remain
separate from this local format qualification.

## Provider scan coverage and model boundaries

Actual provider metadata covers **209 unique current registered
payload paths**: **201 antivirus-safe**, **8 unscanned**, and **0
unknown**. Seven unscanned files are at least 2 GB; one smaller
GSE269416 processed matrix is also unscanned. The [scan record][scan-record]
preserves the exact paths,
sizes, provider results, query times and narrower follow-ups that
resolved omitted metadata. Nothing converted an unscanned status into a pass.

[Hub documentation][malware] limits its advertised antivirus coverage to files
smaller than 2 GB. Existing selected-assay TAR/IDAT inspection supplies source
hash, path, member and decompression checks for its stated scope; it is not a
whole-collection antivirus scan. Eight unscanned originals remain a
real coverage gap requiring an appropriately bounded scanning
environment before any claim of whole-collection malware clearance.

Five existing asset-verifier tests actually pass, covering changed, missing,
extra and symlinked assets and changed prompt/runtime/generation inputs. The
production code verifies identities and scores offline responses; it does not
load a model. These tests cannot qualify safetensors parsing, arbitrary
deserialisation, inference, calibration or clinical safety. A future model
consumer requires its own admitted loader and exact lineage.

## Contribution checks and review boundary

Seven focused metadata tests pass, including malformed or incomplete receiving
evidence, source and object drift, private-field minimisation and preservation
of existing output directories. Ruff and strict Pyright pass. Actual coverage
is 45/46 statements and 11/12 branches, with the command-line entry guard the
remaining uncovered line. The canonical integrated Strict/native-hook, privacy,
dependency and provider checks still apply.

The author is an actual separate agent context for the review of PR #207's
software metadata. That same context authored this A08 projection and cannot
independently accept its own implementation. The root integrator must receive a
separate review, exact candidate checks, publication and immutable read-back.
No independent human review, scientific approval or external certification is
claimed.

[pyopensci]:
  https://www.pyopensci.org/software-peer-review/about/package-scope.html
[bio-schema]:
  https://github.com/mlcommons/BioCroissant/blob/96ea8442268eee08a35e28e5736a8c418fc5e70a/schema/README.md
[bio-validator]:
  https://github.com/mlcommons/BioCroissant/blob/96ea8442268eee08a35e28e5736a8c418fc5e70a/src/biocroissant/validation/README.md
[malware]:
  https://huggingface.co/docs/hub/security-malware
[scan-record]: fair-hub-provider-scan-coverage.json
