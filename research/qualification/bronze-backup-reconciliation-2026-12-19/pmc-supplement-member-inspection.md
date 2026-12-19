# Fixed supplement member and notice inspection

The successful initial byte qualification at run 50477485204 established exact
original SHA-256 values for three public published supplements. The separate
pmc-supplement-byte-receiving.json record retains those observations. The original
initial ledger remains unchanged. It did not retain member names or review
member-specific notices.

The next bounded implementation uses scripts/pmc_supplement_members.py with
pmc-supplement-member-ledger.json. It has exactly the same three source URLs and
adds their measured payload hashes before opening any archive. It reuses
acquisition_batch.py for the original fixed selection, approved single-hop
BioStudies redirect, bounded download and complete ZIP CRC validation. It adds
no runtime dependency, source registry, upload path or scheduler.

## Evidence and limits

Every safe member receives its original name, file or directory type,
uncompressed size and SHA-256. The inspector rejects encrypted, duplicate,
linked, noncanonical and ambiguous names. It performs complete CRC validation
and streams every member for its hash. It does not extract data files.

| Boundary | Fixed limit |
| --- | ---: |
| Sources | 3 |
| Original ZIP bytes | 1,985,647; 1,338,636; 2,251,885 |
| Observed member counts | 10; 5; 4 |
| Download cap per original | 3 MiB |
| Expanded archive cap | 64 MiB |
| Archive member cap | 256 |
| Individual member cap | 16 MiB |
| Member name cap | 512 UTF-8 bytes |
| Minimum free space | 512 MiB |
| Download retries | 1 |
| Per-operation time cap | 180 seconds |
| Notice text candidate cap | 16 KiB |
| Notice candidates processed | 16 |
| Total notice text read | 64 KiB |
| Retained excerpts per candidate | 16 |
| Retained excerpt line length | 512 characters |
| Metadata report cap | 512 KiB |

Only archive/member comments and named README, licence, copyright, attribution,
notice and terms text files can supply notice excerpts. Supported file formats
are plain text, Markdown, reStructuredText and extensionless text. The report
retains only bounded printable lines that contain explicit rights or attribution
terms. Lines with tabular delimiters and overlong matching lines are omitted
and counted;
spreadsheet, document and scientific table bodies are never dumped.
Every member hash remains available even when its content is not decoded.
Unsupported encodings or formats, candidate limits and missing express notice
lines remain explicit unresolved observations.

These excerpts are source evidence, not an automated licence decision. A later
independent source-specific review must inspect the returned evidence together
with the exact article notice, identify applicable exclusions, and decide the
eligible unchanged original or member scope. Article CC-BY-4.0 observations are
not automatically inherited by members. Public redistribution, scientific
admission, production acceptance and consumer activation remain false.

## Hosted execution

The existing reusable-discovery-intake.yml has a default-off manual input
inspect_pmc_supplement_members. It is not an input to workflow_call, and the
inspection job also requires workflow_dispatch, the exact repository ID and
main. The CLI independently requires the same standard GitHub-hosted Linux
context, exact current-main source revision, tracked clean inputs and code
located in the checkout. It rechecks source identity after inspection.

On the received source, the fixed command is:

~~~sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/pmc_supplement_members.py \
  --source-revision "$GITHUB_SHA" \
  --work-dir "$RUNNER_TEMP" \
  --receipt "$RUNNER_TEMP/pmc-supplement-members/inspection.json"
~~~

Only the metadata receipt is uploaded as a 14-day Actions artifact. Source
ZIPs are removed after each attempt and the external temporary directory is
removed after success or failure. Failed receipts retain sanitized failure
types. Existing receipts, symlink destinations and competing receipt writes
are rejected. This inspection has no publication credentials or Hub upload
operation.

## Receiving status

The candidate includes synthetic controls for source and digest binding,
complete member coverage, path and archive rejection, notice limits, absent
licence inference, cleanup, source drift and exclusive receipt writes.
Current-base native-hook, Strict and workflow security checks remain required.
The candidate's source inspection and synthetic tests do not claim that the
new member inspection has run against actual payloads. Root must receive and
review the concrete hosted report before preparing a publication manifest.
