# Actual private primary M receiving — 10 December 2026

**Both study bundles completed native receiving for all 40 retained assays.** The status is `candidate_input_validated_no_inference`. Every study retains all 408,966 fixed feature rows, including the original M/NA tokens. The existing native receiver reports family readiness; no disease effect was fitted and scientific/sample admission and N1 remain false.

## Actual family-readiness counts

| Study | Assays | Fixed rows retained | Complete-case features | Existing 80%-per-arm features | NA M cells |
|---|---:|---:|---:|---:|---:|
| GSE97362 | 22 | 408,966 | 385,605 | 401,271 | 77,363 |
| GSE116300 | 18 | 408,966 | 397,004 | 403,830 | 49,532 |

The full exchange contains 16,358,640 cells: 16,231,745 finite M values and 126,895 literal NA values. Native-audit valid-cell totals agree with the original QC measurement counts. The readiness flags remain audit columns; they do not delete rows from the exchange or freeze a scientific analysis family.

## Frozen decisions, source and design

Independent assay-only decisions retain all 40 technical assays, with the original 17 flagged assays unchanged: HC flags on 17, BS flags on three, and no MU, OP or DP flags. The frozen adjudication digest remains `b86587b01bffe44e9a71ba930929679d058bc2d9c46634a453af2d556c22a65a`.

The fresh design receipt is 3,008 bytes, SHA-256 `0fa72b4dd82e2e66ba2814be1217ae9462d4ad5cce38493c3b2d9bd00b4796a9`. Every field equals the prior design receipt except the accepted helper source-hash transition from c867 to b9bb. No decision, covariate declaration or readiness field was changed.

The exact accepted PR195 sources were used: assembler `667ed66e09ec9f2abd40a51870fad8f8e76dca2ca397f207a8ecbbd4aeefd25b`, helper `b9bbad7e63a77db15f498d73ea1cc3ecadfe8b654e2c7c140ec0b40f478d78d9`, native receiver `561225ad5da4b1c3ff72c39977fd69da1defcb4c747b3364cdad2af2e2f1c9de`. Accepted main `3d020177ae3ba74d5ff5b0b47017ca581f3b7176` received 44/44 Strict checks on its tested tree; the execution checkout inherited these exact files. The JSON retains all six source/test pins and the actual source, input and receiver digests.

All 280 original native QC files, all bound inputs, six accepted source/test files and recorded runtime files were rehashed before and after and remain unchanged. The coordinate reference remains SHA-256 `e467bbbcd75aed82a41a1de47a8e41f443f8d58ea7ff311b6244bc532faf556f`.

## Execution and preserved interruption

Successful attempt 2 exited zero after 357.897 seconds, using the unchanged pinned-image launcher, Python 3.15.2 and R 4.5.2. Both native study commands exited zero. Its 19 files total 386,758,172 bytes. Disk availability was 4,658,262,016 bytes before and 4,255,121,408 after. True isolated R peak memory was not measured; a launcher-child RSS is not substituted.

Attempt 1 was interrupted during the first native-receiving stage. Its session became unavailable without a native, final or outer finish receipt, so its exit outcome is unknown. All six partial files, totaling 194,275,922 bytes, remain preserved unchanged. The accepted receiver requires a fresh output path; attempt 2 used the same accepted code, input pins and frozen design in a separate directory. The interruption is retained alongside the successful receipt.

The final M receipt is 5,248 bytes, SHA-256 `b62ca3620a8dd9ee58325dd1c97a239fb8d334770a46dee3b38743b056e0b059`. The full private inventory and after-run binding receipt is SHA-256 `e72f328ed6ea92b24e0c81555c45ea8d528c5326778285aabddbc38071513c92`.

## Independent receiving and scope

Independent receiving was separately authorized after the producer outputs were frozen. Its result will be retained as a separate receipt; it is still in progress at this producer record's cutoff. This producer record supplies no disease-effect result, scientific or sample admission, N1 freeze, common-region clinical operation or public cohort upload. The two other existing design-model receiving runs have not started.
