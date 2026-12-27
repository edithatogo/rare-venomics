# Nextflow on GitHub Actions

Use [Nextflow synthetic qualification][job] to test the executor against the
two invented table checks in the [existing Silver job][silver]. The job runs
both commands directly, then checks the complete Nextflow results against
those files. It reads no dataset, has read-only repository access and
receives no Hub credentials. The existing publication and analysis paths
stay in place.

## Run it

Choose **Actions → Nextflow synthetic qualification → Run workflow** on
`main`, or use the GitHub CLI from a clone.

```sh
gh workflow run nextflow-qualification.yml --ref main
```

The workflow also runs for relevant changes on main and same-repository
pull requests targeting main. There are no runtime parameters, arbitrary
source URLs or private inputs. Each run gets a fresh standard Linux runner,
two local task slots and a 15-minute job limit. Nextflow's local executor
runs inside that runner. No scheduler or long-lived service is required.

## Read a run

1. Check the job result and **Nextflow synthetic qualification** summary.
   A successful run requires the expected outcomes of all six trials.
   Each trial has a fresh output directory within the same job.
2. Download `nextflow-qualification-<sha>-<run>-<attempt>` from that run.
   Verify the Actions digest, commit and attempt before using the evidence.
   The checkout on a pull request is its test merge. The separate run on
   main qualifies the receiving revision. Artifact retention is 30 days.
3. Compare `identity.json` to the checkout and pinned runtime. The
   `report.json` record binds the identity, reference, controls and traces.
   `native/` and `verified/` must contain identical JSON for both branches.
   For an additional offline check in the extracted artifact directory, run

   ```sh
   (cd verified && sha256sum --check --strict checks.sha256)
   cmp native/methylation.json verified/methylation.json
   cmp native/glycomics.json verified/glycomics.json
   ```

- Trial: `cold`
  - Required observation: Both table checks and the whole-output comparison
    complete.

- Trial: `warm`
  - Required observation: Both table checks reuse their earlier task IDs. The
    comparison runs fresh.

- Trial: `held`
  - Required observation: A held control stops the second branch with exit 42
    before the comparison.

- Trial: `stale`
  - Required observation: A wrong qualifier checksum stops that branch with
    exit 43.

- Trial: `mismatch`
  - Required observation: A renewed control with unchanged size and
    modification time reruns only the second branch. An intentionally wrong
    reference stops comparison with exit 44.

- Trial: `restart`
  - Required observation: Restoring the reference reuses the first and renewed
    second task. The comparison runs fresh and checks the whole family.

Three intentional negative trials print Nextflow failure messages. The
[driver][receiver] requires the exact failing task, exit code and absence of
published results. Timeouts and launch errors retain the attempt, elapsed
time and error type with a null exit code. A different failure, unexpected
success, missing task or mismatched file fails the job. Inspect the named
TSV trace and failed step. Preserve the attempt and rerun on the repaired
revision.
Use the unchanged Silver job to run the native commands independently.

Times include process startup and exclude installation. CPU measurements
cover child processes. The memory high-water mark is cumulative for children
of the driver on Linux. Brief tasks can have missing or zero sampled RSS.
A cached trace can repeat original task metrics. Use the per-trial wall
time for elapsed comparisons. Cache and work files are ephemeral. The
existing result index retains authority for reuse across runs.

## Check the runtime from a development clone

Use Linux x86_64 with Bash, curl, tar, coreutils and uv 0.13.15. From the
repository root choose an unused prefix. The setup script refuses an
existing one. It fetches the [Nextflow distribution][dist] and
[Temurin runtime][jre], checks sizes and SHA-256 before use, and installs
only the two pinned Python wheels into a private virtual environment.

```sh
mkdir -p .tools
prefix="$PWD/.tools/nextflow-26.10.9"
bash tools/nextflow/setup.sh "$prefix"
export JAVA_HOME="$prefix/jre" NXF_HOME="$prefix/home/.nextflow"
export PATH="$prefix/venv/bin:$JAVA_HOME/bin:$prefix:$PATH"
export NXF_OFFLINE=true NXF_DISABLE_CHECK_LATEST=true
nextflow -version
nextflow lint tools/nextflow
```

The full fixture run requires an actual GitHub Actions checkout. The driver
supplies the input controls, reference checksums and isolated launch
directory. Run it through the workflow. The installation step needs network
access. Nextflow uses its offline mode and the project's explicit
configuration during execution. This setting does not enforce network
isolation.

## Scope and rollback

This qualifies the Nextflow runtime and synthetic file handoff only.
The [adoption criteria][adoption] still require measured need and separate
review for a new workload or method. No nf-core analysis, dataset selection,
publication, private processing or scientific admission follows. To retire
this optional comparison, remove the workflow, `tools/nextflow/`,
`scripts/nextflow_qualification.py`, its test module and the development
guide link together. Preserve the review evidence and reconcile the work
package. No production data, result index or scheduler needs migration.

[job]: ../../.github/workflows/nextflow-qualification.yml
[silver]: ../../.github/workflows/reusable-silver-normalize.yml
[receiver]: ../../scripts/nextflow_qualification.py
[dist]: https://github.com/nextflow-io/nextflow/releases/tag/v26.10.9
[jre]: https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2
[adoption]: ../../conductor/tracks/t08-graphrag-factorial/open-toxinology-roadmap.md#conditional-scientific-executor-nextflow-and-nf-core
