# Independent publisher and source-release review

Date: 12 December 2026, Australia/Brisbane.

**Decision:** accept the exact three-source allowlist extension, repaired
regression fixtures, two reviewed Git-identity findings, and bounded original
source selection. Candidate integration and publication still require their
actual native, hosted and receiving evidence. Scientific admission is outside
this review.

This is an actual separate reviewer context, `verification_setup`, combining
proportional R05 bioinformatics and R06 reproducibility-governance checks. The
reviewer did not author the production code, tests, registry, manifest or Notice.
One reviewer performing two roles is not two independent reviewers. The
[structured review](publisher-independent.json) contains exact source hashes,
commands, original identities, findings and retained evidence hashes.

## Candidate binding

The working candidate is based on main `8a157bacaa2b7a7f04728c8a6f11e9524f45c644`.
It is bound by exact file hashes, not a claimed final commit.

Publisher SHA256:

```text
de9deceeaa26ad93d324f4f799741f376ddf6f34ba997d8c9483bdd416bc68d1
```

Final reviewed manifest SHA256:

```text
7afcf4e51ff4f2591a49dcb07b459298752ddef82379b7586b33149c58818f16
```

The earlier manifest was rechecked after one metadata projection omitted
unnecessary copied provider README prose. The reviewer compared the original
source receipt directly: only provider bodies, previews and README text are
omitted; all retained observations and statuses are unchanged. The projection
records its original receipt hash and purpose. All 25 current manifest objects
were then verified again.

## PUB-01: exact source and transport boundary

The publisher prepends exactly the official PMC objects for MOESM1, MOESM2 and
MOESM4. All previous URLs remain in their original order. After normalizing that
single tuple assignment, the complete publisher AST equals the baseline AST.
The pipeline executable is byte-identical to baseline. Operational verification
changes only the current publisher hash; its historical baseline pin remains.

The reviewer challenged HTTP, query and fragment additions, user information,
ports, hosts, source versions, encoded characters, path variations, suffixes
and case changes. All 46 mutants and the unselected peer-review source were
rejected. Independent checks also rejected incorrect SHA256, size, provider MD5
and Git identities. The valid Git identity matched `git hash-object`.

The only pipeline configuration change registers this exact source release
with an empty consumer list. It adds no scientific analysis or new publisher.

## SAST-01 and SAST-02: actual scanner evidence

The reviewer received the official OpenGrep 1.33.1 binary and verified its exact
central SHA256 pin. The central workflow is pinned at
`fa7e62a63b4b703fd98df248b8c226c163ec709c`. Synthetic unsafe and safe controls
returned the expected exits. The actual primary command was:

```sh
opengrep scan --json --strict --error --config p/python \
  --severity WARNING --severity ERROR tools/hf-release
```

The current scan returned exit 1, exactly two SHA1 warnings, no analysis errors
and exactly the two expected production Python files. Publisher and pipeline
hashes were stable through execution. This is not a raw clean-scan claim.

A separate actual baseline scan reproduced both old registry fingerprints.
Every field of each baseline/current finding is identical except its start/end
position: three added lines and 283 bytes shift the unchanged expressions.
The current full-object finding fingerprints are:

```text
df06b0c83f905d05b5c6e3dd406530b8a4cd51a094c49f563d49af902b11c613
431d26f14cbf03b26e08e897c8956e1261aa35de6c8cbcc4fa7796fad9e2cff2
```

Both calls create the format-required Git blob SHA1 identity with
`usedforsecurity=False`; complete SHA256 remains independently mandatory.
Replacing these compatibility identities with SHA256 would break the format.
The specific cryptographic-security interpretation is therefore not applicable
for these exact findings. No other SHA1 use is approved by this conclusion.

The engine and central workflow are immutable pins. The central `p/python`
registry profile is live configuration, not a separately immutable rule bundle.
No engine, rule, severity or threshold was changed for this review. The registry
must use the exact observed identities and a real anchored PR/issue review URL;
a branch-file URL does not satisfy the central contract.

The pinned Qodana supplement also completed: 68 rules, seven of seven tracked
Python files, six advisories and no analysis errors. These are provider/Git
compatibility hashes, their test fixtures, and a mocked temporary path with no
filesystem write. Its qualified wildcard transformation is recorded exactly.
These advisory results do not substitute for the primary reviewed-finding gate.

## REG-01: retained failure and actual correction

The initial 124-test run failed twice. Negative cases indexed the first three
source-list entries; the prepend turned two string replacements into unchanged
allowed URLs. The author changed those cases to explicit literals.

Independent AST evaluation confirmed that all five intended negative URLs are
exactly the original baseline cases. The corrected full suite passed all 124
tests. The new supplement test separately rejects neighboring sources. Both
the failed and corrected logs are retained and hash-bound in the JSON review.

## SRC-01: original bytes, disclosure and selection

The final manifest declares 25 objects: three original supplements totaling
23,202,946 bytes and 22 metadata files totaling 193,257 bytes. Every source,
metadata size and SHA256 matched. The three provider MD5 values also matched.
The ignored source cache equals the separately acquired original byte streams;
these originals are not tracked in Git.

The Source Data workbook has 12 visible worksheets and 37 ZIP members. CRC
validation passed. There are no formula cells or macro, external-link,
embedding or connection members. These structural checks do not anonymise the
published individual measurements or prove scientific validity.

The reviewer inspected the original article licence in the PMC XML. It states
CC BY 4.0 with third-party credit-line qualifications. The unchanged Notice
preserves those conditions, original attribution and the BioRender credits
`g57p989` and `x44j225`. Official [BioRender attribution guidance][biorender]
supports sharing whole published CC BY figures with retained attribution;
[reader permissions][reader] do not grant separate icon extraction rights.
Individual figure permission landing pages could not be retrieved, so this
review does not claim independently inspected licences from those pages.

The Source Data workbook remains an original public person-level research
source. It is not described as newly anonymised aggregate data. No new identity
mapping, participant-sex join or person-labelled response derivative is
selected. MOESM3 transparent peer review remains source-linked. Restricted raw
CyTOF FCS is unselected; public supplement rights do not authorize its access.

All selected metadata files were checked for exact bytes. Detailed V01, V02
and T06 source claims retain their separate independent reviews and holds.
Native privacy verification remains a distinct gate.

## PROV-01 and GATE-01: execution boundaries

The reviewer ran the actual publisher preparation with the received cache,
`fetch_sources=False` and `source_revision=None`. It returned 27 payloads:
25 declared objects plus manifest and generated provenance. No upload occurred.
The Notice and dataset card are in the same release, no replacement permission
is selected, and the review is excluded from its own manifest dependency.

The unchanged publisher retains the legacy `rare-omics-atlas` source label.
The manifest separately records `rare-venomics` as the qualification source.
A null-revision local dry run is not an immutable publication receipt or a
validation of a legacy source URL. Actual trusted-main revision and receiving
readback remain necessary.

This review does not claim a final candidate native-hook commit, staged central
health pass, hosted gate pass, protected merge or new immutable publication.
Those mandatory conditions remain held until their actual evidence exists.
The review accepts this exact bounded change and selection, not delivery in
advance of its gates.

## Adversarial conclusion and claim impact

The strongest competing explanation was that a small apparent source change
could conceal wider URL admission, stale scanner evidence, weakened integrity
or a new identifiable derivative. Exact AST comparison, real baseline/current
scans, malformed URL/checksum challenges, original-byte checks and explicit
selection/Notice review disconfirm that explanation for the reviewed candidate.
They also exposed and repaired the negative-fixture defect rather than
concealing it.

R01-R04 clinical, assay and statistical admission are not evaluated here. There
is no new response fit, independent replication or treatment-effect conclusion.
The integrator may bind these exact findings to the real review reference and
continue through the existing required gates. Material changes require the
affected checks again; no broader source permission or gate waiver follows.

[biorender]: https://help.biorender.com/hc/en-gb/articles/29469723801117-Attributing-CC-BY-licensed-BioRender-figures
[reader]: https://help.biorender.com/hc/en-gb/articles/21283116932765-CC-BY-publishing-and-reader-permissions
