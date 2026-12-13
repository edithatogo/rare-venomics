# Agent-reference evaluation continuation

PR230 adds an aggregate-only evaluator for a separately pinned private agent
reference. It supports declared development/evaluation groups, frozen literal
rules, structured-only comparison, disagreement and declared agent resource
summaries. It does not replace or rerun PR228's frozen 861-document comparison.
The already received clinical source audit and issue30 closure remain valid.

## Independent finding and repair

Independent review reproduced a semantic admission gap: a newly supplied,
self-consistently pinned reference could split comment fields from one source
record/shared report across development and evaluation. The existing intake
validator rejected the same mapping. This did not bypass an already trusted
frozen hash and did not affect PR228's single conservative evaluation group.

The evaluator now reuses the existing packet and mapping validators before
scoring. Known source/report/event/person links must remain within a group;
packet source units must be unique and declared grouping bases must have their
required evidence or uncertainty. The canonical intake implementation is
unchanged. Two import-specific private-interface type annotations permit this
intentional reuse without altering that N1-pinned module; signature/type checks
still apply, and the checker remains enabled. The initial type diagnostic and
its subsequent recheck are retained. One synthetic regression reproduces the
split with every relevant hash updated and confirms rejection before any output
is written.

The first repaired test run correctly rejected all invalid fixtures but had
five message-expectation failures because canonical validators reject earlier.
Only those expected diagnostic strings were aligned. The final local evaluator
suite passed all 11 tests using Python 3.15.2. Initial reviews and the original
synthetic reproduction are retained unchanged. The original candidate remains
in Git history; this repair extends the existing PR and preserves its scope.

## Acceptance and limits

The local full-suite baseline and post-change attempts retain unavailable
native Rust/scanner tools and any dependent failures. They cannot supply
acceptance. The existing API-staging route requires actual installed-hook
replay on the current-base candidate, full applicable hosted checks, exact
changed-file read-back and later receiving-main verification. These gates
remain pending at preparation. Independent repair review is recorded alongside
this report.

No real clinical text was processed for this continuation. No new model was run
and no new clinical reference, result, reviewer expertise, independent clinical
accuracy or human-workload saving is claimed. The public synthetic fixtures and
aggregate output contract do not authorise a later real-source use or public
release. HF publication of already received PR228 evidence is tracked
separately in its existing release package.
