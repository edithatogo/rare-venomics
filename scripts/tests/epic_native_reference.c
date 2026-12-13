/* Reference-only adapter: call the unchanged pinned SeSAMe public APIs.
 * No IDAT, participant data, mask codec, or statistical algorithm lives here. */
#include "sesame.h"

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc != 6 || (strcmp(argv[1], "EPIC") && strcmp(argv[1], "EPICv2"))) {
        fputs("usage: epic_native_reference EPIC|EPICv2 ordering mask extension rows\n", stderr);
        return 2;
    }
    char *end = NULL;
    errno = 0;
    long expected = strtol(argv[5], &end, 10);
    if (errno || !end || *end || expected <= 0 || expected > 1000000) return 2;
    sesame_err_t err;
    sesame_index_t *ix = sesame_index_open(argv[2], &err);
    if (!ix) {
        fprintf(stderr, "%s\n", err.msg);
        return 1;
    }
    uint8_t *q = NULL, *ext = NULL;
    int32_t n = 0;
    int rc = 1;
    if (sesame_index_nprobes(ix) != expected) {
        fputs("ordering row count differs\n", stderr);
        goto done;
    }
    if (sesame_quality_mask(argv[1], argv[3], &q, &n, &err) != SESAME_OK) {
        fprintf(stderr, "%s\n", err.msg);
        goto done;
    }
    if (n != expected) {
        fputs("native Q row count differs\n", stderr);
        goto done;
    }
    if (sesame_load_ext_codes(argv[4], n, &ext, &err) != SESAME_OK) {
        fprintf(stderr, "%s\n", err.msg);
        goto done;
    }
    puts("Probe_ID\tQ\text_code");
    for (int32_t i = 0; i < n; ++i) {
        if (q[i] > 1 || ext[i] > 2) {
            fputs("invalid native code\n", stderr);
            goto done;
        }
        printf("%s\t%u\t%u\n", sesame_index_probe_id(ix, i),
               (unsigned)q[i], (unsigned)ext[i]);
    }
    rc = ferror(stdout) ? 1 : 0;
done:
    free(q);
    free(ext);
    sesame_index_close(ix);
    return rc;
}
