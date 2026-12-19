#!/usr/bin/env Rscript
# Stage-fed synthetic oracle. Numerical functions remain the pinned originals.
# Retrieval adapters expose only the fixture's background and control metadata.
args <- commandArgs(trailingOnly=TRUE)
if (length(args) != 3L) {
    stop("usage: sesame_stage_reference.R R_SOURCE INPUT_TSV OUTPUT_TSV")
}
r_source <- normalizePath(args[1L], mustWork=TRUE)
input <- normalizePath(args[2L], mustWork=TRUE)
output <- args[3L]
stopifnot(!file.exists(output), getRversion() == "4.5.2",
    Sys.getenv("OPENBLAS_NUM_THREADS") == "1",
    Sys.getenv("OMP_NUM_THREADS") == "1",
    packageVersion("MASS") == "7.3.66",
    packageVersion("preprocessCore") == "1.72.0",
    packageVersion("dplyr") == "1.2.1",
    packageVersion("stringr") == "1.6.0",
    packageVersion("stringi") == "1.8.7")
suppressPackageStartupMessages(library(methods))
suppressPackageStartupMessages(library(preprocessCore))
suppressPackageStartupMessages(library(dplyr))
suppressPackageStartupMessages(library(stringr))
options(warn=1)
invisible(Sys.setlocale("LC_COLLATE", "C"))
# The workflow verifies complete source files against reference-sources.json
# at revision 8b1fcfaed89b28e0def8b031a81611a0a770053c before/after execution.
for (name in c("readIDAT.R", "sesame.R", "SigDFMethods.R", "mask.R", "QC.R",
    "channel_inference.R", "dye_bias.R", "detection.R", "background.R", "open.R")) {
    source(file.path(r_source, name), local=.GlobalEnv, encoding="UTF-8")
}
rows <- read.delim(input, stringsAsFactors=FALSE, check.names=FALSE,
    quote="", comment.char="", na.strings="NA")
stopifnot(identical(names(rows), c("case", "stage", "threshold", "offset",
    "probe_id", "channel", "mask", "background_excluded", "negative_control",
    "mg", "mr", "ug", "ur")), nrow(rows) > 0L,
    all(rows$stage %in% c("D", "L", "P", "B")),
    all(rows$channel %in% c("G", "R", "2")),
    all(rows$mask %in% 0:1), all(rows$background_excluded %in% 0:1),
    all(rows$negative_control %in% 0:1), !anyNA(rows$probe_id),
    all(nzchar(rows$probe_id)), !anyNA(rows$case), all(nzchar(rows$case)))
for (name in c("mg", "mr", "ug", "ur")) {
    stopifnot(all(is.na(rows[[name]]) |
        is.finite(rows[[name]]) & rows[[name]] >= 0))
}
numeric_text <- function(value) {
    stopifnot(all(is.na(value) | is.finite(value)))
    answer <- sprintf("%.17g", value)
    answer[is.na(value)] <- "NA"
    answer
}
cache_name <- "KYCG.EPIC.Mask.20261219"
metadata <- data.frame(Title=cache_name,
    Description="KYCG categorical database holding synthetic fixture metadata")
sesameDataList <- function(keyword=NULL, full=FALSE) {
    stopifnot(is.null(keyword) || identical(keyword, "KYCG"))
    metadata
}
sesameDataHas <- function(name) {
    stopifnot(is.character(name), length(name) == 1L)
    name %in% c(cache_name, "EPIC.address")
}
sesameDataGet <- function(name) {
    stopifnot(is.character(name), length(name) == 1L)
    if (identical(name, cache_name)) return(mask_db)
    if (identical(name, "EPIC.address")) {
        # An absent control table selects the native empty-control fallback.
        return(list(controls=if (nrow(control_db) == 0L) NULL else control_db))
    }
    stop("undeclared metadata request")
}
expected_errors <- c("d_singular", "b_constant_bg", "b_constant_ib")
results <- list()
for (case in unique(rows$case)) {
    d <- rows[rows$case == case, , drop=FALSE]
    stopifnot(!anyDuplicated(d$probe_id), length(unique(d$stage)) == 1L,
        length(unique(d$threshold)) == 1L, length(unique(d$offset)) == 1L,
        is.finite(d$threshold[1L]), d$threshold[1L] > 0,
        d$threshold[1L] <= 1, is.finite(d$offset[1L]), d$offset[1L] >= 0)
    mask_db <- list(M_nonuniq=d$probe_id[d$background_excluded == 1L])
    controls_idx <- grep("^ctl_[0-9]+$", d$probe_id)
    control_db <- data.frame(
        Address=as.integer(sub("^ctl_", "", d$probe_id[controls_idx])),
        Type=ifelse(d$negative_control[controls_idx] == 1L,
            "NEGATIVE", "OTHER"), stringsAsFactors=FALSE)
    sdf <- SigDF(data.frame(Probe_ID=d$probe_id, MG=d$mg, MR=d$mr,
        UG=d$ug, UR=d$ur, col=factor(d$channel, levels=c("G", "R", "2")),
        mask=as.logical(d$mask)), platform="EPIC")
    stopifnot(setequal(backgroundMask("EPIC"), mask_db$M_nonuniq))
    # Verify native selection before comparing mathematics.
    native_negative <- negControls(sdf)
    stopifnot(identical(unname(native_negative$G),
        unname(d$ug[d$negative_control == 1L])),
        identical(unname(native_negative$R),
        unname(d$ur[d$negative_control == 1L])))
    pvals <- rep(NA_real_, nrow(d))
    result <- tryCatch({
        if (d$stage[1L] == "D") {
            corrected <- dyeBiasNL(sdf)
        } else if (d$stage[1L] == "L") {
            corrected <- dyeBiasL(sdf)
        } else if (d$stage[1L] == "P") {
            pvals <- pOOBAH(sdf, return.pval=TRUE,
                combine.neg=TRUE, pval.threshold=d$threshold[1L])
            corrected <- pOOBAH(sdf, combine.neg=TRUE,
                pval.threshold=d$threshold[1L])
        } else {
            corrected <- noob(sdf, combine.neg=TRUE, offset=d$offset[1L])
        }
        list(sdf=corrected, status="ok")
    }, error=function(error) list(sdf=sdf, status="error"))
    stopifnot(identical(result$status == "error", case %in% expected_errors),
        identical(result$sdf$Probe_ID, d$probe_id))
    corrected <- result$sdf
    results[[length(results) + 1L]] <- data.frame(case=case,
        stage=d$stage, probe_id=d$probe_id, status=result$status,
        mg=numeric_text(corrected$MG), mr=numeric_text(corrected$MR),
        ug=numeric_text(corrected$UG), ur=numeric_text(corrected$UR),
        mask=as.integer(corrected$mask),
        beta=numeric_text(getBetas(corrected)),
        unmasked_beta=numeric_text(getBetas(corrected, mask=FALSE)),
        detection_p=numeric_text(pvals))
}
answer <- do.call(rbind, results)
stopifnot(nrow(answer) == nrow(rows),
    identical(answer$case, rows$case),
    identical(answer$probe_id, rows$probe_id))
write.table(answer, output, sep="\t", row.names=FALSE, quote=FALSE, na="NA")
cat("stage_fed_synthetic_reference_complete\t", nrow(answer), "\n", sep="")
