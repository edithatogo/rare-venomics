# Agent instructions

Read [Conductor](conductor/index.md), the selected package/track and applicable
[current policy](conductor/policy/current.md) sections before acting. Central
`edithatogo/repository-standards` owns shared policy;
[the local workflow](conductor/workflow.md) applies it here. Tool-specific
instructions are adapters; history is evidence, not current instructions.
Conductor's [dependency graph](conductor/dependencies.json)
is the sole mutable milestone-readiness record.

## Deliver a work package

The delivery unit is a coherent, independently receivable **work package**.
A task, milestone, experiment or receipt does not require its own PR. The owner
authorises continued implementation and the 10 December package/context pilots.
Complete ready work without repeated permission requests.

Before editing, inspect current main, open PRs and path ownership. Extend an
existing compatible package and branch; record its objective, existing milestone
IDs, acceptance boundary, scope, integrator, writers and evidence. Split only
for a distinct integration, scientific, security, ownership or rollback boundary,
including a prerequisite that genuinely needs receiving-main acceptance first.
Keep review repairs, tests and documentation in the same candidate. Multiple
logical commits may form one PR. Prefer one main-targeted candidate per package.

One integrator receives contributors' changes; one writer owns each overlapping
path. Contributors use disjoint paths or isolated worktrees and return changes
with evidence. Reviewers remain read-only. Recheck active ownership before
integration and preserve competing work. Continue until the acceptance boundary
or a real external dependency; keep incomplete parent scientific tracks open.

## Tools and context

Follow Ponytail: reuse the simplest suitable tools and existing shared component.
Consult the [capability crosswalk](conductor/capability-crosswalk.md) before
building another implementation. Among scientifically suitable implementations,
prefer Rust, then Julia, Python and R. Respect validated specialist exceptions.
Avoid speculative frameworks, ports and one-off services.

Load policy and the selected package's dependencies, source, tests and evidence.
Read detailed history when needed to resolve a decision. Generated context
packets/summaries cite exact sources; they cannot grant
authority, infer missing evidence or replace source inspection. Keep unknowns
explicit. Retain measured limits.

## Verify and receive

Run before and after code changes:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

Install the native pre-commit hook at clone setup using `scripts/hooks.py install`
and the exact scanner paths/pins in [the CI contract](research/ci-plan.md).
Commit the complete staged candidate through it. The authorised API-staging
route requires an actual installed-hook commit replay on the exact current-base
merge tree, full current hosted checks and observed tree identity before merge.
Missing tools, failed checks and stale receipts remain failures or holds.
Preserve coverage, privacy, numerical and provider gates.

Apply [agentic panel review](research/agentic-panel-review.md) proportionately,
with independently scoped agents when available. Record actual versus simulated
reviews, dissent, attempted falsification and repairs. Verify changed blobs and
the receiving run on main before claiming delivery. Archive only the accepted
bounded work; preserve failures and unresolved dependencies.

## Preserve domain and execution boundaries

Follow [current scientific and source policy](conductor/policy/current.md).
Code, transfer, method, scientific and actual-device acceptance remain distinct.
Preserve rights, provenance, biological independence, frozen N1 and full
analysis families. Run the applicable N0–N3 novelty/journal checks. Keep the
three streams and their specific admission conditions; unrelated gates do not
block independent work.

Use free standard hosted execution for eligible workloads. Restricted human
data requires its approved environment; untrusted PR code must not run on
personal machines. Publish only eligible reviewed manifests through the existing
trusted publisher and fixed consumers. New experimental perturbations, clinical
deployment, journal submissions, material paid services and third-party
communications require their own authority. The package model expands none of
those scopes.
