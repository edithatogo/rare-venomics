# When the pinned context download stays unavailable

On [main attempt one][fail], the context provider returned HTTP 503
on all three requests. The logged calls spanned about three seconds.
The [publisher][blocked] stopped before transfer. The next successful
install was on [a separate attempt][pass] about 109 seconds after the
first error. The service could have recovered earlier.

Preserve the [original timing decision][prior] as history. Keep the
first quick retry and wait two minutes before using the last request.
A single server delay of zero to five seconds can extend the first
wait. Two waits add at most 125 seconds. Other HTTP errors, unsupported
delays, changed bytes and invalid caches still fail. The socket timeout
remains 30 seconds per request. It does not bound total elapsed time.

All three GETs use the same locked revision and path, with the original
size and SHA-256 checks before installation. No upload is retried.
The change leaves Strict CI, branch protection and the exact current
main requirement intact.

The [new controls](qualification.json) use a simulated clock. Recovery
at 109 seconds failed with the previous delays and succeeded on the
last request at 121 seconds. The longest allowed wait followed by a
bad response left the cache empty. Both [reviewers](review.json)
checked the implementation and these limits. A future outage can
still outlast the final request.

[fail]: https://github.com/edithatogo/rare-venomics/actions/runs/52096984908/job/161088816355
[blocked]: https://github.com/edithatogo/rare-venomics/actions/runs/52096984923/job/161088816985
[pass]: https://github.com/edithatogo/rare-venomics/actions/runs/52096984908/job/161089454686
[prior]: ../bronze-bootstrap-2026-12-25/README.md
