# Package selection in fresh R sessions

## What failed

On 29 December 2026, [the first main job][first] for PR #557 installed
the reference packages. A later process requested `hexbin_1.28.6.tar.gz`
from `cloud.r-project.org` and reported HTTP 404 while installing MethylAid.
R options belong to one process. The file `repositories.tsv` from the
first installation tells us nothing about the repository in that later
session.

The failed job uploaded diagnostic archive `18191500683`.
Its SHA-256 was `9285ab2b43ec57da4157adfe7ceea146d11dd7036c03090821d427fdd1afce0e`.
Keep that failure in the record. The canonical file URL on both CRAN
hosts returned the same 1,195,427 bytes at 22:51 UTC, after the failure.
Both downloads had SHA-256 `848ee6a8f4c265df2adb86c76795a01386cdb3802be6bcc4fd73949851655337`.
That later check cannot establish the cause or availability at the time
of the failure.

[The second attempt][second] failed at the same download on the same
commit. Its diagnostic archive is `18191559099` with SHA-256
`60867befe9943c86a5fa08764f28bb91f727d1909a905926b10421ba2c383917`.
Both archives contain the same 199-byte `cohort-native/methylaid-original.log`.
R could identify the MethylAid version, but the namespace could not load
because hexbin was absent. Both jobs passed seven earlier stages.
Neither completed the QC route.
The two failed attempts grant no receiving credit.

## What to check

Use `qc_cohort_install` for MethylAid alone. The array workflow has a
separate receiving step. Its `qc_array_install` stage also requests
minfi and IlluminaHumanMethylation450kmanifest. In each fresh process
change only the container's default CRAN entry. Keep custom CRAN entries,
Bioconductor 3.22 and the existing installation settings. An installer
warning may leave a package absent. Check the library again without its
cache and reject missing packages. Then load the MethylAid namespace to
catch a missing import even when MethylAid appears in the library. Later
version and comparator checks still have to pass.

Run these checks from the repository root with the locked Python environment
and R 4.5. The R check uses stand-ins for the installer and package library.

```sh
python -m unittest discover -s scripts/tests -p test_native_reference_workflow.py
Rscript --vanilla research/qualification/qc-repository-install-2026-12-29/test-qc-installs.R
```

The local checks rejected the old cohort command and 19 changes to the
selector, package calls and cohort workflow. Examples include a stale
library listing, a missing package after a warning, an ignored namespace
failure and an omitted workflow path. The R tests also exercise four stages
that must never install packages. Keep the array workflow on its existing
command until the shared installer passes on main. Verify that caller on its
own technical inputs before crediting it. These tests grant no participant
access, scientific acceptance or permission to change defaults.

[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52626315704/job/162853213814
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52626315704/job/162870421681
