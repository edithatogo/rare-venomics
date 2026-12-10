# T01.01b — version-aware Cellosaurus reference qualification

Refs merged #108/#109 and #15. Qualify the exact 59 source-observed cell-line
accessions with the official [Cellosaurus API](https://api.cellosaurus.org/) and
[field descriptions](https://api.cellosaurus.org/api-fields). Cellosaurus is CC
BY 4.0 ([terms](https://www.cellosaurus.org/faq)); credit SIB Swiss Institute of
Bioinformatics and Bairoch A., J Biomol Tech 2018;29:25–38. Metadata licence
does not grant physical cell-line access or molecular data rights.

Existing source co-location signals are not curated genotype evidence. Retrieve
only selected reference fields (id/ac/acas/ox/hi/ca/ko/dt/prob/caution), no
donor age/sex/ancestry, STR, sequence variation, disease of the original donor,
or raw genomic values. Hold schema/identity mismatch; distinguish primary vs
explicitly declared secondary accession. Preserve parent lineage, partial-KO
labels and biallelic-name signals, not claims of actual molecular functional
loss, specimen or culture equivalence. Compare curated HGNC-labelled knockout
field with workbook source labels; unreported labels stay unknown. Public
model-reference joins cannot establish analytical sample identities. Version
before/after and response hashes retained, minimal projection only.

RED observed on 47553342806/job 145777776450: missing module in exact test-first
head fc81ed363d4b90ca6d45be14a97ce5ea2db3260b. Standard-library CSV parser
reuses the source-signals manifest; no new dependencies, no persistent transport
or duplicate shared catalogue. Free hosted source-specific blocked egress.
Actual source outcome and strict native/current-base acceptance pending. No
analysis or N1 promotion.
