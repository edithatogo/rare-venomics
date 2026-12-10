# V01 — expanded eAtlas source bytes received (10 December 2026)

**Decision:** the expanded 20181130 archive is available and its saved bytes
passed independent integrity checks. The [machine-readable
receipt](v01-eatlas-acquired-source-2026-12-10.json) records the exact original,
selected member hashes and observed source metadata. This replaces a current
claim that no expanded ZIP/CSV bytes exist. It does not recover the original
265-record release or admit a clinical analysis.

## Actual receiving

One separately scoped agent, `/root/source_reconciliation`, inspected the
previously acquired original restored from the owner's retained files. No new
custodian download, successful HTTP request or current source-page verification
is claimed. Python 3.12.16 standard-library byte/hash, ZIP, header and source
metadata checks were used; no new dependency or source parser was added.

| Observed object/check | Result |
| --- | --- |
| Original expanded ZIP | 1,391,675 bytes; SHA-256 `0e6964eebcf4afe5296ddf1afdff60a7ea314d11065a71a3f51f40a34b469515` |
| ZIP integrity | 17 unique members: 16 files and one directory; all CRC checks pass |
| Expanded CSV | 523,416 bytes; SHA-256 `df52a028be50de80035cfceda427716b56c0ffaaeb4caa65606a77b44af7f61d` |
| Actual CSV header | 51 fields; `LOCATION_ACCURACY` and `NAUSEA_VOMITING` observed |
| DBF header | Declares 1,081 records; no DBF record values inspected |
| Clinical CSV rows | No data-row profile, narrative inspection or independently counted events/people |

The archive's `metadata.txt` first line identifies the [expanded source
record](https://eatlas.org.au/data/uuid/16904861-53e6-4123-a7bb-781f2429629f).
Its source description includes mixed sting events and specimens. The DBF
header's record declaration is a file-structure observation, not a CSV row-count
receipt or an independent clinical denominator.

The [30 November original dictionary
receipt](v01-eatlas-original-dictionary-2026-11-30.json) remains unchanged.
Its 46 documented fields belong to the original-source metadata; the observed
51-field expanded header does not prove field equivalence, a semantic rename,
or recovery of the original 265-record bytes. The two releases and downstream
projections must not be counted as independent cohorts.

## Encoding requires qualification

Strict UTF-8 decoding fails at zero-based byte 2226 in the CSV and byte 182 in
`metadata.txt`, in each case on `0x96`. These failures were reproduced and
retained. The CSV header itself is ASCII. The accompanying shapefile `.cpg`
says `UTF-8`; that declaration does not establish the CSV encoding.

A CP1252-compatible decode was used only to inspect public source metadata.
It is not an accepted CSV decoding rule. Preserve the original bytes and qualify
the source-specific CSV encoding before its clinical consumer. No replacement
characters, row conversion or narrative interpretation were used to turn these
failures into an apparent pass.

## Source terms and retained boundaries

The exact source-report DOCX is 149,145 bytes, SHA-256
`e043d15303c1fbab3bae62a43eb07e000c6c569913936a64462c0adf119ce273`.
The JSON binds its archive member and source spans. Paragraph numbering below
is zero-based `w:p` order in `word/document.xml`, including empty paragraphs.

- Paragraph 356 supplies the Creative Commons Attribution 3.0 Australia
  declaration, contingent on stated restrictions.
- Paragraphs 383–384 distinguish the supplied open extract from other records
  in the underlying database with publication restrictions.
- Paragraphs 402–405 require the supplied acknowledgement of the original
  Irukandji Sting Database contributors and CSIRO, its stated no-warranty and
  direct-marketing/privacy conditions, and inclusion of the supplied metadata.

These are observed source-supplied terms. The full acknowledgement remains in
the identified source; this summary does not replace it or extend it to the
unreleased database, original release or separate OBIS representation. This
receipt selects no whole-archive public Hugging Face release and contains no
clinical record values, row identifiers, precise event locations or narratives.

## Findings and next action

**E01/E02:** byte integrity and the expanded header are received. **E03:** the
CSV encoding is unqualified. **E04:** original-version recovery, independent
units and clinical QC remain unestablished. **E05:** the source declaration and
its conditions are recorded without a new publication or admission decision.
The receiving agent challenged the original-version, UTF-8 and independent-event
claims and retained their limits; no separate adversarial panel is asserted.

The active V01 owner can reconcile stale source-availability text against this
receipt without repeating acquisition. Original-version identity, clinical
record reconciliation, the applicable private execution route, method
qualification and N1 remain with their existing owners. The current-use
institutional determination is unchanged; no new blanket permission request is
introduced. Candidate review, installed native-hook replay, required checks and
receiving-main evidence remain separate from these source-byte observations.
