# Native HM450 reference members

This notice accompanies only annotation-native-gene-pairs.tsv and
technical-cohort-qc-denominator.txt. Both are unchanged members of GitHub
artifact 16289190101 from edithatogo/rare-venomics run 48306234909, attempt 1,
source dbb85da7dc597812ff1b22da594122394c9297d5. It does not license the complete
carrier or any other member.

## Source and derivation

The gene table contains cpg, entrezid, symbol, alias and group fields produced
by the native hg19 annotation mapper. Its row universe is the fixed reference
CpG denominator. The denominator uses native HM450 manifest addresses, hg38
autosomal coordinates and static recommended masks. Neither selected file
serializes participant measurements, beta values, detection values or bead
counts. Derivation source:
<https://github.com/edithatogo/rare-venomics/blob/dbb85da7dc597812ff1b22da594122394c9297d5/scripts/tests/qualify_reference.R>

## Package attribution

The package licence declarations below identify the installed software and
bundled annotation packages. They are not asserted as redistribution licences
for the separately hosted ExperimentHub inputs.

- sesameData 1.28.0, Artistic-2.0; Wanding Zhou and Hui Shen, with contribution
  by Timothy Triche. <https://bioconductor.posit.co/packages/3.22/data/experiment/html/sesameData.html>
- IlluminaHumanMethylation450kanno.ilmn12.hg19 0.6.1, Artistic-2.0;
  Kasper Daniel Hansen. <https://bioconductor.posit.co/packages/3.22/data/annotation/html/IlluminaHumanMethylation450kanno.ilmn12.hg19.html>
- org.Hs.eg.db 3.22.0, Artistic-2.0; Marc Carlson.
  <https://bioconductor.posit.co/packages/3.22/data/annotation/html/org.Hs.eg.db.html>
- missMethyl 1.44.0, GPL-2; Belinda Phipson and Jovana Maksimovic.
  This is the mapping software declaration, not an automatic licence for its
  output data. <https://bioconductor.org/packages/3.22/bioc/html/missMethyl.html>

## Unresolved resource rights

Public publication of the two named members remains held until source-specific
terms covering HM450.address (v1.13.1, 23-Jan-2022) and
KYCG.HM450.Mask.20220123, or these exact derivatives, are bound. The sesameData
metadata identifies Illumina Inc and ZhouLab as their respective providers;
it contains no resource licence. Source metadata:
<https://github.com/bioc/sesameData/blob/851657bc328e6c640fde671b4f7446586ef882c5/inst/extdata/metadata.csv>

The ExperimentHub metadata constructor does not transfer a package DESCRIPTION
licence into a resource-level licence:
<https://github.com/bioc/ExperimentHubData/blob/4c5fbbf209a853989e73f195a34e222807bf3af3/R/ExperimentHubMetadata-class.R>

The CC-BY-4.0 declaration at <https://zenodo.org/records/17508949> names a
20240513 mask, not the required 20220123 mask or HM450.address. It therefore
does not resolve the identity-specific gap. This notice records source and
artifact identity; it does not grant missing rights.
The adapter may qualify the existing carrier and selected files on the
approved ephemeral hosted runner while emitting only bounded metadata receipts.
No whole-carrier upload, other member upload, clinical use, scientific
admission, frozen N1 change or new participant linkage is authorized.
