# Independent finite source-spelling review

**Decision: accepted for the exact finite identifier configuration.** No
blocking finding remains. The original source bytes are unchanged, all scoped
identifiers are literal native tokens, and independent positive and negative
controls confirm the intended limits.

Exact file identities and results are in [the review
JSON](spelling-independent.json). The author's [source-literal
receipt](../spelling-literals.json) retains each type/ordinal, source location
and identifier hash. The new review avoids copying provider spelling literals
into another file.

## Configuration and source evidence

The complete previous configuration remains an unchanged byte prefix. The
addition uses eleven native file types with eleven exact basenames and 178
identifier mappings, representing 165 distinct literal strings. It adds no
global words, global identifiers, regular expressions, file exclusions or
settings that disable checks. Every mapping preserves the complete native token,
including its case and numeric suffix where present.

| Source role | Files | Mappings | Occurrences |
| --- | ---: | ---: | ---: |
| Study group labels | 1 | 1 | 9 |
| Platform annotation symbols | 4 | 159 | 184 |
| Original article XML | 4 | 10 | 24 |
| Nonhuman sequence annotation | 1 | 7 | 14 |
| Provider query translation | 1 | 1 | 1 |
| Total | 11 | 178 | 232 |

The current tracked inventory contains exactly those eleven basename matches.
All eleven complete source files are byte-identical to receiving main
`8a157bacaa2b7a7f04728c8a6f11e9524f45c644`. The reviewer independently checked
each identifier's lexical ordinal and hash, ran the pinned native identifier
parser, reconciled every occurrence count and verified every recorded line/byte
offset against the full source token.

Actual spelling replay under the unchanged base configuration returns exit 2 and
232 error records. The same eleven files under the candidate configuration
return exit 0 with empty output and no error stream. The binary is independently
pinned by its size, SHA-256 and version, 1.36.2.

No mapping covers the new V01 recovery projection or a current README. Its
unnecessary raw quotation was removed separately; the historical provider/source
originals remain unchanged.

## Independent attempts to break the scope

Every mapping was tested in three temporary fixtures: its exact named file, a
different filename, and its named file with an unrelated misspelling. All 534
direct controls passed: 178 exact acceptances, 178 wrong-filename rejections and
178 unrelated-error rejections. Each negative result contained actual native
typo records, not a tool/configuration failure.

A further 356 variant comparisons tested case changes and appended-character
near misses under both the base and candidate configurations. All 149 case
variants and 140 near misses that the baseline detects remain detected after the
addition. The other 67 variants were already accepted by the baseline; they are
explicitly not counted as evidence about the new mappings.

These checks challenge the strongest alternative: a broad ignore rule,
case-insensitive shortcut, stem match or file skip that merely makes the current
report pass. The structural config diff, complete source identities, exact
current basename census and negative controls do not support that
interpretation. Temporary fixtures were deleted after the checks; no source
bytes or test oracle were rewritten.

## Decision boundary

The native mechanism scopes by exact basename and complete identifier. It does
not enforce a source hash or directory boundary. A future file reusing one of
the basenames inherits the same finite mappings and requires ordinary review;
this decision does not approve a broader exclusion. There are no additional
matching tracked files in the reviewed candidate.

This review accepts the source-literal spelling applicability and records its
own bounded actual checks. Full central health, OpenGrep, native hooks, Strict
CI and protected-main receiving have separate receipts. No earlier failure is
relabeled, and no scientific result, privacy approval or source-rights expansion
follows from this formatting decision.
