# Independent Bothrops source and protocol review

Reviewed 12 December 2026 on base
`51d9249943a6aa2b147dfb59b64cbffe029e3177`. Exact candidate and original-source
identities are recorded in [the JSON receipt](bothrops-independent.json).
This was an actual separate reviewer agent context: one reviewer covering
R02, R04, R05 and R06, independent of the Bothrops author.

## Decision

**Accept the recovered source export and its qualified source-unit mapping.**
The three original publisher workbooks establish a complete, source-reported
quantitative table. They resolve the previous missing-export condition.
Acceptance retains the unresolved processing and caption conflicts below.

The proposed finite-table N1 is suitable as a **prospective local
reproducibility benchmark**. It is not frozen or executed. This review does
not admit biological effects, population comparisons, clinical linkage or
public mirroring of the full workbooks or adapted profiles. The current
package completes its source-only scope without composition calculations.

## Independent evidence

The reviewer read the actual article PDF and the three original workbooks,
then used a separately written openpyxl reader and exact numeric XML audit.
The reader does not import the author's qualifier or repository reader.
Sequence fields and the measurement matrix were not exported.

| Check | Independently observed |
| --- | --- |
| Table 1 to Table 2 axis | All 152 features match in order |
| Table 2 groups | All 16 source groups retained |
| Measurements | Four blocks, each with five labelled columns |
| Numeric cells | All 3,040 present, finite and nonnegative |
| Exclusive values | 633 integers and 127 fractional halves |
| Table 3 | 94 feature sheets and 30,608 peptide rows |
| Technical labels | Ten Rep03/Rep04 labels |
| Name reconciliation | 64 literal matches and 30 provisional aliases |
| Missing positive feature | `BATXSVSP15` after provisional matching |
| Probability flags | 25 cells at or below 0.99 |

The full source value-axis digest agrees with the author receipt:
`5b56fc77a4b7d57328d93d69f3aa8d1245698d5b82ca5a85cf8840e03f23deb7`.
The independent reader established that all ten protein columns have a
positive denominator without calculating composition profiles or effects.

The actual repository qualifier was replayed with Python 3.15.2. It exited
zero and reproduced `source-qc.json` byte for byte:
`b673061c25bc48a45d01439fe0b13eccd54ca3141c4c28a5cb2b92d0a319192b`.
Three entirely invented ZIP fixtures had the same byte sizes as the expected
workbooks; each was rejected by the exact source SHA check. Original input
hashes remained unchanged. These fixtures contained no copied source values.

## Units and processing limits

The [2018 article](https://doi.org/10.1016/j.jprot.2018.03.032), sections
2.1–2.4, reports five adult female animals from two sites. It describes
replicate venom preparations and triplicate measurements of each digest.
It does **not** establish exactly two preparations. Rep03/Rep04 are technical
labels, and no separate preparation-to-injection log was received.

The article explicitly combines left and right gland counts into five RNA
profiles. That source statement does not establish how the protein spectra
were combined. The five Table 2 columns can be mapped to the source-specific
animal namespace; technical records do not create additional animals or
prove biological independence.

The 127 fractional exclusive values are retained exactly. Their presence
does not identify an averaging rule. The normalized-total measurement also
has an unresolved normalization formula. Doubling fractions, counting peptide
rows, or fitting a plausible aggregation would invent unsupported provenance.
These values are not absolute concentrations or measures of potency.

The Table 3 caption describes pooling, four habitats and 86 isoforms. Its
94 feature sheets and individual-coded labels conflict with that description
and the five-animal, two-site article. The caption also specifies representative
spectra; those rows cannot serve as a complete abundance reconstruction.
A caption carried over from an earlier pooled study is plausible, but the
received evidence does not establish that explanation.

The 30 name aliases are provisional namespace reconciliation. They do not
prove molecular identity. The missing positive feature and 25 probability
flags remain source discrepancies. This is not a new FDR estimate or a reason
to remove Table 2 features selectively.

An independent comparison also reproduced the repository inventory result:
61 PRIDE files versus 62 exchange files differs only by `checksum.txt`.
The later PatternLab/Comet representation remains distinct from the 2018
article's processing and accepted table.

## Prospective N0 and N1 assessment

The draft has a defensible finite estimand: arithmetic conditional on the
exact source values and labels. It fixes all 152 features, all 16 source
groups, all five columns and both separately labelled protein measurements.
Each feature contributes once; the three source SVMP classes do not also
contribute through an extra combined denominator row. Zeros and fractional
values remain, and missing future values would require requalification.

No tests, biological confidence intervals, resampling or population effects
are proposed. The unknown upstream aggregation cannot be replaced by invented
replicates or estimated from these five columns. A later benchmark could
verify the complete representation and arithmetic without resolving that
upstream uncertainty.

The closest analysis is the source paper's Figure 5 and Table 2. The useful
increment is exact input recovery, complete-feature retention and reproducible
source-to-profile arithmetic. It is not novel biology or independent
replication. The literature receipt is targeted and explicitly limited;
the proposed refresh remains necessary before a later N1 acceptance.

The current root scope is source-only. Suitability of the draft does not
freeze N1, execute the benchmark or authorize a public result artifact.

## Rights and disclosure

The official originals are [Table 1][table1], [Table 2][table2] and
[Table 3][table3]. The [publisher reuse policy][reuse], including footnote 3,
supports bounded noncommercial mining of lawfully accessed material while
restricting sharing of adaptations. Its [research-data FAQ][data-policy]
excludes article text and article-included data/material from the general
research-data policy. A separate repository license is not transferred to
these publisher supplements.

The original workbooks, article copies and any complete adapted profiles
therefore remain outside Git/Hub. The public review contains source identities
and aggregate QC. A future public result artifact needs its own content and
rights decision. This review assumes no subscriber/API entitlement or author
permission beyond the inspected public-access context.

## Repairs, dissent and limitations

The initial qualification wording called the ten Table 3 labels preparations.
The reviewer requested technical labels; the author made that repair. The
final receipt now agrees with the detailed unit limits.

The final qualifier is
`243133f0353607e911697406a2f5e62f5903dcccb7e67b82953796a18c16a28e`.
Its AST is identical to the retained pre-format version. The proposal changes
only its code pin and explicit formatting lineage. The final proposed N1 is
`f26bb1a6d8e884e1efd1de865dc16049411d8f2d5273278abb24dbde7ea7c3d9`.

One initial reviewer comparison failed because it had allowed the changed
code pin but not the newly recorded formatting-lineage object. The exact
metadata difference was inspected and the comparator corrected narrowly;
the successful rerun and initial failure are retained. The source replay and
all three invented controls had already passed before that reviewer check.
This was not a failed author source or scientific gate.

The independent openpyxl read warned about an unsupported extension. It was
read-only and saved no workbook; every numeric cell was separately checked
against serialized XML. Production replay used the pinned Python runtime.

The strongest alternative remains that Table 2 is internally coherent while
the specimen or aggregation history is incomplete or partly conflated with
another analysis. Exact source replay cannot disprove that explanation.
It limits biological claims, not acceptance of the recovered publisher bytes.

The Bothrops and historical clinical sections of the clarification draft were
also checked read-only. They ask for the remaining aggregation, provenance,
native-workbook and source/event/person evidence without asserting unverified
relationships. No factual repair was required. The drafts remain unsent.
No new individual day/time fields were parsed for that check.

No raw-spectrum conversion, sequence analysis, new FDR calculation, composition
profile, clinical join or biological effect was performed. Integrated native
and hosted verification remain the integrator's responsibility.

[table1]: https://ars.els-cdn.com/content/image/1-s2.0-S1874391918301398-mmc5.xlsx
[table2]: https://ars.els-cdn.com/content/image/1-s2.0-S1874391918301398-mmc6.xlsx
[table3]: https://ars.els-cdn.com/content/image/1-s2.0-S1874391918301398-mmc7.xlsx
[reuse]: https://www.elsevier.com/about/policies-and-standards/open-access-licenses
[data-policy]: https://www.elsevier.com/about/policies-and-standards/research-data/faq
