# Agent instructions

Read `conductor/index.md` and the current track **before** any work. Follow
central `edithatogo/repository-standards` and the repo-local
`conductor/workflow.md`. One owner/writer per track and path; do not overwrite
competing work. No mandatory human approval where existing single-maintainer
automated gates suffice.

**Current authorisation:** the owner's 22 November 2026 follow-up authorises
continued implementation, review and archiving of completed tracks; API-backed
dataset metadata; minimal Bronze/Silver/Gold storage integrated with GitHub and
Hugging Face; bounded limma and SeSAMe Rust work after existing alternatives are
checked; and reproducible local decision support. The earlier setup-only
restriction is superseded. Complete ready work without repeated permission
requests. Actual scientific use and distribution still follow the applicable
source-specific conditions; a code test is not scientific or device acceptance.
Do not start experimental perturbations, journal submissions, paid services of
material cost or communications to third parties without their own
authorisation.

**Owner direction, 5 December 2026 — hosted first:** use free standard
GitHub-hosted public-repository runners for eligible development, testing,
source/reference work and research-method qualification whenever feasible. A
registered official self-hosted runner is a fallback only when a documented
workload-specific resource, operating-system, access, privacy or governance
constraint genuinely requires it. Record the execution-route decision and actual
revision-bound workload receipt; hosted code checks do not by themselves
establish scientific, model or owner-device acceptance. Do not route restricted
clinical or human-level data to public hosted jobs, obtain gated artifacts
without applicable access/terms, or use paid/larger runners without
authorisation. No expansion of scientific or publication scope. Do not route
untrusted public PR code onto personal machines. See
`research/local-development.md` for the authoritative execution policy; this
supersedes earlier blanket owner-device prerequisites in active plans and
historical receipts.

**Owner direction, 8 December 2026 — manifest-driven Hub pipeline:** the owner
reports the GitHub repository is a Hugging Face Trusted Publisher and authorises
eligible dataset acquisition/publication, arrival-triggered analysis, the
intended dependency/factorial design, and human- and machine-readable experiment
outputs returned to Hugging Face. Implement this through reviewed manifests,
existing consumers and the existing trusted `publish-hf.yml` identity. This
supersedes the earlier one-shot-only publication scope for the explicitly
registered pipeline inputs. Preserve source-specific distribution terms,
immutable input/output identities, applicable institutional/scientific admission
and frozen protocols; a source transfer does not supply those decisions. Free
standard hosted execution remains the default for eligible workloads. Registered
input releases alone trigger fixed repository-owned consumers; output releases
cannot trigger themselves. See [the executable experiment
plan](research/experiments/README.md).

Ponytail full: prefer existing suitable tools, the simplest correct approach and
the smallest justified change. Avoid speculative frameworks, ports, GPU kernels,
lakehouse services and language embedding. Any custom implementation requires a
concrete scientific, deployment, maintenance or resource need; claims of
performance benefit require benchmarks. Preserve data rights, provenance,
sample-level independence and explicit 'unknown' statuses.

**Owner direction, 8 December 2026 — scientific programme:** proceed with the
lead question, "How reproducible are the magnitude, direction and biological
interpretation of disease-associated methylation effects across independently
constituted rare-disease cohorts, and what determines the limits of their
transportability?" Resolve cohort identity/covariates and remaining
infrastructure using existing tools. Start with the independently estimated
Kabuki comparisons and the dated [T02 direction
review](conductor/tracks/t02-kabuki/n0-2026-12-08.md). Discovery may generate
biological hypotheses within a prospectively bounded design; preserve complete
analysis families, all valid/held/failed configurations, independent validation
and the distinction between exploration and confirmation. This direction does
not declare cohort QC, N1 or scientific execution already complete. Do not
require unavailable private names or genetic unrelatedness certificates when the
stated source-reported comparison is supportable; retain the evidence tier and
any unresolved material overlap.

Code verification starts strict: use
`uv run --project tools/hf-release --frozen --python 3.15.2 python scripts/verify.py --deep`
before and after code changes. Read `research/ci-plan.md` for pinned setup,
coverage and separate privacy/provider/device outcomes. Missing tools or a
failed gate must not become success. This is not the still-unobserved official
owner-device acceptance.

Install the native pre-commit hook at the outset of each working clone using
`scripts/hooks.py install` and the pinned external scanner paths in
`research/ci-plan.md`. Commit through the installed hook with all intended
changes staged; do not bypass or weaken it. The owner’s 24 November instruction
permits read-only GitHub-hosted Actions to qualify a staged API-authored PR
candidate by an actual local Git commit invoking this same installed hook on the
exact current-base merge tree. An API staging commit alone is not accepted;
require the observed replay receipt, full current hosted checks, and merge-tree
identity. This does not qualify an owner device or authorise human-data cloud
execution. Hugging Face is storage only. Read
`research/repository-integration.md` for ownership: limma owns its numerical
contract, atlas pins and validates the actual exchange, and central standards
remain the policy authority.

For **every analysis**, perform the dated N0/N1 novelty, journal-fit and
dependency checks before execution, N2 after results, and N3 before journal
submission; see `research/novelty-priority-protocol.md`. Do not claim a missed
publication was absent or change frozen N1 outcomes after a competing article.

**Language preference: Rust > Julia > Python > R**, among scientifically
suitable implementations. Use `research/language-dependency-triage.md` and
`research/rust-candidate-audit.md`; distinguish a native engine from its wrapper
and a runtime dependency from a test oracle. Existing C/C++/Fortran or
specialist-language exceptions require an actual capability/deployment benefit.
No unvalidated statistical substitution, preemptive port, or mandatory
collection of candidate packages. Apply Orphanet/JIMD/JIMD Reports routing from
`research/journals.md` to the actual clinical question.

Use `research/methylation-backend-audit.md` before selecting limma-rust or
SeSAMe2. Resolve identity, uncertainty, missingness/rank and actual-export
contracts before scientific admission. Python remains an optional specialist
dependency. Bundle experiments under `research/experiment-publication-plan.md`;
a capability or port does not require its own paper. Apply
`research/resources-hosting-reuse.md` before any new annotation source or
Hugging Face release.

Before marking a track completed: record exact source identifiers and
checksums/commits when available; tests *actually run* and failures; retained
limitations; manuscript implication and any publication/ethics/rights gate. A
plan is not an implementation receipt.

## Scientific streams (owner directions 25 and 29 November 2026)

One repository, three scientific streams: Rare Disease (existing T01–T05/T07
scientific milestones), Clinical Toxinology
([V01](conductor/tracks/v01-toxinology/index.md)) and Comparative Venomics
([V02](conductor/tracks/v02-comparative-venomics/index.md)). V01 owns clinical
events and outcomes; V02 owns animal identification, phenotype, genotype and
measured venom evidence. The 29 November direction authorises the V02 plan and
source-feasibility assessment. It does not admit new scientific data or clear
existing clinical gates. T06 retains the conditional human-host susceptibility
question; shared T00/T08/T09 infrastructure remains common. Do not make
Toxinology depend on irrelevant methylation admission or delay the existing
Kabuki critical path. New toxinology data use requires its own source,
unit-of-inference, scientific-method, rights, institutional and applicable
device gates. The owner authorises source reconciliation and bounded
research-method development, not new toxin experiments, clinical deployment,
unapproved patient-text processing or third-party communications. Comparative
animal biology is in scope only when it contributes to understanding human
envenomation, exposure, diagnosis or prevention; no toxin optimisation or
standalone animal-genomics programme. Prefer evidence retrieval and descriptive
comparison before modelling. Quantify incremental information and extraction
error against independent annotation; retain nulls and failed receipts. See the
stream track for the first bounded increment.

**Historical owner-authorised public metadata exception (26 November 2026):**
the one-shot [V01 publication
workflow](.github/workflows/publish-v01-public-metadata.yml) may run on
GitHub-hosted infrastructure solely to transfer the four already-reviewed public
metadata/aggregate objects in release `2026-11-25-v01`, plus its generated
manifest and provenance. Require successful exact-main Strict CI, a pinned
manifest hash, publisher tests/dry-run, no raw source fetch, existing scoped HF
credentials and verified remote read-back. It does not replace any
official-device, institutional or scientific gate; no patient-level records, raw
molecular data, or scientific analyses on this lane. No automatic publication of
arbitrary future manifests. Keep the existing trusted manual publication route.

## Incremental execution

Before each batch, consult the [cross-stream capability
crosswalk](conductor/capability-crosswalk.md). Consider all three streams'
concrete consumers upfront; implement or qualify shared capabilities once, just
before the first real use, at the existing owner. Preserve domain-specific
scientific admission and the rare-disease critical path. Record
reuse/extend/defer decisions in the owning track/PR.

Implement one ready, bounded track; review its actual outputs; archive it when
its stated acceptance criteria pass, then start the next dependent track. The
owner has already selected archiving, so do not ask again. Keep incomplete
parent scientific tracks open. Independent source/literature review may run in
parallel under separate path ownership. Estimate work in agent execution batches
with input/exit criteria; record observed wall-clock duration when available. Do
not use person-weeks/months or invent agent delivery times.

**Owner direction, 8 December 2026 — agentic scientific evaluation:** apply the
[agentic panel review workflow](research/agentic-panel-review.md) for all future
research evaluations, using independently scoped agents when available, exact
evidence and granular human/machine-readable findings. Explicitly label
simulations, preserve dissent, and retain unresolved required gates. This
replaces routine additional human internal review, not accountable investigator,
clinical, institutional or journal obligations.

**Owner direction, 8 December — maximalist Bronze and non-R production:** use
[source and measurement
integration](research/qualification/cross-measurement-integration-2026-12-08.md)
and [non-R-first candidate
review](research/qualification/non-r-methylation-backends-2026-12-08.md).
Maximize source discovery and rights-cleared originals with existing
hosted-first acquisition and publisher; no indiscriminate sharing or scientific
admission. Prefer native C/Rust and suitable Julia/Python; R isolated reference
or fallback only where necessary. GitHub Actions is the preferred eligible
route, official isolated self-hosted runner where required; Desktop Commander
not mandatory. Apply the v2 agentic panel including red-team and
devil's-advocate challenges and explicit attempted falsification.
