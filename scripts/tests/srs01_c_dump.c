/* Test-only adapter to the existing pinned SeSAMe2 numeric reader API.
 * No preprocessing, field repair, reordering, annotation or inference.
 */
#include "sesame.h"
#include <inttypes.h>
#include <stdio.h>

int main(int argc, char **argv) {
    sesame_idat_t *data = NULL;
    sesame_err_t error = {0};
    if (argc != 2) {
        return 64;
    }
    if (sesame_idat_read(argv[1], &data, &error) != SESAME_OK) {
        fprintf(stderr, "reader_error=%d\n", error.code);
        return 1;
    }
    if (data == NULL || data->n <= 0) {
        sesame_idat_free(data);
        return 65;
    }
    for (int32_t i = 0; i < data->n; ++i) {
        if (printf("%" PRIu32 "\t%u\t%u\t%u\n", data->addr[i],
                   (unsigned)data->mean[i], (unsigned)data->sd[i],
                   (unsigned)data->nbeads[i]) < 0) {
            sesame_idat_free(data);
            return 74;
        }
    }
    sesame_idat_free(data);
    return fflush(stdout) == 0 ? 0 : 74;
}
