# A07 — bounded operational observations

The 14-day window ends at 20:38:55 UTC on 10 December 2026
(06:38:55 on 11 December in Brisbane). This is a read-only analysis of
public provider metadata, with no scheduler or repository writer.

Four API pages returned all 302 main-push run records then reported.
The fixed window selects 269 runs in 14 workflow families. Only the latest
attempt per run is returned. PR, scheduled and manual runs are outside this
measurement; their outcomes are not silently counted as successful.

## Actual window

| Workflow | Runs | Success | Failure | Cancelled | Median elapsed bound (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Publish reviewed medallion release | 21 | 21 | 0 | 0 | 479.0 |
| Strict CI | 153 | 148 | 3 | 2 | 300.0 |
| Repository assurance qualification | 24 | 8 | 16 | 0 | 42.0 |
| Scorecard supply-chain security | 24 | 24 | 0 | 0 | 45.5 |

Run creation-to-start delay is a provider metadata measure; it does not
measure individual job queues. Updated timestamps provide elapsed upper
bounds rather than CPU, paid minutes or exact job duration. Failure-to-next-
successful-completion pairs are recovery proxies, not incident-confirmed MTTR.
The full output retains each pair, unresolved episodes, missing measurements
and post-window outcomes. No improvement or long-term reliability claim follows.

## Review and repair

Independent review reproduced creation-order and window-classification errors
on invented overlapping runs. The actual retained provider sample showed no
numerical mismatch from those errors. The corrected implementation validates
timestamp chronology, orders recovery by completion and separates outcomes
that are unknown at the window end. Seven tests and four independent probes
passed; the original projection and review findings remain in the evidence.

The corrected actual report selects the same 269 runs. Source, capture and
output identities are retained in the independent review; the executable
[measurement](../../../scripts/operational_health.py) accepts captured input
only and cannot query providers, write issues or change repositories.

## Dependency and scheduling controls

Renovate dashboard [#18][dashboard] was updated at 20:17:11 UTC on 10 December.
Actual historical Renovate PRs and the current dashboard demonstrate provider
activity. Shared preset source at `1625f6f5e8af9de00ca2ce9be929249a7dc6a3b1`
and matching schedule/group/approval behaviour support inheritance, but are
not the provider effective-configuration log. Dependabot is retained until
the central first-successful-inheritance migration condition is proved.

The existing central F01 estate collector and this repository's existing
workflow schedules remain the monitoring owners. No overlapping scheduler or
autonomous merge controller is added. The [retained schedule
response](operations-schedules.json) contains seven runs:
three weekly Strict executions and four publisher executions. The latest
observed scheduled Strict run is 47839691061 on 7 December; the latest publisher
run is 48462512910 on 10 December. This is execution evidence, not proof that
every configured schedule fired or that a missing run is an outage.

The [two-page artifact sample](operations-artifact-sample.json) is incomplete
and moved during collection: 200 rows contain 197 unique artifact IDs. Those
unique objects total 1,539,194,913 bytes; none was marked expired. The reported
provider total changed from 1,726 to 1,729 between pages. These are bounded
sample measurements, not account storage totals. Most existing workflow
evidence expires after 14 days; new
release attestations and scan evidence receive 90-day retention. Required
long-lived receiving evidence is also stored with the reviewed repository.

## Recovery and unknowns

Existing publisher policy preserves typed HTTP 429 failures and bounded
retry; a 403 is not automatically a 429 or a missing credential. Retained
FAIR attempts distinguish API failure from completed advisory findings.
Actual publisher resource observations will accompany the release execution.
No unobserved peak RSS, CPU, full storage census, provider configuration,
owner MFA/recovery readiness or external service SLA is marked passed.

[dashboard]: https://github.com/edithatogo/rare-venomics/issues/18
