/* SPDX-License-Identifier: Apache-2.0
 * Satisfy the pinned native lookup precondition without changing probe order.
 * The native reference and its separate upstream licence remain unchanged.
 */
#ifndef RARE_NATIVE_ADDRESS_ORDER_H
#define RARE_NATIVE_ADDRESS_ORDER_H

#include "sesame.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint32_t address;
    uint16_t green_mean, green_sd, red_mean, red_sd;
    uint8_t green_beads, red_beads;
} rare_address_row;

static int rare_address_compare(const void *left, const void *right) {
    const rare_address_row *a = left, *b = right;
    return (a->address > b->address) - (a->address < b->address);
}

static int rare_address_error(sesame_err_t *err, int code, const char *message) {
    if (err) {
        err->code = code;
        snprintf(err->msg, sizeof(err->msg), "%s", message);
    }
    return code;
}

/* Validate the original pair before sorting: independently sorting mismatched
 * channels would silently change the native reader's pair-validation contract.
 * No input array is modified unless the complete pair is valid and unique.
 */
static int rare_sort_idat_pair(sesame_idat_t *green, sesame_idat_t *red,
                              sesame_err_t *err) {
    if (err) { err->code = SESAME_OK; err->msg[0] = '\0'; }
    if (!green || !red || green->n <= 0 || green->n != red->n ||
        !green->addr || !red->addr || !green->mean || !red->mean ||
        !green->sd || !red->sd || !green->nbeads || !red->nbeads)
        return rare_address_error(err, SESAME_ERR_FORMAT, "invalid IDAT pair");
    size_t count = (size_t)green->n;
    if (count > SIZE_MAX / sizeof(rare_address_row))
        return rare_address_error(err, SESAME_ERR_FORMAT, "IDAT pair too large");
    if (memcmp(green->addr, red->addr, count * sizeof(uint32_t)))
        return rare_address_error(err, SESAME_ERR_FORMAT,
                                  "original Grn/Red address vectors differ");
    rare_address_row *rows = malloc(count * sizeof(*rows));
    if (!rows)
        return rare_address_error(err, SESAME_ERR_NOMEM, "address-order allocation");
    for (size_t i = 0; i < count; ++i) {
        rows[i] = (rare_address_row){
            green->addr[i], green->mean[i], green->sd[i],
            red->mean[i], red->sd[i], green->nbeads[i], red->nbeads[i]
        };
    }
    qsort(rows, count, sizeof(*rows), rare_address_compare);
    for (size_t i = 1; i < count; ++i) {
        if (rows[i - 1].address == rows[i].address) {
            free(rows);
            return rare_address_error(err, SESAME_ERR_FORMAT,
                                      "duplicate IDAT address");
        }
    }
    for (size_t i = 0; i < count; ++i) {
        green->addr[i] = red->addr[i] = rows[i].address;
        green->mean[i] = rows[i].green_mean;
        green->sd[i] = rows[i].green_sd;
        green->nbeads[i] = rows[i].green_beads;
        red->mean[i] = rows[i].red_mean;
        red->sd[i] = rows[i].red_sd;
        red->nbeads[i] = rows[i].red_beads;
    }
    free(rows);
    return SESAME_OK;
}
#endif
