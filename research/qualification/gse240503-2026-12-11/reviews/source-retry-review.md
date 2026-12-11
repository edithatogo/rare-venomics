# Independent review: bounded source retries

**Decision: accepted before hosted execution**, for the exact pipeline implementation `85c14e70247c0433bf1c7d740c28e297609df11e944e2ece292961096602de4e` and final test file `ebab3730a1369d68eb1dc25c147d2ebb8615dbcec744946533e1392ed313de97`.

The wrapper permits at most three calls to the existing verified downloader, separated by 1 and 2 seconds. It retries a closed set of temporary HTTP/transport errors. Redirects, authentication failures, certificate/TLS errors, permanent DNS failures, opaque URLError reasons, checksum/size failures and local file/permission errors stop immediately. Hub writes are outside the retry.

Independent checks included 39 adversarial cases and the real downloader with synthetic interrupted responses. They confirmed owned-partial cleanup, no overwrite of existing files, exclusive complete-file creation, full-byte integrity, unchanged timeout/User-Agent/NoRedirect handling, no added authorization header and omission of private error text. The complete pipeline AST differs only in the declared wrapper/helper/import/count addition and its single call site.

All 59 pipeline tests passed. The final integrated publisher/pipeline suite passed **123 tests**. A preceding replay overlapped the source-list and operational-pin update and failed; that genuine intermediate failure is retained in the regression receipt. It was followed by the successful exact final replay.

The first two publication attempts remain failed. Their underlying URLError reason is unknown, so this is a bounded resilience improvement rather than an established diagnosis of the prior failures. Actual source publication still requires a successful hosted receipt and immutable Hub readback. The executed VIT source, N1 and freeze remain historical evidence and must not be silently refreshed.

The machine-readable review binds exact files and all supporting receipts. This review does not admit a new biological analysis, grant source rights, or claim publication success.
