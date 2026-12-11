# VIT benchmark attribution, reuse and interpretation

This release preserves the complete project-derived descriptive results for
the eleven complete pre-VIT and 12-month pairs deposited in
[GSE92866](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866).
Attribute the original investigators and their publication,
[DOI 10.1016/j.imlet.2018.10.005](https://doi.org/10.1016/j.imlet.2018.10.005),
and retain the accession, source revision and processing description.

The original source records and author-processed matrix were already preserved
at Hugging Face revision `5d6bc611a16e39b061c670f60611a05a3b187afe` under
`bronze/geo/GSE92866/`. This result release does not replace them. The public
NCBI molecular-database distribution basis retains contributor intellectual
property qualifications; it is not an accession-specific Creative Commons
licence. See the [NCBI policies](https://www.ncbi.nlm.nih.gov/home/about/policies/)
and the existing T06 response-originals notice.

The project-authored report, plot, aggregate tables and independent reviews are
owner-authorised research outputs. No blanket relicensing of source data,
articles, platform annotations or third-party software is asserted. The Hub
dataset retains `license: other` and its earlier notices.

## Exact scientific scope

The frozen contrast is the author-normalised whole-blood expression after
twelve months of venom immunotherapy minus the pre-treatment value, using
equal weight for each of eleven source-reported people. The complete family
contains 18,487 features. Features and arrays do not create extra independent
people. No p-values, FDR, enrichment or population confidence intervals were
calculated. Source measurement, scan-order, processing, calendar and cell
composition limitations remain applicable.

The tables contain feature-level aggregates only. They do not contain a
person-labelled derived response table. The exclusion CSV has its original
header and zero rows. Both CSVs use deterministic gzip for distribution;
`packaging.json` binds the exact uncompressed executed bytes. The figures use
all features and do not select a favourable subset.

The published figure is the independently viewed and reproduced **PNG**. The
same plotting run also generated an optional SVG, which the local native
privacy gate flagged. That SVG is withheld from publication and retained
privately with its original hash. The PNG, complete data, plotting script and
original generation provenance are unchanged; no alternate encoding was
created to replace the blocked SVG. `figures/publication-selection.json` and
`reviews/local-native-publication-block.json` preserve the selection and actual
failed gate. No scanner rule, profile, threshold, pin or exception was changed.

The report concerns observed expression and sensitivity to omitting one
participant. It establishes neither immunotherapy efficacy nor clinical
equivalence, natural-envenomation injury, an inherited susceptibility factor,
or a new cell-specific mechanism. The independent N2 review retains it as a
supporting reproducibility and sensitivity benchmark. The original study and
later reuse remain cited in the report; literature searches are not exhaustive
novelty proofs.

## Execution and later operational changes

The actual source revision was
`768335fe6474e935ce1ab3e185dafd4bc4c64a6f`, with the frozen N1 at
`de6fec78eaeb24da8d2e4dc916df235b82d74ff3`.
[Run 48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213)
produced the complete results after successful receiving-main verification.
The full source arithmetic was independently reproduced without importing the
production consumer. Exact hashes and review records are bound in `N2.json`.

Later source-download retry and source-URL additions serve acquisition and
publication. They do not refreeze, refit or change the completed benchmark.
Because the historical freeze includes the publisher's whole-file hash,
reproduce that analysis at its retained execution revision. A later current
tree may correctly reject that historical whole-file pin.

The separate GSE240503 early-immunotherapy intake is not an extra participant,
control or validation arm of this benchmark. Its sorted Th2-cell measurements,
visit schedule, processing and batch questions require their own design
qualification before any later analysis.
