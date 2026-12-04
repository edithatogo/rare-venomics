# Within-deposit descriptive comparison. No hypothesis tests or DESeq2 logFCs.
# Source admission, an N1 freeze and actual-device acceptance remain separate.
venomseq_pair_metrics <- function(v1, v2) {
    stopifnot(is.numeric(v1), is.numeric(v2), is.null(dim(v1)), is.null(dim(v2)), length(v1) > 0L,
        length(v1) == length(v2), all(is.finite(v1)), all(is.finite(v2)))
    difference <- v1-v2
    stopifnot(all(is.finite(difference)), all(is.finite(difference^2)))
    reason <- if (length(v1) < 2L) "fewer_than_two_features" else
        if (length(unique(v1)) == 1L || length(unique(v2)) == 1L)
            "constant_vector" else "defined"
    rho <- if (reason == "defined")
        stats::cor(v1, v2, method="spearman", use="all.obs") else NA_real_
    # Fixed numerical-zero tolerance applies only to direction classification.
    s1 <- ifelse(abs(v1) <= 1e-12, 0, sign(v1))
    s2 <- ifelse(abs(v2) <= 1e-12, 0, sign(v2))
    labels <- c("negative", "zero", "positive")
    counts <- as.vector(t(table(factor(s1, levels=-1:1),
        factor(s2, levels=-1:1))))
    names(counts) <- paste("n", rep(labels, each=3L), rep(labels, 3L), sep="_")
    denominator <- sum(s1 != 0 | s2 != 0)
    agreement <- if (denominator > 0L)
        sum(s1 == s2 & s1 != 0) / denominator else NA_real_
    cbind(data.frame(n_genes=length(v1), spearman=rho, spearman_reason=reason,
        direction_agreement=agreement, direction_n=denominator,
        mae=mean(abs(difference)), rmse=sqrt(mean(difference^2)),
        stringsAsFactors=FALSE), as.data.frame(as.list(counts)))
}

venomseq_benchmark <- function(counts, metadata, include_values=FALSE) {
    stopifnot(is.matrix(counts), is.numeric(counts), nrow(counts) > 0L,
        ncol(counts) == 192L, all(is.finite(counts)), all(counts >= 0),
        all(counts == floor(counts)), all(counts <= 2^53),
        is.logical(include_values), length(include_values) == 1L,
        !is.na(include_values))
    features <- rownames(counts)
    assays <- colnames(counts)
    stopifnot(!is.null(features), !is.null(assays), !anyNA(features),
        !anyNA(assays), all(nzchar(features)), all(nzchar(assays)),
        all(assays == trimws(assays)),
        !anyDuplicated(features), !anyDuplicated(assays),
        is.data.frame(metadata), nrow(metadata) == 192L,
        ncol(metadata) == 4L, !anyDuplicated(names(metadata)),
        setequal(names(metadata), c("assay_id", "plate", "time_h", "treatment")),
        !anyNA(metadata), is.character(metadata$assay_id),
        is.character(metadata$plate), is.character(metadata$treatment),
        is.numeric(metadata$time_h), !anyDuplicated(metadata$assay_id),
        all(nzchar(metadata$assay_id)), all(nzchar(metadata$treatment)),
        all(metadata$assay_id == trimws(metadata$assay_id)),
        all(metadata$treatment == trimws(metadata$treatment)),
        setequal(assays, metadata$assay_id),
        all(metadata$plate %in% c("V1", "V2")),
        all(metadata$time_h %in% c(6, 24, 36)))
    numeric_ids <- grepl("^[0-9]+$", features)
    ercc_ids <- grepl("^ERCC-[0-9]{5}$", features)
    stopifnot(all(numeric_ids | ercc_ids), any(numeric_ids))
    venoms <- sort(setdiff(unique(metadata$treatment), c("Water", "Untreated")),
        method="radix")
    stopifnot(length(venoms) == 25L)
    for (plate in c("V1", "V2")) for (time in c(6, 24, 36)) {
        block <- metadata$treatment[metadata$plate == plate & metadata$time_h == time]
        stopifnot(length(block) == 32L, sum(block == "Water") == 4L,
            sum(block == "Untreated") == 3L,
            all(vapply(venoms, function(v) sum(block == v), integer(1)) == 1L))
    }

    # Named joins and canonical output order make input permutations immaterial.
    assays <- sort(assays, method="radix")
    metadata <- metadata[match(assays, metadata$assay_id), , drop=FALSE]
    y <- counts[numeric_ids, assays, drop=FALSE]
    y <- y[order(rownames(y), method="radix"), , drop=FALSE]
    library_totals <- colSums(y)
    stopifnot(all(is.finite(library_totals)), all(library_totals > 0),
        all(library_totals <= 2^53))
    # A true integer sum of 2^53+1 can round to 2^53; check boundary columns exactly.
    for (j in which(library_totals == 2^53)) {
        remaining <- 2^53
        for (value in y[, j]) {
            stopifnot(value <= remaining)
            remaining <- remaining-value
        }
    }
    # All numeric IDs contribute to totals before filtering. Symbols are not used.
    cpm <- sweep(y, 2L, library_totals, "/") * 1e6
    keep <- rowSums(cpm >= 1) >= 2L
    stopifnot(any(keep))
    expression <- log2(1 + cpm[keep, , drop=FALSE])
    feature_ids <- rownames(expression)
    metrics <- vector("list", 150L)
    contrasts <- if (include_values)
        array(NA_real_, c(length(feature_ids), 2L, 150L),
            dimnames=list(feature_ids, c("V1", "V2"), NULL)) else NULL
    index <- 0L
    for (control in c("Water", "Untreated")) for (time in c(6, 24, 36)) {
        baseline <- lapply(c("V1", "V2"), function(plate) {
            ids <- metadata$assay_id[metadata$plate == plate &
                metadata$time_h == time & metadata$treatment == control]
            rowMeans(expression[, ids, drop=FALSE])
        })
        for (venom in venoms) {
            delta <- lapply(seq_along(baseline), function(p) {
                id <- metadata$assay_id[metadata$plate == c("V1", "V2")[p] &
                    metadata$time_h == time & metadata$treatment == venom]
                expression[, id] - baseline[[p]]
            })
            index <- index + 1L
            metrics[[index]] <- cbind(data.frame(treatment=venom, time_h=time,
                control=control, stringsAsFactors=FALSE),
                venomseq_pair_metrics(delta[[1L]], delta[[2L]]),
                data.frame(no_change_spearman=NA_real_,
                    no_change_spearman_reason="constant_zero_reference",
                    no_change_mae_v1=mean(abs(delta[[1L]])),
                    no_change_rmse_v1=sqrt(mean(delta[[1L]]^2)),
                    no_change_mae_v2=mean(abs(delta[[2L]])),
                    no_change_rmse_v2=sqrt(mean(delta[[2L]]^2)),
                    stringsAsFactors=FALSE))
            if (include_values) contrasts[, , index] <- cbind(delta[[1L]], delta[[2L]])
        }
    }
    result <- list(metrics=do.call(rbind, metrics),
        manifest=list(scope="within_deposit_descriptive", scientific_acceptance=FALSE,
            input_features=nrow(counts), numeric_features=sum(numeric_ids),
            ercc_features=sum(ercc_ids), assays=192L,
            retained_features=length(feature_ids), venom_time_pairs=75L,
            comparison_rows=150L, normalization="log2(1+CPM)",
            filter="CPM>=1 in at least 2 of 192 assays", direction_zero_tolerance=1e-12),
        feature_ids=feature_ids)
    if (include_values) {
        result$library_totals <- library_totals
        result$log_expression <- expression
        result$contrasts <- contrasts
    }
    result
}
