#!/usr/bin/env Rscript
# SPDX-License-Identifier: GPL-2.0-or-later
# Original-package oracle for invented intermediate inputs, 19 December 2026.
# Run from the repository root. This does not execute a Rust reconstruction in R.

args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==3L)
fixture_path <- args[[1L]]
candidate_path <- args[[2L]]
output <- args[[3L]]
stopifnot(file.exists(fixture_path),file.exists(candidate_path),dir.exists(output))
source("scripts/native_cohort_qc.R")
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0",
    as.character(BiocManager::version())=="3.22",
    as.character(packageVersion("MethylAid"))=="1.44.0",
    as.character(packageVersion("minfi"))=="1.56.0")
suppressPackageStartupMessages(library(MethylAid))

expected_header <- c("assay_id","methylated_median","unmethylated_median",
    "np_c_green","np_g_green","np_a_red","np_t_red",
    "bs_c1_green","bs_c2_green","bs_c3_green","bs_c4_red","bs_c5_red",
    "bs_c6_red","hyb_high_green","hyb_low_green","detection_p")
fixture <- read.delim(fixture_path,check.names=FALSE,colClasses="character",
    na.strings=NULL)
stopifnot(identical(names(fixture),expected_header),nrow(fixture)>0L,
    !anyDuplicated(fixture$assay_id),all(nzchar(fixture$assay_id)))

addresses <- sprintf("invented-control-%02d",seq_len(12L))
controls <- data.frame(Address=addresses,
    Type=c(rep("NON-POLYMORPHIC",4L),rep("BISULFITE CONVERSION I",6L),
        rep("HYBRIDIZATION",2L)),
    Color=c("Grn","Grn","Red","Red","Grn","Grn","Grn","Red","Red","Red",
        "Grn","Grn"),
    ExtendedType=c("NP (C)","NP (G)","NP (A)","NP (T)",
        paste0("BS Conversion I-C",seq_len(6L)),"Hyb High","Hyb Low"))
rows <- vector("list",nrow(fixture))
for (i in seq_len(nrow(fixture))) {
    assay <- fixture$assay_id[[i]]
    v <- as.numeric(unlist(fixture[i,2:15],use.names=FALSE))
    stopifnot(length(v)==14L,all(is.finite(v)),all(v>0))
    tokens <- strsplit(fixture$detection_p[[i]],",",fixed=TRUE)[[1L]]
    p <- rep(NA_real_,length(tokens))
    p[tokens!="NA"] <- as.numeric(tokens[tokens!="NA"])
    stopifnot(length(p)>0L,
        all(is.finite(p[tokens!="NA"])),
        all(p[tokens!="NA"]>=0 & p[tokens!="NA"]<=1))
    # This is the native summarizeWholeBunch DPfreq expression. The original
    # detection estimator remains upstream; NA/NaN loci stay in nrow(DP).
    dp <- matrix(p,ncol=1L)
    frequency <- colSums(dp<0.01,na.rm=TRUE)/nrow(dp)
    green <- c(v[3:4],1,1,v[7:9],1,1,1,v[13:14])
    red <- c(1,1,v[5:6],1,1,1,v[10:12],1,1)
    s <- new("summarizedData",
        targets=data.frame(Sample_Name=assay,None=1L,row.names=assay),
        controls=controls,
        Rcontrols=matrix(red,ncol=1L,dimnames=list(addresses,assay)),
        Gcontrols=matrix(green,ncol=1L,dimnames=list(addresses,assay)),
        MU=matrix(v[1:2],ncol=1L,
            dimnames=list(c("Methylated","Unmethylated"),assay)),
        DPfreq=setNames(as.numeric(frequency),assay))
    s@plotdata <- getFromNamespace("prepareData","MethylAid")(s)
    s <- getFromNamespace("updateObject","MethylAid")(s)
    stopifnot(identical(getFromNamespace(".arrayType","MethylAid")(s),"hm450k"),
        identical(colnames(s@MU),assay),identical(names(s@DPfreq),assay))
    background <- getFromNamespace("as.background","MethylAid")(s)
    stopifnot(all(vapply(background,function(x) nrow(x)==1L,logical(1))))
    value <- c(MU=background$MU$x,OP=background$NP$x,BS=background$BSI$x,
        HC=background$HYB$x,DP=unname(s@DPfreq))
    rows[[i]] <- data.frame(assay_id=assay,metric=names(value),
        value=atlas_qc_fmt(unname(value)),
        reference_threshold=atlas_qc_fmt(unname(atlas_qc_thresholds)),
        flagged=unname(atlas_qc_flags(value)),detection_total=length(p),
        detection_passing=sum(p<0.01,na.rm=TRUE),detection_missing=sum(is.na(p)))
}
native <- do.call(rbind,rows)
atlas_qc_emit(native,file.path(output,"native-summary.tsv"))
capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
atlas_qc_emit(data.frame(file=c(fixture_path,candidate_path,
    "scripts/native_cohort_qc.R"),sha256=vapply(c(fixture_path,candidate_path,
    "scripts/native_cohort_qc.R"),atlas_qc_sha256,character(1))),
    file.path(output,"input-hashes.tsv"))

candidate <- read.delim(candidate_path,check.names=FALSE,colClasses="character")
stopifnot(identical(names(candidate),names(native)),
    identical(candidate$assay_id,native$assay_id),
    identical(candidate$metric,native$metric),nrow(candidate)==nrow(native))
actual <- as.numeric(candidate$value)
expected <- as.numeric(native$value)
thresholds <- as.numeric(candidate$reference_threshold)
numeric_pass <- is.finite(actual) & abs(actual-expected)<=1e-12
flag_pass <- candidate$flagged==as.character(native$flagged)
threshold_pass <- is.finite(thresholds) &
    thresholds==as.numeric(native$reference_threshold)
count_pass <- rep(TRUE,nrow(native))
for (field in c("detection_total","detection_passing","detection_missing")) {
    count_pass <- count_pass & candidate[[field]]==as.character(native[[field]])
}
comparison <- data.frame(assay_id=native$assay_id,metric=native$metric,
    abs_error=atlas_qc_fmt(abs(actual-expected)),numeric_pass=numeric_pass,
    flag_pass=flag_pass,threshold_pass=threshold_pass,count_pass=count_pass)
atlas_qc_emit(comparison,file.path(output,"summary-comparison.tsv"))
stopifnot(all(numeric_pass),all(flag_pass),all(threshold_pass),all(count_pass))
atlas_qc_emit(data.frame(key=c("scope","status","native_detection_estimator_port",
    "idat_adapter_qualified","scientific_admission","sample_admission"),
    value=c("invented_HM450_native_intermediate_summary_only","passed",
        "false","false","false","false")),file.path(output,"summary-receipt.tsv"))
