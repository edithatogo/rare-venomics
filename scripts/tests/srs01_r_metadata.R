# Observe metadata actually exposed by the pinned R SeSAMe reader.
# These are invented inputs only; absence of a field is not a parity result.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 1L,
          as.character(packageVersion("sesame")) == "1.28.1")
hex <- function(value) {
    paste(sprintf("%02x", as.integer(charToRaw(enc2utf8(value)))), collapse = "")
}
truth <- matrix(c("t1", "scan", "p1", "c1", "v1",
                  "t2", "scan", "p2", "c2", "v2"),
                nrow = 2L, byrow = TRUE)
cat("fixture\tbarcode_state\tbarcode_hex\tbarcode_match\truninfo_state\truninfo_hex\tfull_records_match\n")
for (n in c(127L, 128L, 255L, 256L)) {
    name <- sprintf("metadata_%d.idat", n)
    value <- suppressWarnings(sesame:::readIDAT(file.path(args[[1L]], name)))
    q <- value$Quants
    stopifnot(identical(rownames(q), c("11", "23", "41")),
              all(q[, "Mean"] == c(0, 32768, 65535)),
              all(q[, "SD"] == c(1, 256, 65535)),
              all(q[, "NBeads"] == c(0, 3, 255)))
    barcode <- value[["Barcode"]]
    if (is.null(barcode)) {
        barcode_fields <- c("not_exposed", "-", "unsupported")
    } else if (is.character(barcode) && length(barcode) == 1L && !is.na(barcode)) {
        barcode_fields <- c("present", hex(barcode),
                            tolower(as.character(identical(barcode, strrep("A", n)))))
    } else {
        barcode_fields <- c("unsupported_shape", "-", "unsupported")
    }
    run <- value[["RunInfo"]]
    if (is.null(run)) {
        run_fields <- c("not_exposed", "-", "unsupported")
    } else if (is.matrix(run) && is.character(run) && !anyNA(run)) {
        encoded <- vapply(seq_len(nrow(run)), function(i) {
            paste(vapply(run[i, ], hex, character(1)), collapse = ",")
        }, character(1))
        exact <- identical(dim(run), dim(truth)) && all(run == truth)
        run_fields <- c("matrix", paste(encoded, collapse = ";"),
                        tolower(as.character(exact)))
    } else {
        run_fields <- c("unsupported_shape", "-", "unsupported")
    }
    cat(paste(c(name, barcode_fields, run_fields), collapse = "\t"), "\n", sep = "")
}
