# Independent V02 and V01 source review

**Decision: pass for bounded source-qualification receiving. No blocking findings.**

This review was performed by the `source_opportunities` agent, which did not
author the V01 or V02 candidates. The same agent authored the separate T06
candidate; this review explicitly excludes T06. The exact eight reviewed file
identities and command receipts are recorded in
[`v02-v01-independent.json`](v02-v01-independent.json). Any subsequent change to
those files requires proportionate follow-up review.

## V02: actual replay and independent source checks

I ran `python -m unittest -v test_qualify.py` in the V02 candidate directory.
All three tests passed, covering one positive case and four rejection cases.
I also ran the candidate receiver against the actual five pinned source
objects, totalling 211,267 bytes. Its complete JSON output equals the committed
candidate projection, including the output SHA-256.

I separately parsed the GenBank originals with a line-state parser that did not
import the candidate parser. Historical and current PV987723, PV987728 and
PV987729 records retain lengths of 1,021, 1,568 and 2,083 bases, respectively;
each historical/current pair has a changed sequence digest. The current
records match the earlier received snapshot. My initial alternative parser
failed because it treated the standard trailing whitespace after `ORIGIN` as
significant; stripping that whitespace corrected the reviewer parser. No
candidate edit was needed. This failed reviewer attempt is retained in the
machine-readable receipt.

The exact article XML reports chromosome 8 as 702 bases in Table 1 and a
16,608-base table total. Neither inspected accession version resolves the
702-versus-2,083 discrepancy. These are source-version checks, not an adjudication
of biological correctness or evidence of additional animals. The candidate
also preserves the existing voucher and collection-date disagreement.

The corrected PRIDE response is byte-identical to the earlier received
inventory: 30 RAW, 30 SEARCH and one FASTA entry. Inventory categories do not
establish a usable abundance table. The recorded publisher and guessed-CDN
failures support only endpoint-specific access outcomes. The candidate
correctly retains its quantitative-source hold.

While reading the article XML, I identified the declared supplemental file
`TMDN_A_2657115_SM6146.docx` (246,379 bytes; provider MD5
`11d6865e250efff13aca2e83c388ed58`). It was not downloaded or inspected as part
of the original five-source review. Its subsequent bounded inspection is
recorded in the addendum below.

## V01: direct inspection of the official original

I verified the 3,844,522-byte, 56-page official report PDF against its SHA-256
and extracted pages directly with `pypdf`, independently of the supplied text
extract. PDF pages 3, 15, 52 and 54 support the candidate's account of rights,
record grain, reported curation and the historical workbook reference.

The report describes 1,268 public records. A record represents one sting case
or one or more collected or photographed specimens; its numeric record ID is
not a unique-person ID. The locality/date/time/age/gender crosscheck and
conservative treatment of potential duplicates are the report authors'
procedures. They are not an independently rerun duplicate audit. Neither that
description nor the historical workbook filename supplies a release crosswalk
from the 1,268 reported records to the exact 265- or 1,081-record extracts
previously received. The candidate preserves all of these limits and the
distinction between the public extract and restricted unpublished holdings.

## Scope of acceptance

This is an independent local source review. It does not certify the installed
native hook, hosted CI, protected merge, receiving main or publication. It
admits no biological effect, inferred participant linkage, functional
annotation result or new N1 analysis. No previous source receipt or frozen
analysis is revised by this review.

## Supplemental follow-through addendum

After completing the review above, I received the DOCX through the official
versioned PMC OA manifest. HTTP 200, the 246,379-byte size and the provider MD5
all agree. Its SHA-256 is
`a288d507348252dbe910855350bf594e5dd56b0284578f7c67979db8c1b4f5d9`.
The exact two new source identities and findings are included in the JSON
receipt. The eight earlier reviewed candidate files remain unchanged.

Static inspection found front matter and Figure S1 only: one embedded image
containing eight coverage-depth panels, no table or raw depth arrays, and no
exact reference-version or specimen-provenance crosswalk. In the original
image, the chromosome 8 panel has position ticks at 100, 200 and 300 bp and a
trace extending slightly beyond 300. That displayed span does not establish a
full chromosome length and does not reconcile the article's 702 bases with the
2,083-base GenBank record. The source hold remains appropriate. No biological
or functional analysis was performed.

The manifest reports CC BY-NC and the article points to CC BY-NC 4.0. No separate
supplement reuse clarification was found. This addendum preserves metadata and
source links only; it does not propose redistribution of the original DOCX or
extracted image. The original and inspection extracts remain outside the
repository in source staging.

## Final formatting review

I independently compared the integrated V02 README with the originally
reviewed file and read the complete formatted text. Eight requirement-table
rows became wrapped paragraphs. The accession table retains all three pairs
of lengths, while its observations moved into the following paragraph. All
facts, consequences and source/receiving limits are preserved; no new source
search or analysis was performed for this check. The accepted README SHA-256
is `9073eab0b61ffdafedaf21898e8eb97bd1cc71cdbb8db478f860a517b0034f4e`.
The previous identity and this follow-up decision remain in the JSON receipt.
