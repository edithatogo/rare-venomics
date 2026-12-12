# PR 217 initial native privacy failure — independent disposition

## Decision

The three reported blocking recognitions are confirmed numeric nonidentifiers. **The current native staged gate still blocks them.** This review does not waive the gate or approve merging PR 217 at its initial head.

The review used the exact source blobs at `19b6635bd68787cb9fd2ad394880a106bcce4227`, the unchanged pinned scanner at `57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`, its installed Presidio recognizers, and the actual hosted native-hook artifact from Strict run 48775532121.

## What was checked

- The two eAtlas recognitions are inside a GML dataset-level geographic extent. XML ancestry establishes `EX_Extent / EX_BoundingPolygon`; 31 coordinate pairs form one closed polygon. Both recognized spans cross coordinate delimiters. No individual clinical coordinates or event rows were used or exported.
- The V02 recognition is the byte interval in an HTTP Content-Range receipt. Parsing the original header reproduces the separate start, end and total fields. The accepted chunk length is consistent, and the full original PRIDE source file independently matches its recorded size and SHA-256.
- The actual downloaded native-hook ZIP has SHA-256 `ef9961cc30873739d2dd9c8dfd839d59f43bdb1fe1402f3bd9d1bfaff992082f`. It contains the failed hook log, not a successful hook receipt. The report selected 113 files, scanned 111, retained 672 advisories, and reported three blocking recognitions.
- The two unscanned objects are the binary source-image PDF and the original CP1252 accompanying metadata. These remain explicit scanner coverage gaps; source/rights review does not turn them into automated privacy coverage.

## Existing mechanism and attempted falsification

The central registry binds a complete immutable blob/path/entity/line/Unicode-span/digest/profile identity. Its policy allows exact dispositions only for committed blobs under the repository profile. The implementation passes no blob identifier into staged scans.

I tested an in-memory exact identity set without changing the registry, scanner, consumer or source files. All three committed-profile matches became reviewed nonidentifiers. All three staged-profile matches remained blocking. The sensitive profile applied no dispositions. Therefore, adding registry rows alone cannot repair this native pre-commit failure.

The strongest safe alternative within the existing boundary is a documented public scientific projection: retain the original catalogue XML and transport receipts privately, preserve their byte hashes and provenance, omit unnecessary full spatial geometry, and represent verified transport intervals through typed numeric fields. Any changed selected source release must receive a new exact manifest review. Original bytes must not silently be relabelled as the projection.

## Source identities and receiving status

The complete value-free identities and structural checks are in `privacy-block-review.json` (SHA-256 `63a4f6827331cf2d2141efcd28f53967111e9bc3f56073bc025c33c2b18f9168`). No matched values are included in this report or that receipt.

The independent source fetch used a separate bare Git object store. The initial PR head and synthetic merge share tree `45657f6fb2b44890d598f8b6b56cdbfc7abb10f4`; all 113 changed blobs were matched, all seven PR 188 paths were preserved, and the frozen numerical inputs, N1 anchor and code/evidence bindings were exact. These identity checks do not establish native-hook success.

**Decision impact:** retain the failed gate evidence; re-review the bounded source minimisation delta, exact repaired head and current-base merge tree; inspect the subsequent actual native-hook artifact and required hosted checks before receiving acceptance. No real scientific effects, merge or publication were performed by this reviewer.

