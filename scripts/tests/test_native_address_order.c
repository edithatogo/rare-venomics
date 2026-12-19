/* SPDX-License-Identifier: Apache-2.0
 * Known-answer and permutation checks against the actual pinned C API.
 */
#include "native_address_order.h"
#include <math.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "native address-order check failed at line %d\n", __LINE__); \
        return 1; \
    } \
} while (0)

int main(int argc, char **argv) {
    CHECK(argc == 2);
    FILE *file = fopen(argv[1], "wx");
    CHECK(file);
    CHECK(fputs("Probe_ID\tM\tU\tcol\n"
                "cg-first\t30\t10\tG\n"
                "cg-second\tNA\t20\t2\n"
                "cg-missing\t40\t10\tR\n", file) >= 0);
    CHECK(fclose(file) == 0);
    sesame_err_t err = {0};
    sesame_index_t *index = sesame_index_open(argv[1], &err);
    CHECK(index && sesame_index_nprobes(index) == 3);
    const unsigned permutations[6][3] = {
        {0, 1, 2}, {0, 2, 1}, {1, 0, 2},
        {1, 2, 0}, {2, 0, 1}, {2, 1, 0}
    };
    for (size_t p = 0; p < 6; ++p) {
        uint32_t ga[3], ra[3];
        uint16_t gm[3], rm[3], gs[3], rs[3];
        uint8_t gn[3], rn[3];
        for (size_t i = 0; i < 3; ++i) {
            unsigned j = permutations[p][i];
            ga[i] = ra[i] = (j + 1) * 10;
            gm[i] = (uint16_t)(110 + j * 10);
            rm[i] = (uint16_t)(210 + j * 10);
            gs[i] = (uint16_t)(11 + j);
            rs[i] = (uint16_t)(31 + j);
            gn[i] = (uint8_t)(21 + j);
            rn[i] = (uint8_t)(41 + j);
        }
        sesame_idat_t green = {
            .n = 3, .addr = ga, .mean = gm, .sd = gs, .nbeads = gn
        };
        sesame_idat_t red = {
            .n = 3, .addr = ra, .mean = rm, .sd = rs, .nbeads = rn
        };
        CHECK(rare_sort_idat_pair(&green, &red, &err) == SESAME_OK);
        for (size_t i = 0; i < 3; ++i) {
            CHECK(ga[i] == (i + 1) * 10 && ra[i] == ga[i]);
            CHECK(gm[i] == (uint16_t)(110 + i * 10) && rm[i] == (uint16_t)(210 + i * 10));
            CHECK(gs[i] == (uint16_t)(11 + i) && rs[i] == (uint16_t)(31 + i));
            CHECK(gn[i] == (uint8_t)(21 + i) && rn[i] == (uint8_t)(41 + i));
        }
        sesame_sigdf_t *sdf = sesame_sigdf_from_idats(&green, &red, index, 0, &err);
        CHECK(sdf && sdf->n == 3 && sdf->n_addr_missing == 1);
        CHECK(!strcmp(sesame_index_probe_id(sdf->ix, 0), "cg-first"));
        CHECK(sdf->MG[0] == 130 && sdf->MR[0] == 230);
        CHECK(sdf->UG[0] == 110 && sdf->UR[0] == 210);
        CHECK(isnan(sdf->MG[1]) && isnan(sdf->MR[1]));
        CHECK(sdf->UG[1] == 120 && sdf->UR[1] == 220);
        CHECK(isnan(sdf->MR[2]) && sdf->UR[2] == 210);
        CHECK(!sdf->mask[0] && !sdf->mask[1] && !sdf->mask[2]);
        double beta[3];
        CHECK(sesame_get_betas(sdf, 0, beta, &err) == SESAME_OK);
        CHECK(beta[0] == 130.0 / 240.0 && beta[1] == 120.0 / 340.0);
        CHECK(isnan(beta[2]));
        sesame_sigdf_free(sdf);

        ra[0] = 30; ra[2] = 10;
        uint32_t before_ga[3], before_ra[3];
        uint16_t before_gm[3];
        memcpy(before_ga, ga, sizeof(ga));
        memcpy(before_ra, ra, sizeof(ra));
        memcpy(before_gm, gm, sizeof(gm));
        CHECK(rare_sort_idat_pair(&green, &red, &err) == SESAME_ERR_FORMAT);
        CHECK(!memcmp(before_ga, ga, sizeof(ga)));
        CHECK(!memcmp(before_ra, ra, sizeof(ra)));
        CHECK(!memcmp(before_gm, gm, sizeof(gm)));

        ga[0] = ra[0] = 20;
        ga[1] = ra[1] = 10;
        ga[2] = ra[2] = 20;
        memcpy(before_ga, ga, sizeof(ga));
        memcpy(before_ra, ra, sizeof(ra));
        CHECK(rare_sort_idat_pair(&green, &red, &err) == SESAME_ERR_FORMAT);
        CHECK(!memcmp(before_ga, ga, sizeof(ga)));
        CHECK(!memcmp(before_ra, ra, sizeof(ra)));
        CHECK(!memcmp(before_gm, gm, sizeof(gm)));
        CHECK(rare_sort_idat_pair(NULL, &red, &err) == SESAME_ERR_FORMAT);
        green.n = 0;
        CHECK(rare_sort_idat_pair(&green, &red, NULL) == SESAME_ERR_FORMAT);
    }
    sesame_index_close(index);
    puts("{\"status\":\"passed\",\"permutations\":6,"
         "\"native_api_checked\":true,\"scientific_admission\":false}");
    return 0;
}
