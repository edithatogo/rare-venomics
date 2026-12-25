# Recover a short outage before automatic Bronze publication

## What failed

Strict CI fetches the [pinned context engine](../../../conductor/context-engine.json)
during [bootstrap](../../../scripts/bootstrap.py). Two attempts stopped at
`repo_context.py` line 83 with HTTP 503 and `Backend.max_conn reached`.

- [PR check 51777903462](https://github.com/edithatogo/rare-venomics/actions/runs/51777903462/job/160070292016)
  failed during installation.
- [Main check 51815920203](https://github.com/edithatogo/rare-venomics/actions/runs/51815920203/attempts/1)
  failed at the same call. The [publisher](https://github.com/edithatogo/rare-venomics/actions/runs/51815920212/attempts/1)
  correctly stopped before the transfer. The [second attempt](https://github.com/edithatogo/rare-venomics/actions/runs/51815920212/attempts/2)
  followed successful Strict on the same revision. All 37 registered Bronze
  releases verified. This earlier recovery required a rerun.

## Decision

Retry only this locked GET on HTTP 503, at most twice. The default waits are
one and two seconds. A single `Retry-After` digit from 0 to 5 can extend a
wait. Longer, repeated, dated or unrecognized instructions stop the download.
Keep the 30-second request timeout, byte limit, exact size and digest, atomic
installation and cache verification. No retry applies to publication, changed
bytes, other HTTP errors or failed checks.

## Evidence

- **R05-CI01 and R06-HTTP2** confirmed the same pinned request and the
  three-attempt ceiling. The original implementation failed the new cases.
- **R05-CI02 and R06-HTTP1** found that the initial repair took only the
  first delay when a server sent two. The additional regression failed before
  the fix. Both reviewers rechecked the single-value rule on the repaired tree.
- **R06-HTTP3** keeps hosted verification separate. The publisher must still
  observe successful Strict on exact current main.

Run the focused checks from the repository root.

```sh
for suite in test_repo_context.py test_hosted_bootstrap.py
do
  uv run --project tools/hf-release --frozen --python 3.15.2 python \
    -m unittest discover -s scripts/tests -p "$suite" -v
done
```

All 23 focused tests passed. A loopback server exercised nine response
sequences through the standard HTTP client. Only the valid pinned response
after two 503s installed a file. A fresh fetch of the actual locked engine
succeeded on the first request and the cache hit made no request. The
[review record](review.json) distinguishes simulated faults from hosted
observations. No claim of guaranteed availability or whole-source coverage.
