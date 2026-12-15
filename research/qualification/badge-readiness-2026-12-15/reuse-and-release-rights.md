# REUSE and software-release rights assessment

Assessment date: 15 December 2026. Source revision:
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`.

## Observed state

The [source-bound inventory](licensing-inventory.json) covers **2,489 tracked
entries**: **2,488 files** and **one Conductor submodule**. It contains
403 detailed records and counts the other 2,086 entries by review group.
It records the 305 source candidates under
`scripts/`, `tools/` and `fuzz/`, 32 separately classified research code
files, fixtures, retained upstream files and notices individually, with Git
identities and SHA-256 values. The remaining research and configuration
groups are counted and remain unassessed for per-file licensing.

None of the inspected files contains an SPDX copyright or licence tag.
There is no root `REUSE.toml`, `.reuse/dep5` or `LICENSES/` directory.
The repository therefore does not yet provide the per-file information
required by [REUSE 3.3][reuse]. The `reuse` package is not installed in the
current environment; no `reuse lint` command or result is claimed.
The required frozen-environment baseline could not install because the
filesystem was full.

A root Apache-2.0 licence is present and consistently identifies the
original software. It does not assign Apache-2.0 to external data,
upstream schemas, source excerpts or every retained research receipt.

## Review partitions

These are mechanical review groups, not licence assignments.

| Partition | Entries |
| --- | ---: |
| Project source candidates | 305 |
| Existing licence or notice files | 59 |
| Identified retained upstream materials | 4 |
| Reference fixtures | 2 |
| Research code | 32 |
| Remaining research evidence | 1,806 |
| Configuration, documentation and other files | 280 |
| Conductor gitlink | 1 |

Confirm attribution and imported snippets before applying the existing
software licence to project source candidates. Preserve each existing
licence or notice and map its covered paths. Retained upstream materials
keep their specific inherited licence and attribution; reference fixtures
need source and derivation mapping before licence assignment.

For research code and evidence, distinguish original implementations and
analysis from imported or derived material. Confirm authorship and the
applicable project or source terms for configuration, documentation and
other files. Treat the Conductor submodule as a separately licensed project.

The 305 source candidates comprise 236 Python, 39 Rust, 24 R and six C
files under `scripts/`, `tools/` and `fuzz/`. File extension and
repository location alone do not prove ownership. The 32 research code files
remain a separate rights-review group, not an automatic extension of the
original-software licence. The complete tree identity,
classification rules and individual high-priority paths are in the inventory.

## Existing rights that must be preserved

### Original software

[LICENSE](../../../LICENSE), the component manifests and
[CONTRIBUTING.md](../../../CONTRIBUTING.md) consistently declare Apache-2.0
for original software. A per-file attribution review can apply that existing
licence where supported. It should not invent an exclusive copyright owner
for an imported file or remove someone else's notice.

### EpiSignalR reference BED files

The retained [MIT notice][episignalr] identifies
`Copyright (c) 2026 millerlaboratory`. Its three adjacent BED files are
the Kabuki, Kleefstra and SETD1B panels. Preserve the upstream notice and
exact source attribution when annotating or redistributing those files.

### PGxCorpus-derived evidence

The [retained PGxCorpus licence][pgx-license] is CC-BY-NC-4.0.
The [source review][pgx-readme] describes original annotations, excerpts,
new agent interpretations and public aggregate summaries. An exact
covered-file mapping is still needed. Do not automatically apply either
Apache-2.0 or CC-BY-NC-4.0 to every adjacent file without distinguishing
original source content, derivatives and independently authored metadata.

### Security Insights schema

The [source receipt][insights-source] and
[retained licence][insights-license] specify Community Specification
License 1.0 for specifications and MIT for source code unless otherwise
designated. The upstream conflict rule is retained. The CUE schema is
explicitly **not relicensed as Apache-2.0**. Its correct REUSE expression
must follow the original notice and the schema's actual category.

### Research sources and release projections

The [dataset-rights record][rights] and [existing release notices][notices]
retain mixed source terms. Public availability, permission to analyse,
permission to redistribute, a formal licence expression and institutional
admission are separate facts. The inventory does not revoke any existing
source-specific permission or reopen accepted scientific decisions.

The factual catalogues, published results, schemas, provider responses and
historical receipts require a file-level mapping to their existing
provenance. A convenient wildcard is not evidence that all are original
software or public domain.

## Concrete REUSE implementation sequence

1. Use the existing licence/source records to assign exact paths and their
   copyright statements. Start with verified original source and the four
   identified upstream files. Retain unresolved paths explicitly.
2. Add the actual licence texts under `LICENSES/`. Use SPDX headers,
   adjacent `.license` files or exact `REUSE.toml` annotations without
   changing the original licensed terms.
3. Run a pinned official `reuse lint` on the complete tracked project.
   Preserve missing information and every failure as findings.
4. Resolve the remaining research/configuration mappings from their real
   notices and provenance. Do not use an invented catch-all licence,
   inaccurate ownership statement, or ignored-path expansion to manufacture
   compliance.
5. Run the complete linter again against the reviewed candidate. Once it
   passes, register the public repository with the official
   [REUSE API][reuse-api] if a public compliance badge is wanted. The API
   account and email confirmation are separate from a local lint run.

The gitlink is excluded from the parent project by the REUSE specification;
that does not grant rights to bundle its contents. Any release that includes
the submodule must retain its own licence and source identity.

## Citable software archive boundary

The [release procedure](../../software-release.md) uses the existing
citation metadata and preserves source-specific rights. A GitHub-to-Zenodo
integration archives the repository release, not merely its original
source-code directories. Before activating that path, review the exact
archive contents against this inventory. Keep inherited notices with
included material and use a record description that states the scope
accurately.

A software-only archive is another possible scope when its explicit file
selection is usable and independently verified. It must include the
necessary source, locks, documentation and notices; it must not silently
omit a required fixture and still claim full reproducibility. Neither a
scope decision nor a licence inventory is a completed deposit or DOI.

## Current completion boundary

The repository has enough existing provenance to begin REUSE annotations,
but full file-level attribution and licence assignment are unfinished.
No API registration was attempted in this contribution, and no authenticated
REUSE session was established. Whole-project compliance and the public badge
remain unclaimed. The separate software-release and scientific-admission
conditions remain in their existing work packages.

[reuse]: https://reuse.software/spec-3.3/
[reuse-api]: https://api.reuse.software/
[episignalr]: ../../releases/2026-12-08-methylation-reference-leads/episignalr/LICENSE
[pgx-license]: ../../analyses/pgx-source-adjudication-2026-12-13/LICENSE-PGxCorpus.txt
[pgx-readme]: ../../analyses/pgx-source-adjudication-2026-12-13/README.md
[insights-source]: ../assurance-2026-12-11/supply-chain-sources.json
[insights-license]: ../assurance-2026-12-11/supply-chain-security-insights-LICENSE.txt
[rights]: ../../dataset-rights.md
[notices]: ../../releases/2026-12-08-pipeline-notices/LICENSES.md
