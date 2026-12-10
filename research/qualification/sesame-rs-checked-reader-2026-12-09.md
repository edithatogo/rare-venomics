# SRS-01/02: checked meth-io IDAT v3 receiving candidate

9 December 2026. First actual meth-io workspace member. Use a narrow
independently specified Rust wire reader and exact previous invented corpus,
with the existing C/R/Cyanea diagnostics retained as separate reference
implementations. The observed directory-order and string-length discrepancies
and incomplete RunInfo motivate the checked native receiving boundary. The
parallel #176 owner retains its Cyanea RunInfo experiment and shared reader
workflow; this candidate changes neither that workflow nor the active T07 plan.
No third-party source copied or external upstream write. See [documented
illuminaio field
semantics](https://github.com/HenrikBengtsson/illuminaio/blob/ee4950a9d30d6687f394eae61c3c552554678404/R/readIDAT_nonenc.R).

Explicit candidate limits: 128 MiB compressed/plain or expanded bytes, 256
fields, five million entries and 4096 RunInfo records. Exact numeric spans,
unique fields/addresses, valid physical offsets, complete five-field raw records
and absent/present-empty distinction. Unknown fields retain raw bytes, no lossy
text normalization. Exact span policy may hold real variants/padding; it is not
a production compatibility claim. Pair checks establish ordered addresses only,
not channel or biological linkage. Plain bytes borrowed, gzip requires an owned
bounded decoded buffer with CRC validation.

Use flate2 =1.1.9, default features disabled, rust_backend. Six exact registry
package entries reused from prior actually built Cyanea Cargo.lock
a13522416a4fbab88fb4626aaa49cf4b2fa4cd93 (adler2 2.0.1, cfg-if 1.0.4, crc32fast
1.5.0, flate2 1.1.9, miniz_oxide 0.8.9, simd-adler32 0.3.8); official crates.io
index checksums and non-yanked status independently checked. Assembled lock
candidate still requires actual locked build, audit, dependency inventory and
pure Rust feature closure confirmation. No other package or native compression
backend selected.

Six independent native tests authored before implementation, plus exact archived
24-case corpus and all 120 directory orders. Test fixture TSV 7271 bytes SHA256
af30e42ea153e2a87b5d673edc63dc3490a34624b1cb851590956683690b624c, Git blob
8723963c488f7ceba79fc14bdddedf8f0c0d93af, independently reconstructed and
matched to bytes from actual #174 receiving archive 16244846333 (original corpus
manifest SHA256
08822ce72111b455886b2f4885e705a669e8350cd881f7e4e6c7a21ce0095f45). No new
dataset acquisition. Test same numeric rows including gzip, 13 held cases,
complete metadata and three address-pair dispositions, plus gzip
CRC/truncation/limits and metadata edge tests. Local Rust unavailable, no native
RED/GREEN or production acceptance claimed. Existing mandatory two-workspace
Strict/coverage/advisories and independent review apply. Future real-array
comparison requires exact eligible unrelated technical fixture and
aggregate-only results; no public participant row export. faer, Arrow/Parquet,
QCDPB and weighted model remain separate. No scientific graph change or
activation.
