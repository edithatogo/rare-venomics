# Software releases, citation and archival identifiers

This procedure belongs to the existing A04/A06/A07 assurance work. It
prepares citable versions of Rare Venomics software while retaining
[Conductor readiness](../conductor/dependencies.json), source-specific
rights and scientific acceptance. It adds no release credential or uploader.

## Current state

The first [catalogue source prerelease][published-preview] was published on
16 December 2026 from commit
`4da47a7cdea5ff0b85e11957d8a7c367718939af`. Its version DOI is
[10.5281/zenodo.25273637][published-doi]; the all-versions DOI is
[10.5281/zenodo.25273636](https://doi.org/10.5281/zenodo.25273636).
Use the version DOI for reproducible citation of this exact preview.

The [publication receipt][publication-proof] verifies the tag, actual release
metadata, all five receiving workflows, 28-file membership, extracted build
and tests, and the byte-identical Zenodo ZIP. Citation metadata added afterward
does not rewrite the original tag or deposit. The reference-specific notices
and all scientific admission boundaries remain in force.

The 15 December 2026 [assessment][assessment] inspected revision
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`. GitHub's releases collection
and tag-ref collection were empty at that historical observation. The actual
16 December publication supersedes that release gap for this bounded preview.
[CITATION.cff](../CITATION.cff) and [CodeMeta](../codemeta.json) now identify
the verified version DOI alongside the actual version and release date.

[published-preview]: https://github.com/edithatogo/rare-venomics/releases/tag/v0.1.0-alpha.1
[published-doi]: https://doi.org/10.5281/zenodo.25273637
[publication-proof]: qualification/software-release-2026-12-16/publication.json

The operational Python environment uses `package = false`; the Rust
components use `publish = false`. Those are intentional deployment
boundaries. Do not publish empty or unusable registry packages to obtain a
FAIR registry indicator.

## Version and metadata contract

Use a unique, monotonic SemVer tag in the form `vMAJOR.MINOR.PATCH` for
each repository software release. Pre-release identifiers are appropriate
while scientific or interface scope remains provisional. A version describes
the released software scope; it does not admit a scientific analysis or
establish clinical suitability.

Prepare the release's source commit, human-readable changes, compatibility
notes, supported toolchain, component scope and known limitations together.
[CHANGELOG.md](../CHANGELOG.md) holds Unreleased entries until the real
release is selected. Do not move them under an asserted released date
before publication.

Keep citation identity, authors and code licence consistent between CFF and
CodeMeta. At release preparation, use the selected tag's version and the
actual release date in both formats. Record the final source commit with
the release receipt. A repository snapshot version is separate from the
component versions unless those components actually change their public
interfaces or distributable artifacts.

Use CFF as the single Zenodo integration metadata source. Zenodo's
[official documentation][zenodo-describe] supports CFF directly and says
that a root `.zenodo.json` would override it. No Zenodo-specific funding,
community or contributor-role field is currently required, so a second
metadata file would add avoidable duplication.

## Prepare the concrete release

The `v0.1.0-alpha.1` candidate selects a usable catalogue source preview:
all catalogue source/tests, their two narrowly reviewed reference projections,
metadata and the archive verifier. See the
[release guide](../SOFTWARE_RELEASE.md),
[exhaustive manifest](../software-release-manifest.json) and
[exact source-rights review](qualification/assurance-followthrough-2026-12-16/source-archive-rights.md).
Committed `.gitattributes` restricts every generated source ZIP/tarball of
commits carrying that policy, including main's Download ZIP. Full research and
development consumers must use Git clones. The root README discloses this
compatibility change; existing Git checkouts and complete repository tests remain.

For this candidate, run `python3 scripts/software_release.py check-tree`,
generate the exact commit ZIP with `git archive --format=zip`, and verify it
with `python3 scripts/software_release.py check-zip --archive /path/to/source.zip`.
Also verify the actual GitHub ZIP for that commit and build/test the extracted
catalogue with its pinned toolchain and lockfile. The archive verifier does not
authenticate source, adjudicate rights, extract, upload, create a tag or publish.
Its self-entry is checked against the independently supplied manifest bytes;
the external receipt records the manifest and archive hashes without a circular
manifest hash. Do not infer acceptance from a refreshed manifest alone.

1. Select the current reviewed source and a coherent release scope. Inspect
   open work and preserve existing path ownership and all unrelated
   scientific holds.
2. Review the exact source/archive contents using the
   [licensing assessment][licensing]. Preserve original software,
   third-party source notices and mixed research rights. A generic
   Apache-2.0 label must not relicense every included file.
3. Complete the release notes. Describe user-visible behaviour and breaking
   changes, the qualified environments and known limitations. List relevant
   public project vulnerability fixes with their real identifiers; do not
   turn dependency updates into invented CVE remediation claims.
4. Run the [required verification and hook route][ci] on the candidate,
   including current source/privacy/dependency checks and meaningful
   coverage. Re-run the applicable reference methods when their source or
   inputs changed. Preserve failed and unavailable checks.
5. Have an independent scoped reviewer inspect the candidate, licence
   inventory, notes, source identity and proposed release claims. Repair
   findings in the same candidate and recheck affected evidence.
6. Receive the change through the protected PR route and verify the actual
   main source and checks. Only then create the selected tag at that exact
   reviewed commit and publish the described GitHub release.
7. Verify the tag target, public release metadata and each released
   object's byte count and SHA-256. Preserve the source, toolchain,
   checks, reviewed inventory and published object identities in the
   existing assurance record.

The normal full command remains:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

The initial preparation could not install the frozen runtime because of
filesystem capacity, and the native hook lacked its required scanner paths.
The 16 December continuation repaired the environment and completed all 44
strict checks through the installed native hook. The
[follow-through record](qualification/assurance-followthrough-2026-12-16/README.md)
preserves the earlier failures and their resolution. Fresh hosted current-base
hook replay and receiving checks remain required for the final candidate.

The existing trusted publisher owns research-data publication. A GitHub
software release does not publish a new data manifest, change source
rights, trigger a new experiment or qualify an actual-device requirement.
Existing runtime SBOM/attestation evidence covers its named subject;
do not label it an SBOM for the whole source archive or claim a SLSA level
from an unrelated successful job.

## Archive and obtain an actual DOI

Zenodo supports a native [GitHub integration][zenodo-enable] that archives
new releases from an enabled repository. Use an existing authenticated
Zenodo account linked to the authorized GitHub account if available.
The authenticated GitHub App connection alone is not a Zenodo login.

Before publishing a release into the enabled integration, verify the exact
GitHub source ZIP and inherited notices. Zenodo's current VCS route consumes
the release's `zipball_url`; attached release assets do not replace that ZIP.
The committed archive attributes define this candidate's narrower selection.
Keep `prerelease=true` for the alpha preview: the inspected provider accepts
published non-draft prereleases. Preserve the implementation references in the
rights review and obtain actual deposit read-back; no parallel uploader is needed.

After a real release is ingested:

1. Open the actual deposit and verify its type, title, creators, ORCID,
   version, release date, code/source links, licence scope and files.
2. Confirm the [published record][zenodo-records] and resolvable DOI. A draft,
   reserved identifier, CFF file or GitHub release is not yet a published
   archival record.
3. Read back its files and verify their identities against the released
   subject. Record any difference between the archived source snapshot and
   separately attached built assets.
4. Add only the issued DOI badge and cite the version-specific DOI for
   analyses that used that version. A concept DOI may identify the overall
   software series, but record the actual version as well.
5. Reconcile the new identifier in citation metadata and the existing
   evidence record through the protected update route. Preserve the
   original release/tag and deposition provenance instead of rewriting
   history solely to make the archived snapshot contain its subsequently
   assigned DOI.

If the required Zenodo account is not connected or authenticated, the
precise missing capability is a maintainer-authorized Zenodo session and
repository enablement, not permission to rerun repository checks. This
initial local preparation did not establish such a session or attempt
registration, deposition or publication. For subsequent account access and
current service state, consult the
[receiving review](qualification/assurance-badges-2026-12-15/review.json).

## Public badge meanings

A GitHub release/version badge becomes useful after a real release exists.
A DOI badge becomes useful after the corresponding published record has
been verified. Neither certifies numerical accuracy or scientific validity.

For numerical evidence, a badge labelled **Reference fixture checks** may
link to the existing native-reference workflow with its default branch
selected. The workflow uses technical and synthetic inputs and is
path-filtered; its latest green run is not automatically a test of every
subsequent main revision. Consult the run's source and applicable contract.

Whole-project REUSE compliance requires an actual complete lint result
after file-level rights mapping. The OpenSSF proposed-answer file requires
an authenticated authorized entry owner to review and submit it. Keep these
outcomes separate from the release version, software FAIR checklist,
data FAIRness and scientific-admission decisions.

[assessment]: qualification/badge-readiness-2026-12-15/README.md
[licensing]: qualification/badge-readiness-2026-12-15/reuse-and-release-rights.md
[ci]: ci-plan.md
[zenodo-describe]: https://help.zenodo.org/docs/vcs/describe-software/
[zenodo-enable]: https://help.zenodo.org/docs/vcs/enable-repository/
[zenodo-records]: https://help.zenodo.org/docs/deposit/about-records/
