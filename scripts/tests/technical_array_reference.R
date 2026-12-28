#!/usr/bin/env Rscript
# Execute unchanged pinned R readers and preprocessing on explicit public inputs.
# All per-probe outputs are private qualification artifacts, never release data.
args <- commandArgs(trailingOnly=TRUE)
if (length(args) != 7L) {
    stop(paste("usage: technical_array_reference.R PLATFORM GREEN RED",
        "ORDERING MASK_TSV R_SOURCE OUTPUT"))
}
platform <- args[1L]
green_path <- normalizePath(args[2L], mustWork=TRUE)
red_path <- normalizePath(args[3L], mustWork=TRUE)
ordering_path <- normalizePath(args[4L], mustWork=TRUE)
mask_path <- normalizePath(args[5L], mustWork=TRUE)
r_source <- normalizePath(args[6L], mustWork=TRUE)
output <- args[7L]
stopifnot(platform %in% c("EPIC", "EPICv2", "HM450"), getRversion() == "4.5.2",
    Sys.getenv("OPENBLAS_NUM_THREADS") == "1", Sys.getenv("OMP_NUM_THREADS") == "1",
    !file.exists(output), nzchar(Sys.getenv("R_LIBS_USER")))
stopifnot(packageVersion("preprocessCore") == "1.72.0",
    packageVersion("MASS") == "7.3.66", packageVersion("dplyr") == "1.2.1",
    packageVersion("stringr") == "1.6.0", packageVersion("stringi") == "1.8.7",
    normalizePath(find.package("preprocessCore")) ==
        file.path(normalizePath(Sys.getenv("R_LIBS_USER")), "preprocessCore"))
if (!dir.create(output, recursive=TRUE)) stop("cannot create new output")
options(warn=1)
invisible(Sys.setlocale("LC_COLLATE", "C"))
suppressPackageStartupMessages(library(methods))
suppressPackageStartupMessages(library(preprocessCore))
suppressPackageStartupMessages(library(dplyr))
suppressPackageStartupMessages(library(stringr))

# The parent checks these complete original files against reference-sources.json
# at 8b1fcfaed89b28e0def8b031a81611a0a770053c before and after execution.
for (name in c("readIDAT.R", "sesame.R", "SigDFMethods.R", "mask.R", "QC.R",
    "channel_inference.R", "dye_bias.R", "detection.R", "background.R", "open.R")) {
    source(file.path(r_source, name), local=.GlobalEnv, encoding="UTF-8")
}

read_tsv <- function(path, classes) {
    con <- if (grepl("\\.gz$", path)) gzfile(path, "rt") else file(path, "rt")
    on.exit(close(con))
    read.delim(con, colClasses=classes, check.names=FALSE,
        stringsAsFactors=FALSE, quote="", comment.char="", na.strings="NA")
}
write_tsv <- function(value, name) {
    write.table(value, file.path(output, name), sep="\t", quote=FALSE,
        row.names=FALSE, na="NA", fileEncoding="UTF-8")
}
numeric_text <- function(value) {
    stopifnot(is.numeric(value), all(is.na(value) | is.finite(value)))
    result <- sprintf("%.17g", value)
    result[is.na(value)] <- "NA"
    result
}

ordering <- read_tsv(ordering_path,
    c("character", "integer", "integer", "character"))
stopifnot(identical(names(ordering), c("Probe_ID", "M", "U", "col")),
    nrow(ordering) > 0L, !anyNA(ordering$Probe_ID),
    all(nzchar(ordering$Probe_ID)), !anyDuplicated(ordering$Probe_ID),
    all(ordering$col %in% c("2", "G", "R")),
    all(is.na(ordering$M) | ordering$M > 0L),
    all(is.na(ordering$U) | ordering$U > 0L))
ids <- ordering$Probe_ID
decoded <- read_tsv(mask_path, c(Probe_ID="character"))
stopifnot(names(decoded)[1L] == "Probe_ID", identical(decoded$Probe_ID, ids))
decoded <- decoded[, -1L, drop=FALSE]
stopifnot(nrow(decoded) == length(ids), ncol(decoded) > 0L,
    !anyDuplicated(names(decoded)), all(nzchar(names(decoded))),
    all(vapply(decoded, function(x) all(x %in% c(0L, 1L)), logical(1))))
mask_db <- lapply(decoded, function(bits) ids[bits == 1L])
write_tsv(data.frame(track=names(mask_db), rows=length(ids),
    marked=vapply(mask_db, length, integer(1))), "input-mask-tracks.tsv")

# This cache key is an adapter identifier, not a claimed sesameData release.
# Only retrieval is adapted; mask selection and numerical functions are native.
cache_name <- sprintf("KYCG.%s.Mask.20261214", platform)
metadata <- data.frame(Title=cache_name,
    Description="KYCG categorical database holding declared pinned mask tracks",
    stringsAsFactors=FALSE)
sesameDataList <- function(keyword=NULL, full=FALSE) {
    stopifnot(is.null(keyword) || identical(keyword, "KYCG"),
        is.logical(full), length(full) == 1L)
    metadata
}
sesameDataGet <- function(name) {
    stopifnot(is.character(name), identical(name, cache_name))
    mask_db
}
sesameDataHas <- function(name) {
    stopifnot(is.character(name))
    name == cache_name
}
q_tracks <- recommendedMaskNames(platform)
stopifnot(all(q_tracks %in% names(mask_db)))
q_ids <- getMask(platform)
background_ids <- unique(backgroundMask(platform))
stopifnot(length(q_ids) > 0L, length(background_ids) > 0L,
    all(q_ids %in% ids), all(background_ids %in% ids))
writeLines(q_tracks, file.path(output, "q-track-names.txt"), useBytes=TRUE)
writeLines(q_ids, file.path(output, "q-mask-ids.txt"), useBytes=TRUE)
writeLines(background_ids, file.path(output, "background-mask-ids.txt"), useBytes=TRUE)

# The explicit platform bypasses only autodetection/cache access, as in the
# qualified HM450 source reference. readIDAT and chipAddressToSignal are intact.
green <- readIDAT(green_path)
red <- readIDAT(red_path)
address_ids <- rownames(green$Quants)
stopifnot(length(address_ids) > 0L, !anyNA(address_ids),
    !anyDuplicated(address_ids), identical(address_ids, rownames(red$Quants)),
    all(c("Mean", "NBeads") %in% colnames(green$Quants)),
    all(c("Mean", "NBeads") %in% colnames(red$Quants)))
dm <- cbind(G=green$Quants[, "Mean"], R=red$Quants[, "Mean"],
    GN=green$Quants[, "NBeads"], RN=red$Quants[, "NBeads"])
stopifnot(identical(rownames(dm), address_ids), all(is.finite(dm)), all(dm >= 0))
attr(dm, "platform") <- platform
writeLines(address_ids, file.path(output, "original-address-ids.txt"), useBytes=TRUE)
for (column in colnames(dm)) {
    writeBin(as.double(dm[, column]),
        file.path(output, paste0("original-", column, ".f64")),
        size=8L, endian="little")
}
manifest <- ordering
# Published C ordering spells type-II channel as 2; the R manifest uses NA.
# This is representation conversion of the declared design, not inference.
manifest$col[manifest$col == "2"] <- NA_character_
sdf <- chipAddressToSignal(dm, manifest, min_beads=NULL)
attr(sdf, "platform") <- platform
stopifnot(identical(sdf$Probe_ID, ids), !any(sdf$mask),
    identical(as.character(sdf$col), ordering$col))
writeLines(ids, file.path(output, "probe-ids.txt"), useBytes=TRUE)

control_ids <- ids[grepl("^ctl", ids)]
negative_ids <- ids[grepl("negative", tolower(ids))]
writeLines(control_ids, file.path(output, "control-row-ids.txt"), useBytes=TRUE)
writeLines(negative_ids, file.path(output, "negative-row-ids.txt"), useBytes=TRUE)
writeLines(c(
    "reference_mode=unchanged_source_functions_not_installed_sesame_package",
    "source_revision=8b1fcfaed89b28e0def8b031a81611a0a770053c",
    paste0("platform=", platform),
    "input_reader=unchanged_readIDAT_paired_explicit_matrix",
    "source_manifest_typeII_representation=2_to_NA_only",
    "min_beads=NULL",
    paste0("local_mask_cache_key=", cache_name),
    "mask_object_origin=declared_all_track_table_not_native_sesameData_object",
    "Q=qualityMask_default_recommended_tracks",
    "C=inferInfiniumIChannel_switch_failed_FALSE_mask_failed_FALSE",
    "D=dyeBiasNL_default_mask_TRUE",
    "P=pOOBAH_combine.neg_TRUE_pval.threshold_0.05",
    "B=noob_combine.neg_TRUE_offset_15",
    "detection_p=calculated_on_QCD_then_retained_through_QCDP_and_QCDPB",
    "signalMU_mask_FALSE=getBetas_mask_TRUE_and_FALSE",
    "numeric_exchange=roundtrip_17_digit_binary64_NA_literal",
    "controls_attribute=unchanged_chipAddressToSignal_no_injected_controls",
    "negative_pool=unchanged_negControls_full_row_ID_then_native_fallback",
    "raw_original_channel_values=f64_little_endian_G_R_GN_RN",
    "OPENBLAS_NUM_THREADS=1", "OMP_NUM_THREADS=1"
), file.path(output, "adapter-scope.txt"), useBytes=TRUE)

summaries <- list()
pool_summaries <- list()
emit <- function(stage, current, detection_p) {
    stopifnot(identical(current$Probe_ID, ids),
        identical(names(detection_p), ids), !anyNA(current$mask),
        all(as.character(current$col) %in% c("2", "G", "R")))
    mu <- signalMU(current, mask=FALSE)
    beta <- getBetas(current)
    unmasked <- getBetas(current, mask=FALSE)
    stopifnot(identical(mu$Probe_ID, ids), identical(names(beta), ids),
        identical(names(unmasked), ids), all(is.na(beta) | beta >= 0 & beta <= 1),
        all(is.na(unmasked) | unmasked >= 0 & unmasked <= 1),
        all(is.na(detection_p) | detection_p >= 0 & detection_p <= 1))
    write_tsv(data.frame(probe_id=ids, channel=as.character(current$col),
        methylated=numeric_text(mu$M), unmethylated=numeric_text(mu$U),
        beta=numeric_text(beta), unmasked_beta=numeric_text(unmasked),
        detection_p=numeric_text(detection_p), mask=as.integer(current$mask)),
        paste0(stage, ".tsv"))
    # These counts describe the native pools; no fit or replacement is made.
    retained <- current[!(ids %in% background_ids), ]
    negatives <- negControls(current)
    out_of_band_g <- oobG(retained)
    out_of_band_r <- oobR(retained)
    pool_summaries[[length(pool_summaries) + 1L]] <<- data.frame(stage=stage,
        controls_attribute_present=!is.null(attr(current, "controls")),
        explicit_controls_annotation_available=FALSE,
        control_row_ids=length(control_ids), negative_row_ids=length(negative_ids),
        native_negative_rows=nrow(negatives),
        native_negative_finite_g=sum(is.finite(negatives$G)),
        native_negative_finite_r=sum(is.finite(negatives$R)),
        background_excluded_rows=length(background_ids),
        native_oob_finite_g=sum(is.finite(out_of_band_g)),
        native_oob_finite_r=sum(is.finite(out_of_band_r)),
        native_combined_positive_g=sum(c(out_of_band_g, negatives$G) > 0, na.rm=TRUE),
        native_combined_positive_r=sum(c(out_of_band_r, negatives$R) > 0, na.rm=TRUE))
    summaries[[length(summaries) + 1L]] <<- data.frame(stage=stage,
        probes=length(ids), original_addresses=length(address_ids),
        masked=sum(current$mask), beta_na=sum(is.na(beta)),
        unmasked_beta_na=sum(is.na(unmasked)), detection_na=sum(is.na(detection_p)),
        methylated_na=sum(is.na(mu$M)), unmethylated_na=sum(is.na(mu$U)),
        channel_G=sum(current$col == "G"), channel_R=sum(current$col == "R"),
        channel_II=sum(current$col == "2"))
    write_tsv(do.call(rbind, summaries), "stage-summary.tsv")
    write_tsv(do.call(rbind, pool_summaries), "pool-lineage.tsv")
    cat("completed_stage\t", stage, "\t", length(ids), "\n", sep="")
}

detection <- setNames(rep(NA_real_, length(ids)), ids)
emit("raw", sdf, detection)
for (code in c("Q", "C", "D", "P", "B")) {
    if (code == "P") {
        detection <- pOOBAH(sdf, return.pval=TRUE)
        stopifnot(identical(names(detection), ids), all(is.finite(detection)))
    }
    sdf <- prepSesame(sdf, code)
    if (code == "Q") {
        stopifnot(identical(sdf$mask, ids %in% q_ids))
    }
    stage <- c(Q="Q", C="QC", D="QCD", P="QCDP", B="QCDPB")[[code]]
    emit(stage, sdf, detection)
}
capture.output(sessionInfo(), file=file.path(output, "session-info.txt"))
writeLines("completed_all_six_reference_stages", file.path(output, "completed.txt"))
