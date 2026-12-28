# Receiving the fixed catalogue

The Rust catalogue runs on 35 reviewed public accessions. It must return all
35 in a single Actions attempt and retain five verified projections. The
separate Searchright discovery collection cannot fill a missing accession.

In [run 52135978522][current], the first two metadata jobs reached 22 and 33.
All 13 addresses missed on attempt one returned a complete response on
attempt two. Two other addresses failed. The third attempt independently
returned all 35 with 138 successful requests. The [earlier job][prior] returned
all 35 and covered those first 13 addresses. These jobs used the same registry
and dependency lock. [The observations](observations.json) retain the distinct
heads, tested revisions, attempts, job IDs, artifact IDs and digests. No
attempt in that record used the repair.

## Transport and receiving checks

The 12 initial 404s, one interrupted HTTP 200 and two later 404s were all
requests for GEO SOFT metadata. The final address matched the request in each
case. The initial 502 recovered under the existing retry rule.

Only the two SOFT reads after an exact ESummary accession match get the new
retry condition. They keep the three-attempt budget, spacing and response
limit. A failed refresh cannot use yesterday’s cache. Every attempt has a
receipt and only a complete HTTP 200 body can replace the cached response.
The normal parser, accession, series membership and count checks still apply.

The protected workflow now follows changes to the Rust client, library,
manifest and lock. Verify the source SHA, run and attempt in each receipt
and artifact name. Match the provider job, artifact ID and digest before
checking the five members. Retain any failed attempt independently.

The [review](review.json) covers local tests and static inspection. A fresh
hosted result is required to accept the revised workflow. Neither a successful
refresh nor the retry policy establishes rights, complete file transfer,
independent participants or scientific eligibility.

[current]: https://github.com/edithatogo/rare-venomics/actions/runs/52135978522
[prior]: https://github.com/edithatogo/rare-venomics/actions/runs/52132833873
