# T00 historical Markdown remediation

Date: 10 December 2026, Australia/Brisbane. This is a qualification candidate.
Whole repository health and the separate SAST gate remain failed. The change
repairs historical documentation while preserving its evidence and decisions.

## Prior merge and retained failures

[PR #185][prior-pr] merged at `b1ba6a67cafe9b7c668d32f58a2e2151c6a72e6f`
on 10 December at 04:49:04 UTC while its specialized assurance hold remained.
The actual [qualification run][prior-run] recorded 2,458 Markdown findings in
180 files and two SAST findings with no analysis errors. Its ordinary merge
does not establish acceptance of those specialized checks. This follow-on
retains the failed attempt and uses the unchanged central health implementation.

Central [registry PR #392][central-pr] is separately received at
`2609adaa8c5062d36cc1eb71d189294749e9aa18`. Independent review confirmed the
single intended registry-row change and exact receiving tree. All 18 observed
receiving checks completed without failure. The registry requests advisory FAIR
assessment; it does not claim that the assessment has run or passed.

## Table and prose preservation

The mechanical pass wraps prose, repairs table spacing, and converts overly
wide tables into numbered records with a label for every original column.
It does not shorten the recorded scientific claims or change their status.

An independent reviewer used micromark with GFM, then a separate HTML parser,
to compare all 270 original tables in the 123 affected table-bearing files.
All 260 converted tables and ten unchanged tables matched one-to-one. The
comparison preserved rendered cell text, link and image targets, header-to-cell
association, row order and multiplicity. It normalized whitespace and emphasis.
It did not use the implementer's header values, line spans or mapping digests.
The candidate hashes for all 123 files were rechecked after integration.

The [review result](independent-table-review.json) records each comparison;
[the exact reviewer source](independent-table-review.py) is retained unchanged.
Its original input was an independent micromark rendering of the baseline and
candidate files. That temporary HTML rendering is reproducible from the named
Git source and is not duplicated here. A previous reconstruction approach
reported one false negative around an inline-code header; the final independent
algorithm matched that table without changing its data.

The [editorial changes](editorial-edits.json) separately identify seven long
headings split into a heading and their retained qualifier, explicit links,
a corrected heading level, and a literal placeholder displayed as code.
No tracked references to the replaced long heading anchors were found.
Existing source and destination text is retained for review.

## Command examples and literal queries

[Code contracts](code-contracts.json) cover 41 changed blocks or extractions
across 25 files. Python examples preserve their ASTs and the TOML example
preserves its decoded value. Shell examples preserve lexical words after
joining continuations and canonicalizing Python heredocs by AST. Each changed
shell example passed `bash -n` both before and after. These checks establish
formatting preservation; they do not execute the scientific examples.

The 20 long N0 search queries were extracted to a linked plain-text file,
without reflow. Its original query bytes, order and final LF are retained at
SHA-256 `61cc9e5b4102cc640eda5d6a9c1d3ba671dde4029c430d78b3f2cb363dcd6ad6`.
No new literature search or revised search result is claimed.

## Published notices and scope

The existing exact immutable-Markdown declaration gains only the published
Wave 5 and Wave 6 notices. Their unchanged bytes are bound by their existing
manifests and observed immutable Hub publications. The [summary](summary.json)
records the path, byte count, SHA-256, publisher run and Hub revision for each.
The declaration now contains 29 exact objects. It changes only Markdown style
applicability; spelling, offline links and privacy retain their existing scope.

The N1 document is owned by the concurrent prospective-freeze increment. This
candidate excludes that file from its changes and retains the observed 15
historical Markdown findings until the owner's formatting is integrated. The
checker itself still scans the document. No production source, native method,
assay decision, source contract or published original is rewritten here.

## Actual component results and remaining work

The [component receipt](health-components.json) binds the observed indexed tree
and commands. Actionlint passed 32 workflows, ShellCheck passed nine scripts,
yamllint passed 35 files, and offline lychee reported 3,373 links with no errors:
1,475 accepted and 1,898 excluded by its existing offline behavior. This does
not verify external link availability. The component runs preceded the later
publisher-only main increment; exact hosted qualification remains required.

Spelling still failed with 27 findings: 21 matches in JPEG bytes and six in
retained source literals. The latter comprise two original GEO titles, a PubMed
query translation, two recorded `.ot` extension entries, and an adjacent
word-plus-Git-ID token in a later receipt. Those records remain unchanged.
No spelling ignore pattern, directory exclusion or rule switch was added.

The two original OpenGrep findings also remain blocking. Actual source review
confirmed the existing nonsecurity SHA-1 flags and separate downloaded SHA-256
verification. No scanner suppression, alternate hash API or source rewrite was
introduced to evade the findings. Independent applicability disposition remains
separate from the unchanged raw scan outcome.

The local full Strict baseline failed because the pinned native tools were
unavailable. Keep that failure distinct from the completed documentation
checks. The authorized API-staging route requires actual installed-hook replay
on the current PR merge tree, full hosted checks, exact-head independent review
and receiving verification. This candidate remains a draft while the stated
assurance holds remain. It makes no cohort admission or scientific result.

[prior-pr]: https://github.com/edithatogo/rare-venomics/pull/185
[prior-run]: https://github.com/edithatogo/rare-venomics/actions/runs/48473403216
[central-pr]: https://github.com/edithatogo/repository-standards/pull/392
