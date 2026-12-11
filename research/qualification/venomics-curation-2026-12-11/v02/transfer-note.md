# Transfer observation and limit

One normal full GET of `ATX_O15_5xdil_Rep03_Run_01.yada.ctxt` returned HTTP 200
but ended at 8,455,784 bytes; the source file manifest requires 9,815,398 bytes.
Its final record was incomplete. The exact bytes form a prefix of the subsequently
verified complete file. The first attempt was rejected and never admitted as an
original release object.

The same official PRIDE host served exact advertised byte ranges. Those complete
objects match the provider's independent SHA1s and byte sizes. Observed response
headers include `server: envoy`, an upstream-service-time header and a closed
connection. A separate HEAD attempt returned HTTP 503. These observations are
consistent with a transient transport or gateway issue but do **not** establish
whether the origin, an intervening proxy or this execution environment caused it.
They do not establish that a hosted publisher will encounter the same issue.

The source file API advertises FTP and Aspera locations; it does not advertise
an alternate official HTTPS download route. No speculative alternate route was
tested. The current original HTTPS path is the HTTPS form of its official FTP
location. The source objects are intact and accessible through that host.

The trusted publication implementation is unchanged. Complete local originals
prove expected source SHA1, local SHA256 and length. Its normal external-source
acquisition should retain those length and digest gates; the initial HTTP 200
alone was insufficient evidence of successful acquisition. No new uploader,
publication downloader or alternate trust path is supplied by this package.

## Structured public transport projection

The public range receipt uses typed start, end and total byte fields parsed
from the original HTTP Content-Range headers. All 152 observed headers match
the independent request offsets/end/source sizes; all 151 accepted intervals
also match their received byte counts. The four failed attempts remain visible.
Complete originals and original transport receipts remain private and unchanged;
source SHA1/SHA256 and full-file byte counts retain their exact identities.
The earlier public receipt had already replaced 30 private cache paths with
dataset-relative paths. No scanner policy or source transfer logic was changed.
