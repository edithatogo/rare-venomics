/* Full-row exporter: legacy lookup or explicit paired-address-order-v1 adapter. */
#include "sesame.h"
#include "native_address_order.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

static int number(FILE *out, double value) {
    if (isnan(value)) return fputs("NA", out) < 0;
    if (!isfinite(value)) return 1;
    return fprintf(out, "%.17g", value) < 0;
}

static int snapshot(const char *dir, const char *stage,
                    const sesame_sigdf_t *sdf, const double *pval,
                    double *m, double *u, double *beta, double *unmasked,
                    sesame_err_t *err) {
    char path[4096];
    int length = snprintf(path, sizeof(path), "%s/%s.tsv", dir, stage);
    if (length < 0 || (size_t)length >= sizeof(path)) return 1;
    if (sesame_signal_mu(sdf, m, u, err) ||
        sesame_get_betas(sdf, 1, beta, err) ||
        sesame_get_betas(sdf, 0, unmasked, err)) return 1;
    FILE *out = fopen(path, "wx");
    if (!out) return 1;
    int failed = fputs("probe_id\tchannel\tmethylated\tunmethylated\tbeta\t"
                       "unmasked_beta\tdetection_p\tmask\n", out) < 0;
    for (int32_t i = 0; i < sdf->n && !failed; ++i) {
        const char *identity = sesame_index_probe_id(sdf->ix, i);
        if (!identity || strpbrk(identity, "\t\r\n") || sdf->col[i] > 2 ||
            sdf->mask[i] > 1) { failed = 1; break; }
        const char *channel = sdf->col[i] == 0 ? "2" : sdf->col[i] == 1 ? "G" : "R";
        failed = fprintf(out, "%s\t%s\t", identity, channel) < 0;
        const double values[] = {m[i], u[i], beta[i], unmasked[i], pval[i]};
        for (size_t j = 0; j < 5 && !failed; ++j)
            failed = number(out, values[j]) || fputc('\t', out) == EOF;
        if (!failed) failed = fprintf(out, "%u\n", (unsigned)sdf->mask[i]) < 0;
    }
    if (fclose(out)) failed = 1;
    return failed;
}

int main(int argc, char **argv) {
    if (argc != 7 && (argc != 8 || strcmp(argv[7], "paired-address-order-v1"))) {
        fputs("usage: reference PLATFORM ORDERING MASK GREEN RED NEW_OUTPUT "
              "[paired-address-order-v1]\n", stderr);
        return 2;
    }
    int32_t expected = !strcmp(argv[1], "EPIC") ? 866553 :
                       !strcmp(argv[1], "EPICv2") ? 937690 :
                       !strcmp(argv[1], "HM450") ? 486427 : 0;
    if (!expected) return 2;
    sesame_err_t err = {0};
    sesame_idat_t *green = NULL, *red = NULL;
    sesame_index_t *index = NULL;
    sesame_sigdf_t *sdf = NULL;
    uint8_t *quality = NULL, *background = NULL;
    int32_t qn = 0, bn = 0;
    double *buffer = NULL;
    FILE *metadata = NULL;
    int failed = 1;
    if (sesame_idat_read(argv[4], &green, &err) ||
        sesame_idat_read(argv[5], &red, &err)) goto done;
    if (argc == 8 && rare_sort_idat_pair(green, red, &err)) goto done;
    index = sesame_index_open(argv[2], &err);
    if (!index || sesame_index_nprobes(index) != expected) goto done;
    sdf = sesame_sigdf_from_idats(green, red, index, 0, &err);
    if (!sdf || sdf->n != expected) goto done;
    if (sesame_quality_mask(argv[1], argv[3], &quality, &qn, &err) ||
        sesame_background_mask(argv[1], argv[3], &background, &bn, &err) ||
        qn != expected || bn != expected) goto done;
    buffer = malloc((size_t)expected * 5 * sizeof(double));
    if (!buffer || mkdir(argv[6], 0700)) goto done;
    double *m = buffer, *u = m + expected, *beta = u + expected;
    double *unmasked = beta + expected, *pval = unmasked + expected;
    for (int32_t i = 0; i < expected; ++i) pval[i] = NAN;
    char path[4096];
    int length = snprintf(path, sizeof(path), "%s/native-status.tsv", argv[6]);
    if (length < 0 || (size_t)length >= sizeof(path)) goto done;
    metadata = fopen(path, "wx");
    if (!metadata || fputs("stage\tstatus\tmissing_addresses\trows\n", metadata) < 0)
        goto done;
    const char *stages[] = {"raw", "Q", "QC", "QCD", "QCDP", "QCDPB"};
    for (int stage = 0; stage < 6; ++stage) {
        int code = 0;
        if (stage == 1) code = sesame_prep_quality_mask(sdf, quality, qn, &err);
        if (stage == 2) code = sesame_prep_infer_channel(sdf, 0, 0, &err);
        if (stage == 3) code = sesame_prep_dye_bias_nl(sdf, &err);
        if (stage == 4) {
            code = sesame_poobah_pvals(sdf, background, bn, 1, pval, &err);
            if (!code) code = sesame_prep_poobah(sdf, background, bn, 0.05, 1, &err);
        }
        if (stage == 5) code = sesame_prep_noob(sdf, background, bn, 1, 15, &err);
        if (code || snapshot(argv[6], stages[stage], sdf, pval,
                             m, u, beta, unmasked, &err)) goto done;
        if (fprintf(metadata, "%s\t%u\t%d\t%d\n", stages[stage],
                    (unsigned)sdf->status, sdf->n_addr_missing, sdf->n) < 0) goto done;
    }
    failed = 0;
done:
    if (metadata && fclose(metadata)) failed = 1;
    free(buffer);
    free(quality);
    free(background);
    if (sdf) sesame_sigdf_free(sdf);
    if (index) sesame_index_close(index);
    sesame_idat_free(green);
    sesame_idat_free(red);
    if (failed) fprintf(stderr, "native reference failed: %s\n", err.msg);
    return failed;
}
