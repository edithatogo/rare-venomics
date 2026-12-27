# T07 supported-domain numerical attribution

Status: prospective implementation; hosted qualification and independent receiving pending.

Date: 28 December 2026, Australia/Brisbane. Work package: WP-T07-PERFORMANCE-RUST-01.

## Question and limits

Determine why the existing Rust finite-urn diagnostic and the original missMethyl/BiasedUrn result differ in the complete fixed EN07 experiment. Assess actual probabilities, complete-family adjusted values and decisions against independently computed outward bounds. A passing numerical comparison qualifies only the observed finite input domain; it is not a universal accuracy proof, scientific admission or native-compatibility claim.

The accepted evidence is recorded in [the evaluator qualification record](../t07-evaluator-rollback-2026-12-27/qualification.json). That record reports 3,072 fixed cases, 33,792 set outcomes, 14,522 combined numerical disagreements and no changed BH decisions. Four byte-identical executions are replays of one experiment, not independent trials.

The original primary assessment remains inconclusive. The strong threshold cell has 99 successes in 128 trials, with simultaneous interval 0.660033877495748378–0.864114204384268891, crossing the frozen 0.80 power floor. The strong top-selection cell does not remove that unresolved endpoint. Preserve all original null, effect, selection and missing-result rules.

## Unchanged scientific inputs

Use the existing same-run P1 exchange, its original native anchor, all eight fixed batches, and the current full-family Rust receiver. The original generator, seed, selected probes, mapping, sets, package pins, native function exports and raw estimates remain unchanged.

Before evaluating the new sidecar, compare all 23 historical output tables with their committed SHA-256 identities. This includes raw native results, the existing Rust result table, primary assessment, risks, paired results and original receiver receipt. A changed table blocks this qualification and is retained as a failed observation.

Do not refit the native model, tighten a native precision setting, change a threshold, remove a family member, select a passing subset, or pool a repeated fixed case to improve the result.

## Numerical comparison surfaces

Each case contains a complete family of 11 sets. Apply BH separately to that family.

| Actual observation | Independent target | Purpose |
| --- | --- | --- |
| Original Rust-derived request p and FDR | Exact Rust-derived binary64 request | Assess the implemented recurrence on its actual input |
| Added Rust p and FDR at native request | Exact native-exported binary64 request | Assess the same recurrence without parameter-rounding differences |
| Original native raw p and FDR | Exact native-exported binary64 request | Measure native operational approximation against the finite-urn target |
| Original Rust-derived p and FDR | Exact native-exported binary64 request | Determine whether parameter rounding contributes to a disagreement |

Both request surfaces use the inclusive sequential weighted two-colour finite urn, with integer threshold equal to the floor of the exported nonnegative fractional count. Odds are the exact binary64 value exported by the relevant implementation. Decimal text and hexadecimal bits must agree. Counts, requests, statuses and p/FDR observations must match the existing source tables.

The new Rust table retains every planned case and set, including unavailable states. It separates p availability from complete-family FDR availability. Its extra computations cannot alter any original result counter or scientific assessment.

## Independent bounds and resource limits

Reuse the existing independently controlled backward conditional-expectation oracle. It uses 80-digit Decimal arithmetic with directed rounding, exact integer representations of binary64 odds, and nonnegative recurrence operations. BH is enclosed by its coordinatewise monotonicity, with separate complete lower and upper families. This is conditional on the Decimal runtime's correctly rounded operations; it is not formal verification of that runtime.

The comparison retains absolute-OR-relative tolerance 1e-12. Decisions use the exact binary64 value of 0.05. The maximum permitted interval width is 1e-60. An interval crossing the decision boundary is unresolved.

Preflight every request before recurrence evaluation. Limits remain 1,000 draws, 200,000 state updates per request, and 50,000,000 aggregate updates over exact unique request tuples. Memoization may reuse an identical mathematical calculation; every scientific row remains in the output and denominator. Report both reuse and the actual work census. Do not silently enlarge a bound.

Execute only in the existing standard ubuntu-24.04 GitHub Actions receiving job. Preserve the original 180-second assembly/Rust envelope. The additional independent evaluation has a separate maximum 540-second process bound within a ten-minute step and the existing twenty-minute job. The actual receiving interpreter also runs the relevant oracle controls. Both additions are shortened or withheld when the elapsed job deadline would consume the five-minute evidence-retention reserve, including termination time. A timeout or withheld process is incomplete evidence.

Write the independent report outside the native exchange. Retain a summary of at most 32 KiB and a complete comparison TSV of at most 64 MiB, along with source, input, binary, compiler, run and attempt identities. The existing upload retains failed and interrupted attempts. No local native archive download or new publishing route is introduced.

## Attribution and acceptance

Report legacy p, FDR and decision mismatches separately. Preserve raw native probabilities above one; the only accepted existing exception is a corroborated zero-DE value within the original tolerance of one. Do not clamp an original raw observation.

Classify disagreements using the corresponding independent bounds: candidate numerical error, native numerical approximation, parameter-rounding contribution, both contributions, acceptable individual errors whose pairwise difference exceeds tolerance, or unavailable/unresolved. Report concordant rows too. A causal claim about a particular approximation branch requires evidence beyond this numerical classification.

Numerical completion requires all 3,072 cases and 33,792 set outcomes, both actual Rust request surfaces within the original probability/FDR tolerance, complete unambiguous decision comparisons, valid full-family identities and all resource/retention controls. Native approximation residuals remain recorded; they do not establish legacy-native compatibility.

Keep mathematical accuracy on this observed domain separate from original native operational compatibility, the frozen EN07 scientific assessment, admission of an actual empirical consumer, performance acceptance, production defaults, publication and wider T07 maturity. None is inferred from another. No adoption flag is enabled by this implementation.

## Relevant native implementation

The pinned reference is missMethyl 1.44.0 with BiasedUrn 2.0.12. The original inclusive expression adds an upper-tail probability and point density. The BiasedUrn wrappers coerce the nonnegative count to an integer. Native table construction and density evaluation use precision-dependent approximations; their public precision argument is not an outward error certificate.

Primary implementation sources:

- [BiasedUrn 2.0.12 R wrappers](https://github.com/cran/BiasedUrn/blob/2.0.12/R/urn1.R).
- [BiasedUrn 2.0.12 native distribution interface](https://github.com/cran/BiasedUrn/blob/2.0.12/src/urn1.cpp).
- [BiasedUrn 2.0.12 Wallenius implementation](https://github.com/cran/BiasedUrn/blob/2.0.12/src/wnchyppr.cpp).
- [Frozen native reference contract](../../contracts/meth-enrichment-reference-v1.json).

Retain the current separate-process native reference and component licences. This work adds no vendored native implementation or Rust dependency.

## Verification and receiving

Run the existing independent oracle controls, new strict exchange and complete-family controls, and actual Rust example tests. Reuse the declared compiler/architecture matrix, full Strict checks, current-base installed-hook replay and independent changed-source review. A hosted pass belongs to its exact source and attempt. Verify the accepted source on receiving main before describing the increment as received.

The empirical consumer prerequisite is reconciled in [the consumer decision](consumer-decision.md). Public aggregate CpG completion is not permission to publish private per-CpG outputs, and a synthetic pathway receipt is not an empirical pathway result.
