# Nextflow setup and uv updates

Use the [Nextflow runbook](../../../tools/nextflow/README.md) for the
synthetic checks and failure cases. The review below concerns the
[hosted setup step](../../../.github/workflows/nextflow-qualification.yml)
and the [runtime installer](../../../tools/nextflow/setup.sh).

## If setup stops before downloading Nextflow

Check `uv --version`. The workflow, the setup script and the repository
verifier require uv 0.13.15. Setup checks both the command's exit status
and the version before creating a runtime directory. A version mismatch
requires a coordinated update and a fresh hosted qualification.

[PR 521](https://github.com/edithatogo/rare-venomics/pull/521) changed
the installer's version input to 0.14.0. The
[failed job](https://github.com/edithatogo/rare-venomics/actions/runs/52178050262/job/161348684788)
stopped during setup. No Nextflow trial ran. Renovate identifies that
input as `astral-sh/uv` with dependency type `uses-with`. It tracks the
installer action as `astral-sh/setup-uv`. The
[repository rule](../../../renovate.json) requests review for the input too.
The separate workflow groups keep their existing review requirements.

Before approving an update, check the workflow pins, the verifier and
the setup script together. Keep the existing runtime until the new one
passes setup, cold and warm runs, the three expected failures and the
restart check. Review the receiving run on main separately.
