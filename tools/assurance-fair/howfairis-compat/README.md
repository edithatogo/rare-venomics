# Proposed howfairis parser compatibility build

Status: **unqualified detached candidate** for the existing
root/fair_hub owner of
WP-ASSURANCE-01 / A04 and issue #465. No runtime or lock has been switched.

## Source identity and scope

- Upstream: <https://github.com/fair-software/howfairis/tree/e0282bbc28ab065d27f1afe62c9c5d8d876be032>
- Existing official upstream source archive SHA-256:
  `55c782443c84f8ce57d871ee8fec1eab00e9e05694548ff875b7e0d0563a9244`.
- Original setup.py Git blob: `e7fe930a6e8b6818a2eb1518d24f055819b22c67`.
- Original howfairis/readme.py Git blob: `829f63b8edc0f593078d14592b9bf3f615a8c94a`.
- Retain upstream Apache-2.0 license, notices and attribution in any derivative.
- Proposed distinct local distribution version: `0.14.2+rv.1`; exact
  target Docutils dependency: `0.23.1`. This is not an upstream release or
  an asserted supported combination. The source patch changes the actual
  parser as well as package metadata; do not edit installed metadata.

The patch preserves the existing five recommendation categories and does not
replace the checker. It uses the documented
`docutils.frontend.get_default_settings(Parser)` API rather than the
deprecated OptionParser path, skips entire comment subtrees, and avoids
assuming that every leaf node has rawsource. Visible-node reconstruction
otherwise remains unchanged. The documented API was inspected at
the [pinned Docutils documentation][docutils-api].
That mirror revision is not evidence that the exact locked wheel has
executed successfully.

## Qualification, not activation

In the existing approved assurance lane:

1. Obtain the exact upstream archive using the incumbent's verified source
   route; check its identity and retain licensing. In a clean extracted
   upstream checkout, use `git apply --check` on
   `howfairis-docutils.patch` and then apply the patch exactly. Preserve the
   original archive and source-tree identity.
2. Build the candidate with the existing approved hash-locked build
   environment; record actual derivative source and built-wheel digests
   and distribution metadata. Independently review the complete dependency
   resolution and audit; preserve the current Docutils security update and
   strict environment validation.
3. Run the upstream suite, including its ordinary RST removal fixtures, and
   the new `test_parser_compatibility.py` using the exact candidate Python
   environment. Record actual test-first RED and subsequent GREEN; these
   tests have not been executed by this contribution. Compare all five
   native recommendations and current HTTP-failure handling with the
   historical qualified baseline. Do not substitute a fixture's score for
   a real repository assessment.
4. Only after source/build/runtime qualification, reconcile the existing
   wrapper's exact source, archive, distribution and module identity checks
   with an explicitly approved derivative and hash-locked install. Do not
   relax those checks. Existing pre-assessment failure-artifact repair is a
   separate outstanding contribution. Obtain hosted assessment and artifact
   readback, independent review, protected receiving and receiving-main
   verification before advancing A04. Any failure or missing evidence stays
   held.

The live requirements, workflow, wrapper, acceptance policy and scientific
or release gates are unchanged by this patch contribution.

## Executable build preparation (not yet run)

The existing detached series now also aligns the runtime CLI version with the
local distribution version. The original upstream citation and notices remain
historical upstream metadata. The updated source receipt binds all three
patched files to the reconstructed Git tree. The previous receipt remains in
its original commit.

In the approved pinned Python 3.12.16 environment, install only the existing
hash-locked `tools/assurance-fair/build-requirements.txt` through the existing
build route. The owner supplies the exact upstream archive from the existing
lock. No download or dependency installation is performed by the new driver.

```sh
python tools/assurance-fair/howfairis-compat/test_build_derivative.py
python tools/assurance-fair/howfairis-compat/build_derivative.py \
  --archive /path/to/verified-upstream.tar.gz \
  --out /path/to/new-build-output
```

The driver verifies the original archive digest and complete extracted Git
tree, checks each overlay preimage/postimage, verifies the derived tree, invokes
the actual pinned setuptools backend in separate source copies, checks both
package metadata and retained source/licence members, and verifies output
SHA-256 readback. It retains a build receipt only on successful completion;
any failure stays a failure. A build receipt is not dependency installation,
parser qualification, a reproducibility guarantee or a FAIR assessment.
The source archive, exact runtime, actual backend execution and regression
receipts are still required. Do not change the live lock or identity checks
on the basis of this unexecuted driver.

## First actual qualification, 25 December

PR #468 run 51684682963, job 159768241923, built the derivative using the pinned
backend; all four builder and four parser regressions and the 18-package
environment check passed. The independently downloaded and verified artifact
17806729971 establishes the exact wheel and sdist digests in
`qualified-build.json`. The legacy assessment still failed on its old dependency
combination, but its unscored failure artifact 17808532648 was successfully
retained and verified. The receiving candidate requires each fresh build to
match the verified wheel bytes, retains the other 16 dependency pins, verifies
installed local-wheel and three module identities, and executes the original
native assessment and independent receiving gates. No assessment acceptance is
inferred from the first build.

[docutils-api]: https://github.com/docutils/docutils/blob/2cfdc3fa4004522c20f582f7365e8f774b36d903/docutils/docs/dev/hacking.rst
