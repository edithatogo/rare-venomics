# PR201 N1 formatting handoff

This is a historical formatting handoff for the source revision below.
`n1-two-line-reflow-zero-context.patch` reflows two long lines without context
lines or trailing whitespace. No repository, branch, index or remote was changed
by preparing this handoff. No new PR is required.

Source revision: `7f454b3b81dbb7bee25e792eaa863920ec981ad0`.

Source path: `conductor/tracks/t07-backend-qualification/n1.md`.

Apply only when the whole file's SHA256 is exactly:

`7c4a9cb737023b068e84e50dcf1787e0f313e4b43e46c752b59a1617063423d6`

Expected result SHA256:

`e93c16c65d204ed85c3c099e61cdbb31f94ebaab84afc15d43e677141e7390b8`

A zero-context patch relies on line positions. The exact whole-file identity
check is mandatory; do not use this receipt to qualify another source version.

## Existing-owner receiving

1. Confirm current path ownership and the exact source SHA256 above.
2. Check and apply the current patch with the required option:

   ```sh
   git apply --check --unidiff-zero n1-two-line-reflow-zero-context.patch
   git apply --unidiff-zero n1-two-line-reflow-zero-context.patch
   ```

3. Verify the resulting whole-file SHA256 above.
4. Preserve the original prospective independent-review JSON unchanged.
5. Add a new review/receiving receipt naming the original review and protocol
   hash, current patch hash, resulting protocol hash and actual checks.
6. Receive required current-base, method and scientific gates through their
   existing owners. This formatting receipt completes none of those gates.

The exact prior binding is in
`research/qualification/kabuki-n1-prospective-independent-review-2026-12-10.json`,
under `exact_files["conductor/tracks/t07-backend-qualification/n1.md"]`.
Its recorded SHA256 must not be silently rewritten. The preservation receipt
provides the exact JSON pointer and retains the freeze/admission/effect flags
observed at its recorded source. Those historical observations do not establish
the current canonical state.

## Verification and retained history

Original lines 30 and 199 were wrapped without changing non-whitespace tokens,
Markdown block tokens, links, code or rendered semantics. The prospective text
at that recorded source said **NOT FROZEN**; the formatting check preserved
that wording and its statements about disease effects and admission. This
historical check does not establish the current canonical freeze or admission
state, which belongs to the owning track's latest dated source-bound record.
The exact formatted result remains bound to the original handoff and passed
default Markdown lint with zero findings.

The current patch passed actual temporary application with `--unidiff-zero`
and resulting-hash verification. Git reports no whitespace diagnostics when
checking the patch as a new file; the no-index comparison's exit 1 records the
expected file difference. A separate new-file
`git apply --check --whitespace=error-all` check exits 0. The historical patch
fails that same control. No lint exclusions or attributes were changed.

The earlier `n1-two-line-reflow.patch` remains scratch-only historical evidence.
It applied correctly but its blank context lines contain a single space, which
Git correctly reports as trailing whitespace when the patch itself is tracked.
Its original receipt is retained byte-for-byte as
`preservation-receipt-context-v1.json`. Do not copy the historical contextual
patch into the package as the current handoff.

The full protocol is not included. `preservation-receipt.json` retains the
earlier attempt and new checks additively. Both independent renderer results
are reused only because original and resulting protocol bytes are identical to
the pair already checked; the encodings of the patch artifacts differ.
