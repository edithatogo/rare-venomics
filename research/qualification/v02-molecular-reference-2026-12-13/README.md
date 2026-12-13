# V02 molecular reference audit (Bothrops and Morbakka)

Date: 13 December 2026 (Australia/Brisbane). Scope: source-bound molecular
reference annotation via public UniProtKB, InterPro/PDB/AlphaFoldDB links,
NCBI E-utilities, and Europe PMC. This bundle provides reference molecular
identities only and does not replace sample-specific abundance tables or
admit new clinical/specimen claims.

## Superseding source reconciliation, 13 December 2026

The initial results below are retained as history. The original JSON outputs
and HTTP provenance are unchanged. The repaired
[metadata reconciliation](../v02-molecular-reference-repair-2026-12-13/README.md)
accounts for all 16 received accession versions and their original source
lengths. The earlier 8/8 denominator omitted the BK family. Its global 702 bp
absence wording was unsupported: a whole-record length search cannot resolve
the cited reference or feature/subsequence absence. Recorded HTTP hashes are
observed response digests, not prospective content pins. UniProt and Europe PMC
counts refer to limited returned pages.

## Bothrops toxin-family reference coverage

| Family | Reviewed Viperidae hits | Sample UniProtKB | InterPro | PDB |
| --- | ---: | --- | --- | --- |
| CRISP | 5 | P60623 | IPR001283, IPR002413 | 1RC9 |
| CTL | 5 | Q4PRD1 | IPR001304, IPR016186 | 2E3X |
| HYAL | 5 | A0A2H4Z8F4 | IPR013785, IPR017853 | none |
| LAAO | 5 | O93364 | IPR002937, IPR036188 | none |
| NGF | 5 | P25428 | IPR002072, IPR019846 | none |
| NUC | 4 | W8EFS0 | IPR006179, IPR008334 | none |
| PDE | 4 | P0DQQ4 | IPR001212, IPR001604 | none |
| PLA2 | 5 | Q7T2R1 | IPR001211, IPR016090 | 2H4C |
| SVMP - I | 0 | none | none | none |
| SVMP - II | 0 | none | none | none |
| SVMP - III | 2 | V5TBK6 | IPR001590, IPR001762 | none |
| SVSP | 5 | Q7SZE1 | IPR001254, IPR001314 | 3S69 |
| VEGF | 5 | C0HM96 | IPR000072, IPR023581 | none |

## Morbakka and Cubozoa reconciliation

- Pinned Morbakka accessions verified in NCBI nuccore: 8/8.
- Complete Morbakka nuccore search: True.
- Public 702 bp Morbakka nuccore record observed: False.
- Reviewed Cubozoa UniProtKB entries returned: 10.
- Europe PMC Morbakka literature hits returned: 10.
- Total SHA-256-pinned HTTP requests logged in provenance: 27.
