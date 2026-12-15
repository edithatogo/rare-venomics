# Repository health tool qualification

Assessment date: 15 December 2026. Source baseline:
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`.

This increment adopts ALint and RepoHealth within the existing repository
assurance workflow. The [machine record](tool-qualification.json) separates
verified upstream identity from execution that still needs a hosted receipt.
Neither tool supplies scientific, data-rights, security certification or FAIR
acceptance.

## ALint identity and scope

The former `asamarts/alint` repository now resolves to
[`zeropier/alint`](https://github.com/zeropier/alint). Both live GitHub lookups
returned repository ID `1214597864`, matching the earlier acquisition hold in
[central issue #309](https://github.com/edithatogo/repository-standards/issues/309).
This is the transferred original project, not the separate model-backed
`alint-dev/alint` product. The earlier failed acquisition remains historical
evidence; renewed source access does not itself establish an executed scan.

The integration reuses the upstream action already adopted by
[OncoReg](https://github.com/edithatogo/oncoreg-nlp/blob/main/.github/workflows/repository-health.yml),
at immutable action commit
`1fad28781688a54ab2c158e8fe31577298437383`. It explicitly selects binary
**v0.24.0**, whose release tag resolves to source commit
`3bb0e43d751c1933153d32fd2ed907a0c3a49ca1`. The action uses its bundled installer;
the installer was inspected at the same action commit. Cosign **v3.1.4** is
installed by its pinned official action and verification is required. The
expected release signer is the original
`asamarts/alint/.github/workflows/release.yml@refs/tags/v0.24.0` identity under
GitHub Actions' OIDC issuer. The transfer-aware installer documents this
historical signer explicitly.

The [configuration](../../../.alint.yml) reuses the unmodified upstream
`oss-baseline@v1` and `ci/github-actions@v1` bundles. Their 18 rules cover basic
repository documents, text hygiene, merge markers, Unicode direction controls,
workflow permissions, immutable action references and workflow names.
Structural and community recommendations retain upstream warning/info levels.
Merge markers and Unicode direction controls retain upstream error severity.
Configuration errors and incomplete analysis remain failures even when the
affected rule is advisory. No baseline, finding suppression, automatic fixer,
remote configuration or added collaborator requirement is introduced.

ALint runs with its native `--untrusted` mode and an explicit UTC assessment
date. This refuses process-spawning rules, remote configuration inheritance,
out-of-root access and repository-controlled environment interpolation. The
whole selected source tree is checked under the tool's documented ignore
semantics; this does not recursively qualify the external Conductor gitlink.
SARIF is retained as an artifact. This job does not upload a separate provider
security alert stream or alter required branch checks.

The hosted job also compares the installed binary with the independently
checksum-pinned official release archive, then exercises native controls:

| Control | Required observation |
| --- | --- |
| README present | Selected rule passes; exit 0; no analysis failure |
| README absent | Warning remains in the report; exit 0 |
| Merge marker present | Error finding remains in the report; exit 1 |
| Malformed workflow YAML | Structured analysis failure; exit 1 |
| Invalid ALint configuration | Configuration failure; exit 2 |

These synthetic fixtures live only in the runner's temporary directory. They
do not modify the repository, its history or the scientific corpus. Expected
negative exits are checked explicitly; the real repository scan has no
blanket exit-code override or `continue-on-error`.

## RepoHealth identity and scope

RepoHealth is [`spbuilds/repohealth`](https://github.com/spbuilds/repohealth),
**v0.5.3**, source commit
`5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7`. The Linux amd64 release archive is
bound by its observed byte length and SHA-256 before execution, following the
existing portfolio integration. This is separate from the central six-tool
Universal repository health action.

The job checks a checkout with complete Git history and retains the native
JSON and Markdown reports, actual source revision, UTC evaluation time,
version and binary hash.
version and binary hash.
Its 36 checks are advisory. No score threshold, custom scoring, excluded checks
or suppression configuration is added. An explicit absence guard rejects
`.repohealthrc.yaml`, which the native CLI would otherwise load automatically.
Download and checksum failures, nonzero native exits, malformed reports and the
native 100,000-file truncation boundary fail the job. Both report invocations'
raw stderr is retained. Synthetic controls verify that a present and absent
README produce different `DOC-01` findings, and that a nonexistent input path
fails.

Complete Git history does not mean every file's content is analysed. The native
scanner skips dependency/build directories, hidden files below the root and
unreadable paths. Its source-content reader skips binary files and files larger
than 100 KiB, and reads at most 10,000 lines per file. Those upstream limits
remain in force; a successful advisory report is not proof of exhaustive source
or secret analysis.

Scores describe repository hygiene. Date-dependent activity and dependency
freshness checks mean a score is a dated observation. The offline tool cannot
observe GitHub's effective hosted branch protections or inherited community
files in another repository. CODEOWNERS and contributor-count suggestions do
not change this repository's sole-maintainer policy or zero mandatory human
approvals. Existing strict, privacy, dependency, coverage and scientific checks
continue to determine their respective acceptance boundaries.

## Evidence disposition

Upstream repository identities, immutable source files, release descriptors and
reported archive digests were inspected through the GitHub connector. The
workspace had insufficient free disk for tool acquisition; no local execution
of either downloaded binary or Cosign is claimed. Actual release signature
verification, binary comparison, native positive/negative controls and source
reports must be received from the hosted candidate and receiving-main runs.
Their absence is pending qualification, not a clean result.

The current candidate's full strict baseline also remains a separate hold:
the frozen environment installation encountered insufficient disk space, and
native-hook installation requires the explicitly pinned external scanner
paths. The existing hosted exact-tree native-hook replay is retained as the
receiving route; this tool qualification does not waive it.

Primary implementation sources:

- [Pinned action](https://github.com/zeropier/alint/blob/1fad28781688a54ab2c158e8fe31577298437383/action.yml)
  and [installer](https://github.com/zeropier/alint/blob/1fad28781688a54ab2c158e8fe31577298437383/install.sh).
- [ALint release](https://github.com/zeropier/alint/releases/tag/v0.24.0),
  [OSS rules](https://github.com/zeropier/alint/blob/3bb0e43d751c1933153d32fd2ed907a0c3a49ca1/crates/alint-dsl/rulesets/v1/oss-baseline.yml)
  and [workflow rules](https://github.com/zeropier/alint/blob/3bb0e43d751c1933153d32fd2ed907a0c3a49ca1/crates/alint-dsl/rulesets/v1/ci/github-actions.yml).
- [ALint native failure semantics](https://github.com/zeropier/alint/blob/3bb0e43d751c1933153d32fd2ed907a0c3a49ca1/docs/design/v0.19/analysis-failures.md).
- [RepoHealth release](https://github.com/spbuilds/repohealth/releases/tag/v0.5.3),
  [scope](https://github.com/spbuilds/repohealth/blob/5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7/README.md)
  and [native CLI](https://github.com/spbuilds/repohealth/blob/5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7/internal/cli/root.go).
- RepoHealth's [configuration loader](https://github.com/spbuilds/repohealth/blob/5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7/internal/config/loader.go),
  [scanner](https://github.com/spbuilds/repohealth/blob/5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7/internal/scanner/scanner.go)
  and [source-content reader](https://github.com/spbuilds/repohealth/blob/5cfba7f0c7bcb3d6eb56e6a986a946c6d8ac09a7/internal/scanner/reader.go).
