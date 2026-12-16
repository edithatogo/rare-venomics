# Assurance followthrough — 16 December 2026

This continuation of WP-ASSURANCE-01 restores the repository's actual native
hook requirement, improves supported assurance evidence and prepares the
catalogue toolkit source preview. The [machine receipt](qualification.json)
retains source identities, tool results, rejected alternatives and provider
observations. Candidate implementation and receiving remain separate.

## Implemented scope

The native-hook replay received in PR #331 could return success after a failing
hook or changed replay tree. The restored workflow exactly matches the
previously accepted file. Actual failure injection runs the before/after shell
blocks with installed synthetic hooks: both failure cases now exit nonzero,
and the successful case retains the exact replay identity. Those controls
supplement the required actual repository hook, not replace it.

ALint's missing conduct and ownership policies are addressed using the existing
shared conduct policy and actual sole maintainer. Its eleven remaining notes
cover ten source snapshots or historical evidence files. Their bytes remain
unchanged; no baseline, exclusion, suppression or score threshold is added.
RepoHealth's original 72/B- result remains a dated baseline. The first hosted
PR #343 run reports 75/100 (B), with 24 full, three partial, seven unmet and two
skipped checks. Nested lockfiles and the existing test harness are retained
despite its root-layout heuristics.

The exact official howfairis OpenSSF URL fix is pinned by commit and archive
SHA-256, using the existing audited runtime. The real CLI reports 4/5 for the
inspected main source, with no operational errors. Registry membership remains
absent. Version 0.15.0 was evaluated and rejected because its constraints select
two dependencies with known vulnerabilities; the failed audit is preserved.

GitHub private vulnerability reporting, secret scanning and push protection
were verified enabled. Dependabot alerts were enabled after observing them
disabled; GitHub returned a saved-settings confirmation. No other setting was
changed. Current OpenSSF answers use actual build, regression, warning and
source/history scan evidence. On 16 December the owner confirmed the primary
developer's secure-design and common-vulnerability knowledge, and no private
vulnerability reports or critical findings received in the preceding six months.
These are direct owner attestations. Public-report coverage and the separate
60-day vulnerability inventory retain their own evidence requirements.

## Hosted follow-through

The original PR #343 candidate passed all 44 strict checks through the actual
installed-hook replay, with the replay tree matching the tested merge tree.
Privacy, dependency review and patch coverage also passed. The source archive
contained exactly 28 selected files, built all catalogue binaries and passed
all 30 catalogue tests. These observations qualify that candidate only.

The separate health job found five Markdown errors, corrected by autolinks and
wrapped usage bullets. Both BLAS jobs stopped before loading the instrumented
helper because setup selected statmod 1.5.3 rather than the unchanged diagnostic's
required 1.5.2. Setup now pins the verified official 1.5.2 source archive.
SeSAMe's original artifact had expired; the replacement contains the exact
original pinned inputs. Its availability ends on 23 December 2026, so durable
retention remains unresolved. All original failures are preserved, and these
repairs require a new current-base hosted run before receiving.

The public-report audit recovered all five returned issue bodies and 178
comments. Issue #183 includes security findings; the owner's private-report
attestation does not establish absence of public reports. Response-history and
60-day remediation criteria remain unknown where complete evidence is absent.

## Native security findings

The [independent baseline audit](static-analysis-baseline.json) read the actual
CodeQL, OpenGrep, Grype and Strict artifacts for the inspected source. CodeQL
reported seven native Python findings in offline URL-routing test doubles and
zero Actions/Rust findings. A parsed-host correction passed 21 adversarial
controls, but full verification found both test files are immutable payloads
in historical releases. The correction was rejected from this candidate and
their exact original bytes restored. The machine receipt preserves the tested
patch, failed full run and exact-source disposition. All seven native findings
remain visible; no suppression, severity change or alert closure is claimed.

OpenGrep's two registry findings and six Qodana advisory findings remain
visible. Source-bound review distinguishes Git object identifiers and optional
provider checksums from the independently required SHA-256 and size checks.
No production vulnerability was established at those six advisory sites.
Grype reported zero matches across the 50 inventoried publisher-runtime
packages. None of these scoped results claims that every provider alert or
whole-project vulnerability has been inspected.

## Source preview and limits

The [source preview guide](../../../SOFTWARE_RELEASE.md) records the usable
catalogue component, complete component tests, reviewed reference projections
and separate rights. The [release procedure](../../software-release.md)
requires exact archive membership, extracted build/tests, complete repository
qualification and protected receiving before publication. No DOI is created by
writing metadata. Wider research rights, scientific admission and whole-project
REUSE remain distinct.

Existing signed provenance covers the named assurance metadata manifest at
Hub revision 2d950e9df47000e35efdaa61681150156bc25805. It does not attest an
unbuilt software distribution or establish a SLSA level for this preview.

## Remaining registry access

The [Research Software Directory access procedure][rsd-access] requires an
activated ORCID account or participating institution. No access
request or external message has been sent. The owner instructed that the
activation request remain prepared and unsent. Once access is available, the
prepared software description is the repository's citation metadata plus the
explicit source-preview boundary, public repository URL, Apache-2.0 original
software licence and the source-specific reference notice. Only an actual
published listing can supply registry evidence or a registry badge.

[rsd-access]: https://research-software-directory.org/documentation/users/getting-access/

## Prepared registry activation request

The access procedure requires a message to `rsd@esciencecenter.nl`. The draft
below remains prepared and unsent, as explicitly instructed by the owner on
16 December 2026. No future sending authority is implied.

**Subject:** Research Software Directory access — Dylan Mordaunt

> Hello,
>
> Please enable Research Software Directory access for my ORCID account.
> I am Dylan Mordaunt, affiliated with Flinders University. My ORCID is
> <https://orcid.org/0000-0002-9775-0603>.
>
> I would like to register Rare Venomics:
> <https://github.com/edithatogo/rare-venomics>. It is research software for
> rare-disease molecular biology, clinical toxinology and comparative venomics.
> Its initial catalogue toolkit source preview is being qualified; the listing
> will state its research-only scope and the separate terms for reference data.
>
> Regards,
> Dylan Mordaunt
