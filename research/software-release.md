# Software releases, citation and archival identifiers

This procedure belongs to the existing A04/A06/A07 assurance work. It
prepares citable versions of Rare Venomics software while retaining
[Conductor readiness](../conductor/dependencies.json), source-specific
rights and scientific acceptance. It adds no release credential or uploader.

## Current state

The 15 December 2026 [assessment][assessment] inspected revision
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`. GitHub's releases collection
and tag-ref collection were empty. The source manifests contain component
versions, but they do not prove that a repository software release exists.

[CITATION.cff](../CITATION.cff) and [CodeMeta](../codemeta.json) already
describe the software. No release version, release date or DOI is invented
to fill the missing records. Cite the exact source revision until a
versioned release has actually been received.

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

The present preparation environment could not install the frozen runtime
because of filesystem capacity, and the native hook lacked its required
scanner paths. Those local failures do not justify bypassing the hosted
current-base hook replay or existing required checks.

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

Before enabling automatic ingestion, verify the exact full-release archive
scope and inherited notices. The standard integration does not select only
the original-code directories. If a narrower software-only archive is
needed, prepare and review its explicit usable file selection before
creating a deposit; do not add a parallel automatic uploader.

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
