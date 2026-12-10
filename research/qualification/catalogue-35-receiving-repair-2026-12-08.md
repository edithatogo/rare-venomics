# Catalogue 35 receiving failure and independent preservation repair

Run
[48065824346](https://github.com/edithatogo/rare-venomics/actions/runs/48065824346)
at 753bd82dc42592e6500709a65b1c4019a489f319: first-attempt artifact 16170397373
(18,863 bytes, SHA256
65637b2d0f6ba6b6df77b08b67472fff92990021fa79c98e074865cbea5fe0a9; two unique
CRC-valid members) verified all 18 input publications and all 18 immutable input
inventory release records, but inventory overall failed with HfHubHTTPError; no
exact HTTP status available in the receipt. The subsequent retry failed at the
same inventory step. Do not infer rate limiting or weaken inventory gates. The
independently pinned six-member catalogue artifact never reached its
preservation step. Its publication has no dependency on analysis inventory or
output generation. Run that fixed step independently when the existing
trusted-main environment and registered input publication succeeded, while
preserving the overall failed analysis workflow status. Keep exact main, clean
checkout, source artifact byte/SHA/member pins, scoped OIDC, existing parent
guard and read-back. No new release objects, no scientific acceptance, no new
dependency. Re-run on reviewed receiving main and inspect actual catalogue
receipt. This is a repair candidate, not a published result.
