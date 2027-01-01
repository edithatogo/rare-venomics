# T05 public reference check

The first manual refresh after [PR #503](https://github.com/edithatogo/rare-venomics/pull/503)
failed in [run 52066925227](https://github.com/edithatogo/rare-venomics/actions/runs/52066925227).
The 43 offline tests passed. The live step returned a runtime error and
produced no files. Its response bytes are unavailable.

## Diagnosis

The [diagnostic receipt](qualification.json) compares two parsers on the
same response from the public Reactome search service. The old parser
rejected it. The repaired parser resolved the fixed human reference
[R-HSA-4839726](https://reactome.org/content/detail/R-HSA-4839726).
This demonstrates one reproducible failure. It cannot establish the
exact response from the earlier job.

The provider used the more specific class `TopLevelPathway`. The
[receiver](../../../scripts/t05_multiomics_reconcile.py) requires both
stable identifiers, explicit Pathway group and parent type, the single
human species and the reviewed name for this class. Generic Pathway
fixtures remain covered. Duplicates and conflicts still fail.
CLI diagnostics identify the service and bounded HTTP response code.
They omit URLs, response bodies and exception messages.

## Verification and limits

The [review](review.json) covers the isolated implementation. Its first
run passed 45 tests with nine of 12 changed lines covered. An additional
test checks an unknown host and an out-of-range status. All 46 tests
then passed with 12 of 12 changed lines covered. Reproduce them with

```sh
python3 -m unittest scripts/tests/test_t05_multiomics_reconcile.py \
  scripts/tests/test_t05_v01_v02_qualification_runner.py \
  scripts/tests/test_qualification_manifest.py
```

After protected receiving, run the existing
[public metadata profile](../hosted-qualification-receiving-2026-12-27/README.md)
again. Check the four output files, ten requests and exact reference
identities against the receiving revision. Retain all failed attempts.
An ontology reference or incomplete coverage of BioSample identifiers
cannot establish biological pairing or independence. Both analysis
and sample-wise correlation stay closed.

## Check the four source lists

The 27 December [metadata run][t05-public-run] recorded the same four
GEO response lengths and SHA-256 values as the 22 November catalogue,
the [refresh labelled 8 December][t05-refresh] and the 13 December
reconciliation. The refresh began at 15:53 UTC on 7 December, which was
8 December in Brisbane. The November records used cached responses.
The brief responses total 362,011 bytes per snapshot. The original bodies
are absent from the receipts. The 30 December [push][t05-push] passed
all nine offline stages. It did not query GEO. The test command above
runs 48 tests at this revision. The earlier run covered 46.

The [registered assay table][t05-assays] lists 7 and 25 Sotos records,
then 57 and 36 ADNP records, in methylation and RNA order. The series
parents are GSE191277 and GSE152428. These parent labels describe the
catalogue. A shared parent does not establish a biological match.

The version 4 report compares each set of distinct GSM accessions with
that table. Sort the complete identifiers as ASCII strings, append LF
to each and hash the concatenated bytes with SHA-256. Reordering the
records and repeating a record leave membership unchanged. Replacing
one distinct identifier with another requires review even if all counts
match. The JSON reports a membership match for each arm separately from
the existing count flag. No individual accession is added to the report.

The [file list][t05-files] has 21 supplementary entries for these four
series. Six of the seven series URLs match Bronze objects after changing
only the NCBI FTP scheme to HTTPS. The [seventh][t05-hold] is the held
platform reference. The 14 sample listings describe the two IDAT
channels for seven Sotos assays. They are not additional series files
or proof that every archive member was verified.

The metadata run found BioSample links for all 61 RNA records and
none of the 64 methylation records. The overlap remains unknown.
A new protected refresh must check both membership flags for each
cohort, retain the link denominators and preserve the hold on
sample-wise analysis. No new live result is claimed here.

[t05-public-run]: https://github.com/edithatogo/rare-venomics/actions/runs/52071224088
[t05-refresh]: https://github.com/edithatogo/rare-venomics/actions/runs/47859547649
[t05-push]: https://github.com/edithatogo/rare-venomics/actions/runs/52702606521
[t05-assays]: ../../releases/2026-12-08-catalogue-refresh/tables/assays.jsonl
[t05-files]: ../../releases/2026-12-08-catalogue-refresh/tables/files.jsonl
[t05-hold]: ../methylation-catalogue-2026-12-18/README.md#gse152427--adnp
