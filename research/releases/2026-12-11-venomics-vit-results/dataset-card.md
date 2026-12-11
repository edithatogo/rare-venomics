# GSE92866: complete VIT descriptive benchmark

This release contains the complete, executed and independently checked
eleven-person paired whole-blood expression benchmark. The question concerns
observed pre-treatment to twelve-month differences and sensitivity to omitting
one person. It is a supporting reproducibility benchmark with no causal or
population inference.

| Item | Content |
| --- | --- |
| Biological unit | Eleven source-reported people with both arrays |
| Measurements | All 18,487 author-normalised log2-RMA features |
| Complete output | Feature-level summaries and a zero-row exclusion family |
| Source | GSE92866; DOI 10.1016/j.imlet.2018.10.005 |
| Frozen protocol | `de6fec78eaeb24da8d2e4dc916df235b82d74ff3` |
| Executed source | `768335fe6474e935ce1ab3e185dafd4bc4c64a6f` |
| Actual run | [48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213) |
| Review | Independent full-family numerical reproduction and N2 acceptance |

The [report](N2.md), [machine-readable evidence index](N2.json) and
[source-specific notice](NOTICE.md) explain the results, prior use, limitations
and attribution. The complete response and exclusion tables are under
`releases/2026-12-11-venomics-vit-results/payloads/` in the dataset. Their deterministic
compression is documented in [packaging.json](packaging.json).

The source inventory has 59 arrays, but only 22 form the eleven selected
complete pairs. The remaining arrays are inventory evidence and are not
additional independent replicates for this contrast. The paper reports twelve
pairs; the missing deposited baseline remains unexplained.

Among the complete feature family, 18,477 features have both positive and
negative person differences. Omitting one person can reverse the mean's
nonzero direction for 8,943 features. These finite-source summaries motivate
reporting person sensitivity alongside the average. They do not establish a
clinical treatment effect or a novel molecular mechanism.

No person-labelled derived response table is included. Independent clinical,
animal and response streams retain their units. The fourteen-pair Bothrops
pilot remains the directly linked animal–envenomation analysis; this VIT
benchmark and the separate GSE240503 intake are not joined to those people or
animals.

This is a release-specific card. The dataset's root card, existing source
attribution and `license: other` remain in force.
