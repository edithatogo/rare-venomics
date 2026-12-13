# T06 reference provenance and rights reconciliation — 14 December 2026

For issue #117, this reading of the public receipts at `cac228d` supersedes
broader interpretations of the 6 December plan and PR #253. It does not change
those receipts. **All 23 planned rows have a disposition.** That
does not mean every source was acquired or cleared for redistribution. This
review used existing receipts, not fresh queries to data providers.

## Crosswalk

A and B are the numbered rows in the [resource plan][plan]. Names in code
match the 18 distinct `resource` values in the [PR #253 matrix][matrix].
A1–A3 share one entry; A2 also refers to A5. A6 splits into two. A10 and
A11 have no dedicated entry. B9 and B12 repeat A resources. That gives eight
distinct entries from A and ten more from B. A mapping identifies the relevant
resource, not coverage of all its products. Unqueried means unqueried in
PR #253, not absent from all prior work. The [earlier source review][prior]
records the basis for the planning-stage terms below.

### A. Clinical references

- A1 — `ClinPGx/PharmGKB`: one variant annotation ZIP received, not the
  entire curated collection. Legacy identifiers do not create another source.
- A2 — `ClinPGx/PharmGKB` portal, `CPIC` for the 15 selected workbooks.
  No blanket clearance for other tables or supporting materials.
- A3 — `ClinPGx/PharmGKB`: the ZIP came through the official download page,
  not the beta API. No live ClinPGx API check in PR #253. Other archives and
  API uses need their own version, terms and access checks.
- A4 — `PharmCAT`: MPL-2.0 covers software, not external bundled data.
  Defer use until a distinct consumer and data terms are established.
- A5 — `CPIC`: two preserved releases and two later API samples, distinguished
  below. Neither establishes full database receipt.
- A6 — `PharmDOG` and `GSI`: manual presentation references only, not data
  feeds or automation permissions.
- A7 — `PharmVar`: the secondary CC BY-SA 4.0 report does not verify exact
  download terms or completeness. Check provider terms and edition before
  reuse; the beta API separately requires a key.
- A8 — `regulatory/guideline sources`: review DPWG and FDA products separately;
  portal inclusion does not establish redistribution rights for either.
- A9 — `ClinGen/ClinVar`: defer to shared T01/T06 ownership. Retain ClinVar
  attribution and submitter/third-party caveats; verify each source's notices
  and release separately.
- A10 — CIViC (no matrix entry): conditional interoperability reference only.
  No current consumer, access or rights determination; no acquisition needed.
- A11 — ClinPGx education and focus views (no matrix entry): reporting aids,
  not independent evidence or a licence to reproduce educational material.

### B. Shared and additional references

- B1 — `CTD`: direct terms unverified; hold acquisition and redistribution.
- B2 — `T3DB`: the cited downloads page requires explicit permission for
  commercial reuse or redistribution. No permission inferred for other uses.
- B3 — `Tox-Prot`: dated UniProtKB metadata only. Release and licence not
  established by the response; retain V02 ownership.
- B4 — `VenomZone`: overlapping index for B3, not independent evidence or
  additional reuse permission.
- B5 — `ConoServer`: availability and redistribution terms unverified.
- B6 — `ArachnoServer`: availability and redistribution terms unverified.
- B7 — `VenomsBase`: literature reference only; no deployed service verified.
- B8 — `IUPHAR/GtoPdb`: publisher-reported ODbL for the database and CC BY-SA
  4.0 for contents. The access responses below are not a licence check.
- B9 — `ClinGen/ClinVar`: ClinVar repeats A9; no second acquisition.
- B10 — `gnomAD`: T01/T06 aggregate reference only; defer until exact edition,
  terms and consumer are known.
- B11 — `Open TG-GATEs`: October 2026 outage reported by a registry, not a
  current availability check. Archive identity, access and terms unverified.
- B12 — `PharmCAT`, `ClinPGx/PharmGKB` and `PharmVar`: reuse A4, A1–A3 and A7
  respectively, including all restrictions.

## What was received

**ClinPGx.** The [10 December receipt][zip] and [12 December independent
review][review] agree on seven members and the 4,332,334-byte ZIP, SHA-256
`26d19d72d9c2542bed65c92a3773f08e4cd28b46aa30fcb8397d8b935a4d55fa`.
The URL is mutable. The direct 403 did not prevent the documented browser
transfer. The matrix's registry-only wording describes PR #253's evidence,
not a missing intake. Independent structural review is complete for this ZIP;
the original remains private.

The [terms receipt][terms] records CC BY-SA 4.0, attribution, change notices,
share-alike and the web policy's research-purpose/no-commercial-sale wording.
The bundled `LICENSE.txt` also requires prior recipient agreement for
redistributed changed/reused products, proof available to ClinPGx and no sale.
Do not resolve those differences from the licence label alone. Hold release
pending independent review of compatibility, attribution and the distribution
mechanism. Related Projects are excluded from the web agreement. Neither
CPIC terms nor the CC BY-NC 4.0 licence recorded for [PGxCorpus][review]
applies to this ZIP.

**CPIC.** The [publication record][publication] identifies two separate
releases. `f0b716ea13225c37622028a948359acaba2f9bfc` is the two CC0
history/licence files and notice, not the workbook edition.
`8b5a7171c01bce155bcdcdfb62f2c034dd55fd6e` covers the 15 originals with
report date 2026-10-26. Their [CC0-1.0 determination][notice] rests on
CPIC-specific terms, not the history files. Retain attribution, source,
report and retrieval dates; exclude unresolved record `1405723`. The
[combined readback][terms] at `53d72b8aff5ebf4cb7a3e1b278d4120f304e56a8`
verified both manifests, not a third acquisition or clinical validation.

## What PR #253 observed

The [request log][requests] binds eight requests to four distinct response
bodies by date, URL, byte count and SHA-256. It documents three HTTP 200
responses and five HTTP 401 responses, not 18 live source checks.

- CPIC returned ten selected records and a separate sample of 20 guidelines.
  The first request explicitly selected `clinpgxid`, `lookupmethod` and
  `version`. It did not request `pharmgkbid` or `cpicstatus`; the response
  cannot prove their removal or replacement. A migration claim needs separate
  versioned schema evidence.
- UniProtKB returned five metadata records. A response digest identifies the
  observed body, not an upstream release or independently verified terms.
- The five GtoPdb requests returned the same missing-key message. That shows
  an access condition on those requests, not a service outage or a grant of
  access to any content.

A selected use still needs exact source identity, applicable access and reuse
terms, provenance and overlap checks and separate scientific admission.
A deferred or unavailable source is not a prerequisite for unrelated work.

[plan]: ../../../conductor/tracks/t06-toxin/reference-resources.md
[matrix]: ../t06-clinpgx-portfolio-2026-12-13/portfolio-audit.json
[requests]: ../t06-clinpgx-portfolio-2026-12-13/provenance.json
[prior]: ../t06-hf-reuse-2026-12-06.md
[zip]: ../t06-clinpgx-variant-source-receiving-2026-12-10.md
[terms]: ../t06-clinpgx-variant-source-receiving-2026-12-10.json
[review]: ../scientific-use-2026-12-12/receiving.json
[publication]: ../acquisition-admission-2026-12-08/README.md
[notice]: ../../releases/2026-12-08-cpic-diplotypes/NOTICE.md
