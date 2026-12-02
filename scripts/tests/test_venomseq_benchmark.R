#!/usr/bin/env Rscript
# Base-R arithmetic and rejection checks on invented data only.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args) <= 1L)
source(if (length(args)) args[1L] else "scripts/venomseq_benchmark.R")
close <- function(actual, expected) {
    stopifnot(isTRUE(all.equal(actual, expected, tolerance=1e-12,
        check.attributes=FALSE)))
}
rejected_cases <- 0L
rejected <- function(expr) {
    failed <- FALSE
    tryCatch(force(expr), error=function(e) failed <<- TRUE)
    stopifnot(failed)
    rejected_cases <<- rejected_cases + 1L
}

# Every plate/time block has an independently specified 25/4/3 composition.
blocks <- list()
for (plate in c("V1", "V2")) for (t in seq_along(c(6, 24, 36))) {
    j <- 1:32
    blocks[[length(blocks)+1L]] <- data.frame(
        assay_id=paste0(plate, LETTERS[(j-1L) %% 8L+1L],
            (j-1L) %/% 8L+1L+4L*(t-1L)), plate=plate,
        time_h=c(6, 24, 36)[t],
        treatment=c(sprintf("synthetic-v%02d", 1:25), rep("Water", 4L),
            rep("Untreated", 3L)), stringsAsFactors=FALSE)
}
metadata <- do.call(rbind, blocks)
counts <- matrix(rep(c(1, 3, 7, 999989, 0, 0, 12345), 192L), nrow=7L,
    dimnames=list(c(as.character(1:6), "ERCC-00001"), metadata$assay_id))
counts[1:4, "V1A1"] <- c(3, 1, 7, 999989)
counts[1:4, "V2A1"] <- c(7, 1, 3, 999989)
# A singleton count contributes to this library total even though it is filtered.
counts["5", "V2A12"] <- 2
result <- venomseq_benchmark(counts, metadata, include_values=TRUE)
stopifnot(nrow(result$metrics) == 150L, identical(result$feature_ids, as.character(1:4)),
    identical(dim(result$contrasts), c(4L, 2L, 150L)),
    result$manifest$numeric_features == 6L, result$manifest$ercc_features == 1L,
    !result$manifest$scientific_acceptance,
    all(is.na(result$metrics$no_change_spearman)))
close(result$library_totals["V1A1"], 1000000)
close(result$library_totals["V2A12"], 1000002)
close(result$log_expression["1", "V2A12"], log2(1+500000/500001))
close(result$log_expression[1:3, "V1B4"], c(1, 2, 3))
index <- which(result$metrics$treatment == "synthetic-v01" &
    result$metrics$time_h == 6 & result$metrics$control == "Water")
stopifnot(length(index) == 1L)
close(result$contrasts[, "V1", index], c(1, -1, 0, 0))
close(result$contrasts[, "V2", index], c(2, -1, -1, 0))
# Hand calculation: ranks (4,1,2.5,2.5) and (4,1.5,1.5,3), rho=5/6.
m <- result$metrics[index, ]
close(m$spearman, 5/6)
close(m$direction_agreement, 2/3)
stopifnot(m$direction_n == 3L, m$n_negative_negative == 1L,
    m$n_positive_positive == 1L, m$n_zero_negative == 1L, m$n_zero_zero == 1L)
close(m$mae, .5)
close(m$rmse, sqrt(.5))
close(m$no_change_mae_v1, .5)
close(m$no_change_rmse_v1, sqrt(.5))
close(m$no_change_mae_v2, 1)
close(m$no_change_rmse_v2, sqrt(1.5))

# Permuting all named axes cannot alter the canonical outputs.
set.seed(20261202L)
permuted <- venomseq_benchmark(counts[sample(7L), sample(192L)],
    metadata[sample(192L), c("treatment", "plate", "assay_id", "time_h")], TRUE)
stopifnot(identical(result, permuted))
ercc_changed <- counts
ercc_changed["ERCC-00001", ] <- 1e12
stopifnot(identical(result, venomseq_benchmark(ercc_changed, metadata, TRUE)))

# Changing one water control alters only that plate/time and Water branch.
water_changed <- counts
water_changed[1:4, "V1B4"] <- c(3, 1, 7, 999989)
water <- venomseq_benchmark(water_changed, metadata, TRUE)
unaffected <- result$metrics$control != "Water" | result$metrics$time_h != 6
stopifnot(identical(result$contrasts[, "V2", ], water$contrasts[, "V2", ]),
    identical(result$contrasts[, , unaffected], water$contrasts[, , unaffected]))
close(water$contrasts[, "V1", index], c(.75, -.75, 0, 0))
untreated_changed <- counts
untreated_changed[1:4, "V2F4"] <- c(3, 1, 7, 999989)
untreated <- venomseq_benchmark(untreated_changed, metadata, TRUE)
primary <- result$metrics$control == "Water"
stopifnot(identical(result$contrasts[, , primary], untreated$contrasts[, , primary]))
other_time <- counts
other_time[1:4, "V1A5"] <- c(3, 1, 7, 999989)
time_changed <- venomseq_benchmark(other_time, metadata, TRUE)
unchanged <- result$metrics$time_h != 24 | result$metrics$treatment != "synthetic-v01"
stopifnot(identical(result$contrasts[, , unchanged], time_changed$contrasts[, , unchanged]))

# Undefined and numerical-zero cases stay explicit, with no zero-correlation fill.
zero <- venomseq_pair_metrics(c(0, 0, 0), c(0, 0, 0))
stopifnot(is.na(zero$spearman), zero$spearman_reason == "constant_vector",
    is.na(zero$direction_agreement), zero$direction_n == 0L,
    zero$n_zero_zero == 3L, zero$mae == 0, zero$rmse == 0)
single <- venomseq_pair_metrics(1, -1)
stopifnot(is.na(single$spearman), single$spearman_reason == "fewer_than_two_features",
    single$direction_agreement == 0, single$direction_n == 1L)
tolerance <- venomseq_pair_metrics(c(1e-12, -1e-12, 2e-12), c(0, 0, -2e-12))
stopifnot(tolerance$n_zero_zero == 2L, tolerance$n_positive_negative == 1L,
    tolerance$direction_n == 1L, tolerance$direction_agreement == 0)
negative <- venomseq_pair_metrics(c(-1, 0, 1), c(1, 0, -1))
close(negative$spearman, -1)
one_feature <- counts
one_feature[1:6, ] <- 0
one_feature["1", ] <- 1
one <- venomseq_benchmark(one_feature, metadata)
stopifnot(identical(one$feature_ids, "1"), all(is.na(one$metrics$spearman)),
    all(one$metrics$spearman_reason == "fewer_than_two_features"),
    is.null(one$contrasts), is.null(one$log_expression), is.null(one$library_totals))

# Trust-boundary failures: values, named axes, complete design, and empty mask.
for (value in c(NA_real_, NaN, Inf, -1, .5, 2^53+2)) {
    bad <- counts
    bad[1L, 1L] <- value
    rejected(venomseq_benchmark(bad, metadata))
}
for (values in list(c(2^53, 2^53), c(2^53, 1))) {
    bad <- counts
    bad[1:6, 1L] <- c(values, 0, 0, 0, 0)
    rejected(venomseq_benchmark(bad, metadata))
}
boundary <- counts
boundary[1:6, 1L] <- c(2^53, 0, 0, 0, 0, 0)
close(venomseq_benchmark(boundary, metadata, TRUE)$library_totals["V1A1"], 2^53)
for (value in c("", NA_character_, "symbol", "ERCC-1234", "1")) {
    bad <- counts
    rownames(bad)[2L] <- value
    rejected(venomseq_benchmark(bad, metadata))
}
bad <- counts
bad[1:6, 1L] <- 0
rejected(venomseq_benchmark(bad, metadata))
bad <- counts
colnames(bad)[2L] <- colnames(bad)[1L]
rejected(venomseq_benchmark(bad, metadata))
bad <- counts
colnames(bad) <- NULL
rejected(venomseq_benchmark(bad, metadata))
bad <- counts
rownames(bad) <- NULL
rejected(venomseq_benchmark(bad, metadata))
rejected(venomseq_benchmark(counts[, -1L], metadata))
rejected(venomseq_benchmark(counts, metadata[-1L, ]))
rejected(venomseq_benchmark(matrix(as.character(counts), nrow=7L,
    dimnames=dimnames(counts)), metadata))
for (field in c("assay_id", "plate", "time_h", "treatment")) {
    bad <- metadata
    bad[[field]][1L] <- NA
    rejected(venomseq_benchmark(counts, bad))
}
for (change in list(c("assay_id", "absent"), c("assay_id", metadata$assay_id[2L]),
    c("plate", "V3"), c("treatment", "synthetic-v02"), c("treatment", "unknown"))) {
    bad <- metadata
    bad[[change[1L]]][1L] <- change[2L]
    rejected(venomseq_benchmark(counts, bad))
}
for (pad in c(" leading", "trailing ")) {
    bad_counts <- counts
    bad <- metadata
    bad$assay_id[1L] <- pad
    colnames(bad_counts)[1L] <- pad
    rejected(venomseq_benchmark(bad_counts, bad))
    bad <- metadata
    bad$treatment[bad$treatment == "synthetic-v01"] <- pad
    rejected(venomseq_benchmark(counts, bad))
}
bad <- metadata
bad$time_h[1L] <- 48
rejected(venomseq_benchmark(counts, bad))
bad <- metadata
bad$treatment[bad$assay_id == "V1B4"] <- "Untreated"
rejected(venomseq_benchmark(counts, bad))
bad <- diag(1, 192L)
dimnames(bad) <- list(as.character(1:192), metadata$assay_id)
rejected(venomseq_benchmark(bad, metadata))
rejected(venomseq_pair_metrics(c(1, NA), c(1, 2)))
rejected(venomseq_pair_metrics(c(1, 2), 1))
rejected(venomseq_pair_metrics(matrix(1:4, nrow=2L), matrix(1:4, nrow=2L)))
rejected(venomseq_pair_metrics(1e200, -1e200))
cat("Synthetic VenomSeq benchmark checks passed; ", rejected_cases,
    " rejected cases; R ", as.character(getRversion()), ". No scientific acceptance.\n", sep="")
print(sessionInfo())
