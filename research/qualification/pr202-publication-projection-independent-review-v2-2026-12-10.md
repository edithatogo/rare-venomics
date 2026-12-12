# PR202 publication projection receiving

## Decision

Both exact publication projections are accepted as transparent reversible
representations of their frozen originals. They are not the original bytes.
The original PR198 review remains SHA256 `f5616b71…`; its structural support
remains `8c861b95…`, both bound to immutable revision `46f250de`.

The projected review has SHA256 `dfcbba825041084d094ad1f7551658b45a0a44b9e5fe601b678d7eb73019996a`.
The projected support has SHA256 `3faf521b832898c3c2b2c3b810a2a2948d65dfa4dbea810d01c5634ba2e4b7eb`.

The reviewer `/root/design_review` is independent of root, who authored the
projections. No projection, original or repository file was modified here.

## Actual checks

Each file changes exactly 13 enumerated categorical property names, from
`key` to `evidence_id`, and adds a leading `publication_provenance` member.
A duplicate-aware parse found no duplicate properties or naming collisions.
Every original value, type, conclusion, other property and ordering remains
unchanged after the documented reversal.

The reverse check removed the leading provenance member directly from the
text and replaced only the 13 property-name tokens. It did not serialize
parsed JSON. Both restored files are byte-for-byte identical to their frozen
originals, including whitespace, with the original SHA256 and Git blob IDs.
The original Git blobs also match the previously received exact46f tree.

Provenance binds each original path, revision, Git blob, byte count, SHA256
and immutable URL. It explicitly identifies a publication projection,
retains the historical review cutoff and points to canonical history
`830160bf` as superseding scientific status. It does not promote an old
review to a later source tree or rewrite its conclusion.

## Compatibility and limits

Any reader enforcing an original checksum must receive the immutable46f
object or perform and verify the specified inverse. The projected current
path must not be represented as satisfying the original raw-file digest.
This receipt does not claim compatibility with an unexamined reader that
assumes the earlier field name without projection handling.

The independently classified labels remain nonsecret. This representation
review does not run or clear a scanner, staged hook or native history gate.
The earlier failed46 scan, original objects and frozen checkpoints remain
historical evidence. The separately authored trusted registry/full-history
wrapper needs its own exact review and actual qualification.

No scientific admission, N1 change, effect inspection or execution follows.
