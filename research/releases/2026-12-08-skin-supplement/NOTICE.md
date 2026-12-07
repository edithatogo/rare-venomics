# Published skin-study supplement preservation

This release selects the original 1,280,254-byte supplementary ZIP identified
by [doi:10.3390/toxins16060276](https://doi.org/10.3390/toxins16060276).
The complete download hash, ZIP member CRC and seven-page PDF structure were
received in
`research/qualification/t06-input-readiness-2026-12-02.json`.
The unchanged ZIP is preserved; the extracted PDF is not a second object.

## Attribution and source licence

Credit Jaffer Alsolaiss and colleagues,
[Investigating Snake-Venom-Induced Dermonecrosis and Inflammation Using an Ex Vivo Human Skin Model](https://www.mdpi.com/2072-6651/16/6/276),
Toxins 2024, 16(6), 276. The publisher identifies the selected
[s1 supplementary object](https://www.mdpi.com/article/10.3390/toxins16060276/s1)
and applies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) to the
article. These primary pages were checked on 8 December 2026. The prior
inspection found no contrary file-specific notice within the supplement.

Retain author and article attribution, the licence link and original notices.
No changes have been made to file content; the manifest's stable destination
name is a storage label. This mirror claims no author or publisher endorsement
and includes no logos.

## Verified official mirror

The first release attempt in
[workflow 47918835046](https://github.com/edithatogo/rare-venomics/actions/runs/47918835046)
failed with `HTTPError`; that receipt did not retain a status code. A separate
bounded request to the original publisher URL returned HTTP 403 with no
redirect. Both failures remain historical evidence.

The [official NLM DOI converter](https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/?ids=10.3390/toxins16060276&format=json)
identifies PMID 38922170 and PMCID PMC11209077. Following the documented
[PMC Article Datasets cloud service](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/),
the article's [metadata record](https://pmc-oa-opendata.s3.amazonaws.com/PMC11209077.1/PMC11209077.1.json)
explicitly lists the [same supplementary ZIP](https://pmc-oa-opendata.s3.amazonaws.com/PMC11209077.1/toxins-16-00276-s001.zip)
and declares the published article open access under CC BY. This is the
official anonymous source route; no publisher challenge or access control
was bypassed.

The entire mirror download returned HTTP 200 on 8 December 2026
Australia/Brisbane and matched the original 1,280,254-byte SHA-256 pin,
the provider's MD5, the ZIP CRC and the previously recorded sole PDF-member
hash. The download route changes; ZIP content, destination and original-byte
pins do not. The exact recovery receipt is
`research/qualification/acquisition-admission-2026-12-08/skin-source-recovery.json`.

Acknowledge NIH NLM NCBI PubMed Central Article Datasets as the mirror source,
accessed 8 December 2026 via its official cloud service. This frozen snapshot
may not reflect later source updates. No NLM, NIH or HHS endorsement is implied;
their logos and wordmarks are not included. The original author attribution
and publisher licence remain applicable.

## Exact release scope

Only the already inspected public supplementary ZIP is selected, under its
existing complete size and SHA-256 pin. No RNA payload, donor crosswalk,
participant event record or new measurement is acquired by this manifest.
The original study's ethics statement does not decide the institutional
classification of a later secondary-analysis protocol.

This source-preservation operation performs no numerical analysis and does
not resolve donor/biopsy/library linkage, independent-unit inference or
scientific N1. Completed preservation requires an observed immutable Hub
commit and exact remote read-back. The prepared manifest is not evidence
that publication has already occurred.
