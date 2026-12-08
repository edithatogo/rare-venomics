# Numeric-only adapter for the pinned R SeSAMe reference, invented inputs.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L) quit(status = 64L)
if (as.character(packageVersion("sesame")) != "1.28.1") quit(status = 78L)
q <- tryCatch(
    suppressWarnings(sesame:::readIDAT(args[[1]]))$Quants,
    error = function(e) {
        message("reader_error: ", conditionMessage(e))
        quit(status = 1L)
    }
)
required <- c("Mean", "SD", "NBeads")
if (!is.matrix(q) || nrow(q) == 0L || is.null(rownames(q)) ||
    !all(required %in% colnames(q))) quit(status = 65L)
values <- q[, required, drop = FALSE]
if (anyNA(values) || any(!is.finite(values)) ||
    any(values != trunc(values))) quit(status = 65L)
writeLines(sprintf("%s\t%d\t%d\t%d",
                   rownames(q), q[, "Mean"], q[, "SD"], q[, "NBeads"]))
