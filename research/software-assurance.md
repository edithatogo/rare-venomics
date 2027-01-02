# Software assurance

The README reports existing workflow execution, measured coverage, published
OpenSSF Scorecard results and the original-code licence. These indicators have
different scopes. A green workflow is not external certification or scientific
acceptance. The [Conductor assurance plan](../conductor/tracks/t00-assurance/plan.md)
owns the remaining work; no new readiness register is introduced here.

## Checks and their interpretation

- **Strict CI:** the existing native-hook, privacy, lint, type, test, coverage,
  dependency and reference contracts. See the [CI contract](ci-plan.md).
- **Repository assurance:** the shared six-tool health suite, Zizmor, CodeQL
  for Actions/Python/Rust, scoped Python OpenGrep, publisher-runtime inventory
  and Grype. Successful execution does not mean every finding is absent.
- **ALint:** the upstream OSS baseline and GitHub Actions structure rules,
  with their native warning/info/error levels. The conduct-policy adoption and
  sole-maintainer CODEOWNERS address two governance findings. Eleven remaining
  formatting notes concern exact provider snapshots or retained execution
  evidence; their original bytes and visible findings are preserved.
  No baseline suppressions or automatic fixes are applied. Operational and
  analysis failures remain errors.
- **RepoHealth:** a dated, advisory maintenance/hygiene report from full Git
  history. It does not run the test suite, qualify scientific methods or impose
  a score threshold. Activity-related scores can change with the evaluation date.
- **Codecov:** uploaded Python and Rust coverage; project regression and patch
  coverage are separate. The [configuration](../codecov.yml) keeps the existing
  90% patch target. Coverage is not proof of scientific correctness.
- **Reference fixture checks:** the existing path-filtered
  [native reference workflow](../.github/workflows/native-reference.yml) covers
  named technical and synthetic fixtures. Its status does not qualify unrelated
  inputs, new cohorts or all research streams.

The [assurance workflow](../.github/workflows/repository-assurance.yml) retains
tool findings and execution identities. The
[implementation evidence](qualification/assurance-badges-2026-12-15/README.md)
distinguishes local checks, hosted qualification and receiving-main verification.

## OpenSSF

The public [Scorecard API](https://api.scorecard.dev/projects/github.com/edithatogo/rare-venomics)
was independently read on 15 December 2026. It returned score 7.4 for commit
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`, assessed at
`2026-12-15T11:41:37Z` with Scorecard v5.7.0. The README uses the live published
badge rather than hard-coding that observation as a current score.

Receiving PR #343 exposed an archive compatibility defect in that assessment.
The [16 December run][archive-scorecard-run] used the action's default
`file_mode: archive` against commit
`50c4db6f4e0b79d987c71d1c55936213eecaf996`. The public API published 6/10,
but reported no workflows, dependencies or tokens after reading the source
preview. The archive omits workflow inputs while retaining catalogue Cargo
manifests. This is incomplete full-repository coverage, not evidence that those
controls are absent. The workflow now selects
the same pinned action's [supported `file_mode: git`][scorecard-file-mode],
which reads the Git tree independently of archive export exclusions. The
original result remains historical; fresh receiving execution and published
source identity are required before accepting the corrected assessment.

The corrected public API result was read back on 16 December 2026: **7.5/10**
at source `4da47a7cdea5ff0b85e11957d8a7c367718939af`, assessed at
`2026-12-16T06:26:47Z` with Scorecard v5.7.0. The corresponding
[receiving workflow][corrected-scorecard-run] succeeded. This is the actual
published aggregate; the native SARIF findings remain visible separately.

[archive-scorecard-run]: https://github.com/edithatogo/rare-venomics/actions/runs/49685804556
[scorecard-file-mode]: https://github.com/ossf/scorecard-action/blob/23f22cd43608bae7a1f1fa2603d7314dee9538a5/README.md
[corrected-scorecard-run]: https://github.com/edithatogo/rare-venomics/actions/runs/49734867653

Scorecard is heuristic. Recognised review approvals, contributor diversity and
repository age affect its results. The [13 December readback][policy-dec13]
recorded four app-bound checks, current-base enforcement, review-thread
resolution and zero required approvals. On 31 December the [main ruleset][rules]
still required the four checks and review-thread resolution. It allowed
outdated branches and listed two always-on bypass entries. Check current
settings separately and verify the exact current base before integration.

[policy-dec13]: qualification/assurance-continuity-2026-12-11/main-policy-2026-12-13.json
[rules]: https://github.com/edithatogo/rare-venomics/rules/28329335

OpenSSF Best Practices is a separate self-assessment. The registered
[project 18196](https://www.bestpractices.dev/en/projects/18196/passing) is in
progress; Passing has not been achieved. The
[native import draft](../.bestpractices.json) and
[criterion-level evidence](qualification/badge-readiness-2026-12-15/README.md)
retain the source-bound answers and unresolved criteria. The README badge
displays the provider's actual status.
The [16 December public-report census][public-report-audit] supports the
bug-report and enhancement-response answers using explicit denominators and
linked maintainer responses. It covers the six-month window through
06:54:45 UTC, including automated review findings. Public vulnerability
history is assessed separately from the owner's private-report attestation;
unknown remediation and release-note conditions remain unknown.
The existing [Security Baseline assessment](security-assurance.md) is also
separate; unverified account and applicable release conditions remain open.

[public-report-audit]: qualification/software-release-2026-12-16/public-report-audit.json

## FAIR software and data

The [FAIR workflow](../.github/workflows/fair-software.yml) uses the pinned
howfairis tool to assess repository, licence, registry, citation and checklist
recommendations. Missing recommendations are advisory. HTTP, authentication,
transport and analysis failures are operational failures, not negative
compliance findings and not evidence of a clean assessment.

The prior committed 3/5 result remains historical. The 15 December run
[49528220344](https://github.com/edithatogo/rare-venomics/actions/runs/49528220344)
captured 1/5 while reporting the public repository and existing licence as
absent. Source inspection and the pinned-CLI regression reproduce that pattern
when GitHub API requests fail. The original run retained no HTTP status, so
its exact operational cause is unproven.
The repaired capture observes the actual assessment requests and preserves
bounded status evidence without recording credentials or response bodies.
No numeric FAIR badge is published from the unreliable historical result.

The 16 December followthrough qualifies upstream howfairis commit
`e0282bbc28ab065d27f1afe62c9c5d8d876be032`, which contains its merged OpenSSF
URL fix and retains compatible dependency ranges. Its own package version is
still 0.14.2; the capture also records the exact upstream source revision.
The hash-locked existing runtime has no known findings in the actual pip-audit
run. The native assessment of source `acff81187f583a468b25f25f383148b44ec2cdd0`
reports **4/5**: repository, licence, citation and checklist are detected;
registry registration remains absent. HTTP evidence contains no operational
failure. This dated result is advisory, with no override or automatic pass.
The newer 0.15.0 release was evaluated but not adopted because its dependency
constraints require vulnerable Pygments and Requests versions. See the
[followthrough qualification](qualification/assurance-followthrough-2026-12-16/README.md).

Software metadata checks do not establish research-data FAIRness, source rights,
biological independence or clinical validation. Dataset-specific metadata,
access conditions, reproducibility and admission remain in their existing
registries and qualified release receipts.

The [31 December FAIR check][fair-dec31] found the repository, licence,
citation and checklist. It did not detect a supported registry. The
tool checked nine badge types and GitHub Marketplace. Zenodo preserves
the release and supplies a DOI. That deposit does not meet this registry
test. The assessment recorded seven HTTP 200 responses and four 404
responses for absent metadata. The tool returned 1 for the missing
recommendation. The advisory job succeeded.

[fair-dec31]: https://github.com/edithatogo/rare-venomics/actions/runs/52958106342/job/163963996169

## Licence, citation and release

The licence badge applies to original project code under [Apache-2.0](../LICENSE).
Imported code, terminology and research data retain their own terms; see
[dataset rights](dataset-rights.md). No REUSE compliance badge or blanket
relicensing follows from the root licence.

Use [CITATION.cff](../CITATION.cff) and the exact source revision for citation.
The [release guide](software-release.md) and
[source preview guide](../SOFTWARE_RELEASE.md) define the selected catalogue
archive, its complete component tests and source-specific reference rights.
The first [software prerelease][preview-release] was published on 16 December
2026 at `4da47a7cdea5ff0b85e11957d8a7c367718939af`. All five receiving-main
workflows passed, including 44 full Strict checks. The extracted catalogue
built all four executables and passed 30 tests using Rust 1.95.0.

Zenodo's enabled GitHub integration published [the versioned record][preview-doi].
Its 84,414-byte ZIP is byte-identical to the released GitHub ZIP; all 28 file
payloads also match the tested archive and released tarball. Title, software
type, author/ORCID, date, version and separate reference-rights description
were read back from the actual record. The [publication receipt][preview-proof]
records the source, checks, review and archive identities.

The DOI badge and citation metadata identify that released source preview.
Existing trusted metadata attestations retain their own subject and workflow
scope; no SLSA level or whole-project licensing compliance is asserted.

The [31 December source check][preview-dec31] tested a 30-file preview on
`247beeb9`. It passed 38 tests. The preview and the 28-file release share
a version string. The preview adds two files and changes eleven, including
the manifest. Cite the tag and its deposited archive for that release.

The [offline audit](../scripts/a04_a06_fair_release_audit.py) checks the
exact receipt bytes against the [reviewed digest][preview-digest] as well
as checking the publication fields. A replacement source or archive can
otherwise agree across fields without matching the release. Keep the
original receipt unchanged. A future release needs its own verified
source, deposit and review before changing this check.

[preview-dec31]: https://github.com/edithatogo/rare-venomics/actions/runs/52958106787/job/163963997979
[preview-digest]: qualification/software-release-2026-12-16/doi-audit-repair.json

[preview-release]: https://github.com/edithatogo/rare-venomics/releases/tag/v0.1.0-alpha.1
[preview-doi]: https://doi.org/10.5281/zenodo.25273637
[preview-proof]: qualification/software-release-2026-12-16/publication.json

## Current verification and provider settings

The 16 December continuation restores the previously accepted fail-closed
installed-hook replay. A change received through PR #331 had ignored a failed
commit and a mismatched replay tree; PR #332 repaired only its final newline.
Actual shell failure injection reproduces both false successes and verifies
that the restored block rejects them. Full candidate and receiving checks
remain required; those controls do not replace actual native-hook execution.

GitHub private vulnerability reporting, secret scanning and push protection
were observed enabled. Dependabot alerts were off and were enabled with a saved
provider confirmation on 16 December. Existing update automation and branch
approval requirements remain under the established repository policy.

## Replay the health and dependency reports

The A03 preflight records the UTC audit day. From a clean checkout of
the recorded revision, follow the generated README with an unused output
directory. For a hosted run, set `AUDIT_OUT` outside the checkout. Keep
the original audit day even if the replay runs later. Compare both
`receipt.json` and `review.json` byte for byte.

The dependency report lists a Rust crate separately when every matched
source is a Cargo manifest or lockfile. An ambiguous match across
ecosystems stays unresolved. Check the branch files and review group.
The report grants no approvals.

## Check the A05 worker receipts

Run the [hosted verification runner][a05-runner] from a Git checkout.
The statistical worker takes its base revision from that checkout.
A local staged run can contain changes on top of the base. Compare the
six source digests as well as the commit before reusing a result.

The [21 December][a05-dec21] and [28 December][a05-dec28] jobs both recorded
the older statistical audit base `acff8118` in their child reports. The
six statistical target files matched that base in both checkouts. Keep
the original reports and use the workflow run to identify each checkout.

For a passing statistical result, all three negative controls must agree
with their outcomes. The twelve registered faults must each have one
matching result. Only the statistical worker contributes to that total.
Check the original bytes, the expected in-memory change, the baseline
result and the final bytes. The separate eleven-fault suite checks the
publisher, archives and transfers. Keep the two counts separate.

Each parser worker must report the requested target, seed and iteration
count, with all fixed cases included. At the default 250 iterations,
each worker reports 260 inputs. Only the intake worker runs the extra
corpus check. That check is separate from the count. These checks use
synthetic data. They cannot admit cohorts or results.

[a05-runner]: ../scripts/a05_hosted_verification_runner.py
[a05-dec21]: https://github.com/edithatogo/rare-venomics/actions/runs/50791428506
[a05-dec28]: https://github.com/edithatogo/rare-venomics/actions/runs/52298512451

## Check the decisions reported by the T01 and T07 workers

[The offline runner][checks-t01-t07] compares the four registered
commands with six reviewed reports from 15 December 2026. To exercise
all four from the repository root, use a new directory.

```sh
python3 scripts/t01_t07_qualification_runner.py qualify --suite all \
  --output-dir /tmp/t01-t07-review
```

For T01, all five synthetic scenarios must agree with the review, the
cohort decisions and retained defect codes. The review must identify the
receipt actually emitted. T07 includes four backend scenarios, four
positive and nine negative inference controls, and six SeSAMe negative
controls. Check all six stages for both retained platforms. The two
overall SeSAMe comparisons stay held. No replacement is authorised.

The runner checks the original reference digests, stage-relative JSON
file names, counts, settings and decisions. It checks which side of a
recorded limit a reported value falls on. A small rounding difference
can preserve the decision. The workers still own the calculations.
Neither elapsed time nor a successful audit qualifies a cohort, a new
method or a performance improvement.

When a reviewed fixture changes, review its owning package record and
the runner's pins together. Include each input in both path filters of
[the hosted workflow][workflow-t01-t07]. Recheck the known failures
before receiving a new baseline. Keep the intake-manifest review
separate.

[checks-t01-t07]: ../scripts/t01_t07_qualification_runner.py
[workflow-t01-t07]: ../.github/workflows/t01-t07-qualification.yml

## Check all eight synthetic stages for T03 and T04

The [runner][checks-t03-t04] checks three T03 stages and five T04 stages.
For the full suite, run the following command in the repository with a
new output directory.

```sh
python3 scripts/t03_t04_qualification_runner.py qualify --suite all \
  --output-dir /tmp/t03-t04-review
```

Each registered worker must supply the expected JSON files at the stage
root. The runner checks the seed, scope declarations and all named
scenarios. A duplicate cannot stand in for a missing control. The order
of the scenarios does not matter.

- T03 checks the complete comparison families, including held regions,
  reconciles the four synthetic N2 decisions with their provenance and
  checks the tested and missing loci in all three shared-control panels.
  The tested identifiers, variance modes and held omnibus tests must
  match the registered cases even when the panel totals agree.
- T04 checks study counts, prediction membership across eight arms, refit
  differences and sensitivity records. It checks the expected failures
  for outcome leakage and calibration as well as the two expected
  parameterization choices. A negative control must fail in the expected
  way for its stage to pass. The runner compares violation types and
  paths, the named refit cases and the predictive ratios that triggered
  each hold.

Use the [27 December run][checks-t03-dec27] as a historical comparison.
The 17 supporting files matched the other four available main runs and
the two local replays on `247beeb9`. The new checks leave the numerical
rules and historical reports intact. They check agreement within the
default synthetic design. They do not establish real cohort eligibility,
independent replication, a scientific N2 decision or a pooling benefit.
The [public input review][checks-t03-intake] remains separate.

[checks-t03-t04]: ../scripts/t03_t04_qualification_runner.py
[checks-t03-dec27]: https://github.com/edithatogo/rare-venomics/actions/runs/52066603867
[checks-t03-intake]: qualification/hosted-qualification-receiving-2026-12-27/README.md

## Manual Colab preflight

The [preflight][colab-check] replays six offline suites. The original
public checkout was unavailable on 31 December. The public repository
`Liquid4All/liquid-finetune` serves the exact commit and tree in the
[11 December receipt][colab-source]. The workflow checks both identifiers
and requires a clean checkout before it runs any suite. The original
receipt retains its producer identity.

The [manual controls](local-development.md#unchanged-manual-controls)
still apply. This replay uses no Google credentials or allocated runtime.
It checks the test contracts only. Actual device measurements and scientific
acceptance require separate evidence.

[colab-check]: ../.github/workflows/colab-qualification-preflight.yml
[colab-source]: qualification/colab-r-qualification-2026-12-11.json

## Check for active work on main

A source job can check the main revision at both ends of a transfer.
A merge between those checks can invalidate the result. The
[intake workflow][intake-main] also compares the checkout with current
main before measurement.

From a trusted checkout, capture the public run metadata for one main
commit. This Bash example uses the GitHub CLI. It requests all
event types, including scheduled and manually dispatched runs. It keeps
only the fields needed for review. Check that the local `origin/main`
ref matches the intended base. The saved capture can be replayed offline.

```bash
set -euo pipefail
umask 077
out=$(mktemp -d)
printf 'Evidence directory %s\n' "$out"
base=$(git rev-parse origin/main)
PYTHONPATH=scripts python3 -B - > "$out/runs.json" <<'PY'
import json
import subprocess

from operational_health import capture_main


def read(path):
    return subprocess.check_output(["gh", "api", path], timeout=60)


print(json.dumps(capture_main(read), allow_nan=False))
PY
python3 -B scripts/operational_health.py "$out/runs.json" \
  "$out/activity.json" --main-revision "$base"
```

Read `activity.json` before advancing main. Exit 3 means some runs
are active, including any queued or waiting. Review the run links and
coordinate with the owners of work that depends on the current revision.
A rerun retains its original revision.

Exit 0 means the capture showed no active runs. Check the completed
outcomes separately. A failed lookup, changed tip, inconsistent page,
empty response or query at the 1,000-run limit leaves activity unknown.
The report covers the returned pages. Separate tip and page reads
cannot establish a continuous interval of inactivity. A job can start
after a page was read. Repeat the observation close to the decision and
retain the independent head, base and protected check requirements.
The report grants no merge or publication authority.

[intake-main]: ../.github/workflows/reusable-discovery-intake.yml#L668-L677

## Separate job time from waiting

For a completed snapshot, `completed_job_times(snapshot, base, read)` uses
the same reader as the activity example. It reads one jobs page for each
recorded attempt. This optional diagnostic leaves the main check and the
historical push report unchanged. It requires a complete page of up to
100 jobs per run. Keep an active, incomplete or inconsistent sample on
hold. The report omits runner IDs, labels and step text.

For example, with the same `base`, `out` and captured `runs.json` from
the previous check, run the following from the repository root.

```bash
PYTHONPATH=scripts python3 -B - "$out" "$base" <<'PY'
import json
from pathlib import Path
import subprocess
import sys

from a01_registry_policy_audit import parse_json_strict
from operational_health import completed_job_times


def read(path):
    return subprocess.check_output(["gh", "api", path], timeout=60)


folder = Path(sys.argv[1])
snapshot = parse_json_strict((folder / "runs.json").read_text())
report = completed_job_times(snapshot, sys.argv[2], read)
with (folder / "times.json").open("x") as output:
    json.dump(report, output, allow_nan=False, indent=2)
    output.write("\n")
PY
```

`job_seconds` sums the assigned jobs' start-to-finish intervals.
`start_delay_seconds` sums their creation-to-start intervals. The sums
can include the same second more than once. A step waiting for Strict CI
inside a running job contributes to job time.

For elapsed time, count each second once per attempt. `active_seconds`
covers any running job. `waiting_only_seconds` counts intervals when
at least one subsequently assigned job had been created and no job ran.
`unattributed_seconds` covers the rest of the interval from the recorded
attempt start to the provider's last update. This includes any intervals
with only unassigned cancellations. Keep skipped jobs and cancellations
without a runner in the counts. Their timestamps supply no execution
time. The three intervals sum to `elapsed_upper_bound_seconds`.

A run can start as soon as it is created while individual jobs wait.
Use these timings to locate delays. They cannot identify the cause,
measure CPU use or billing, establish a speedup or authorize a release.
The snapshot covers only the recorded runs and attempts. Recheck current
activity separately before a merge.
