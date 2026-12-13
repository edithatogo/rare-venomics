/* A bounded adapter to the unchanged public SeSAMe C APIs; no mapping math. */
#include "sesame.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int number(const char *text, double *out) {
    char *end = NULL;
    if (strcmp(text, "NA") == 0) { *out = NAN; return 1; }
    *out = strtod(text, &end);
    return end != text && *end == '\0' && isfinite(*out) && *out >= 0 && *out <= 1;
}

static void emit(FILE *out, const char *method, const char *id, int sample, double value) {
    fprintf(out, "%s\t%s\t%s\t", method, id, sample == 0 ? "A" : "B");
    if (isnan(value)) fprintf(out, "NA\n");
    else fprintf(out, "%.17g\n", value);
}

int main(int argc, char **argv) {
    sesame_err_t error = {0};
    sesame_index_t *source = NULL, *target = NULL;
    FILE *input = NULL, *output = NULL;
    double values[16], *lifted = NULL, *collapsed = NULL;
    char **prefixes = NULL;
    int32_t groups = 0;
    int result = 1;
    char line[512], id[128], a[64], b[64], extra[2];
    if (argc != 5) { fprintf(stderr, "source.ordering target.ordering values.tsv output.tsv\n"); return 2; }
    source = sesame_index_open(argv[1], &error);
    target = sesame_index_open(argv[2], &error);
    if (!source || !target || sesame_index_nprobes(source) != 8 || sesame_index_nprobes(target) != 6) goto done;
    input = fopen(argv[3], "r");
    if (!input || !fgets(line, sizeof line, input) || strcmp(line, "Probe_ID\tA\tB\n")) goto done;
    for (int row = 0; row < 8; row++) {
        if (!fgets(line, sizeof line, input) || !strchr(line, '\n')) goto done;
        line[strcspn(line, "\n")] = '\0';
        if (sscanf(line, "%127[^\t]\t%63[^\t]\t%63[^\t]%1s", id, a, b, extra) != 3 ||
            strcmp(id, sesame_index_probe_id(source, row)) ||
            !number(a, &values[row]) || !number(b, &values[8 + row])) goto done;
    }
    if (fgets(line, sizeof line, input)) goto done;
    if (sesame_liftover_betas("EPICv2", source, "EPIC", target, values, 2, &lifted, &error) != SESAME_OK) goto done;
    if (sesame_betas_collapse_prefix(source, values, 2, &collapsed, &prefixes, &groups, &error) != SESAME_OK) goto done;
    if (groups != 5) goto done;
    output = fopen(argv[4], "wx");
    if (!output) goto done;
    fprintf(output, "method\ttarget_id\tassay_id\tvalue\n");
    for (int row = 0; row < 6; row++)
        for (int sample = 0; sample < 2; sample++)
            emit(output, "first_source_row", sesame_index_probe_id(target, row), sample, lifted[sample * 6 + row]);
    for (int row = 0; row < groups; row++)
        for (int sample = 0; sample < 2; sample++)
            emit(output, "mean_observed", prefixes[row], sample, collapsed[sample * groups + row]);
    if (ferror(output)) goto done;
    result = 0;
done:
    if (input) fclose(input);
    if (output && fclose(output)) result = 1;
    if (prefixes) { for (int row = 0; row < groups; row++) free(prefixes[row]); free(prefixes); }
    free(lifted); free(collapsed);
    sesame_index_close(source); sesame_index_close(target);
    if (result) fprintf(stderr, "synthetic C adapter rejected input or failed: %s\n", error.msg);
    return result;
}
