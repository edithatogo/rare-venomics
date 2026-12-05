#!/usr/bin/env Rscript
# Independent published QC comparator on the one previously qualified technical fixture.
# Do not use as clinical sample admission or alter SeSAMe observation masks.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==2L,dir.exists(args[1L]),dir.exists(args[2L]))
input <- args[1L]
output <- args[2L]
expected <- c(MethylAid="1.44.0",minfi="1.56.0",
    IlluminaHumanMethylation450kmanifest="0.4.0")
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0")
versions <- vapply(names(expected),function(p) as.character(packageVersion(p)),character(1))
stopifnot(identical(versions,expected),!file.exists(file.path(output,"receipt.tsv")))
started <- proc.time()[["elapsed"]]
threshold <- c(MU=10.5,OP=11.75,BS=12.75,HC=13.25,DP=0.95)
flags <- function(value) {
    stopifnot(identical(names(value),names(threshold)),all(is.finite(value)),
        value[["DP"]]>=0,value[["DP"]]<=1)
    value<=threshold
}
# Match the upstream plot routines' <= comparison, including equality.
stopifnot(all(flags(threshold)),!any(flags(threshold+0.001)),
    all(flags(threshold-0.001)),
    inherits(try(flags(replace(threshold,1L,NA_real_)),silent=TRUE),"try-error"),
    inherits(try(flags(replace(threshold,5L,1.01)),silent=TRUE),"try-error"),
    inherits(try(flags(threshold[rev(seq_along(threshold))]),silent=TRUE),"try-error"))

prefix <- file.path(input,"3999492009_R01C01")
stopifnot(setequal(list.files(input),paste0(basename(prefix),c("_Grn.idat","_Red.idat"))))
# Use the original package's native summary and background-coordinate helpers.
# summarizeControls in 1.44.0 can drop the singleton column name; restore only
# that known name after validating exact address and sample axes. No raw parser,
# detection or control-metric implementation is replaced.
suppressPackageStartupMessages(library(MethylAid))
targets <- data.frame(Basename=prefix,Sample_Name="technical-fixture",None=1L)
s <- getFromNamespace("summarizeWholeBunch","MethylAid")(targets,
    rp.zero=TRUE,verbose=FALSE)
sample_id <- rownames(s@targets)
stopifnot(length(sample_id)==1L,identical(colnames(s@MU),sample_id),
    identical(names(s@DPfreq),sample_id),identical(dim(s@MU),c(2L,1L)),
    all(is.finite(s@MU)),all(s@MU>0))
addresses <- as.character(s@controls$Address)
stopifnot(length(addresses)>0L,!anyNA(addresses),!anyDuplicated(addresses))
singleton <- function(x) {
    stopifnot(is.matrix(x),ncol(x)==1L,nrow(x)==length(addresses),
        !anyDuplicated(rownames(x)),setequal(rownames(x),addresses))
    if (is.null(colnames(x))) colnames(x) <- sample_id
    stopifnot(identical(colnames(x),sample_id))
    x
}
s@Rcontrols <- singleton(s@Rcontrols)
s@Gcontrols <- singleton(s@Gcontrols)
s@plotdata <- getFromNamespace("prepareData","MethylAid")(s)
s <- getFromNamespace("updateObject","MethylAid")(s)
stopifnot(identical(getFromNamespace(".arrayType","MethylAid")(s),"hm450k"),
    setequal(as.character(s@plotdata$Samples),sample_id))
# Guard the specific control subsets used by the upstream HM450 summary.
d <- s@plotdata
np <- d[d$Type=="NON-POLYMORPHIC",,drop=FALSE]
bs <- d[d$Type=="BISULFITE CONVERSION I",,drop=FALSE]
hyb <- d[d$Type=="HYBRIDIZATION",,drop=FALSE]
required <- list(np$IntGrn[np$ExtendedType %in% c("NP (C)","NP (G)")],
    np$IntRed[np$ExtendedType %in% c("NP (A)","NP (T)")],
    bs$IntGrn[grepl("C1|C2|C3",bs$ExtendedType)],
    bs$IntRed[grepl("C4|C5|C6",bs$ExtendedType)],
    hyb$IntGrn[grepl("High",hyb$ExtendedType)],
    hyb$IntGrn[grepl("Low",hyb$ExtendedType)])
stopifnot(identical(lengths(required),c(2L,2L,3L,3L,1L,1L)),
    all(vapply(required,function(x) all(is.finite(x)),logical(1))))
background <- getFromNamespace("as.background","MethylAid")(s)
stopifnot(all(vapply(background,function(x) nrow(x)==1L,logical(1))))
values <- c(MU=background$MU$x,OP=background$NP$x,BS=background$BSI$x,
    HC=background$HYB$x,DP=unname(s@DPfreq))
flag <- flags(values)
write.table(data.frame(metric=names(values),value=unname(values),
    reference_threshold=unname(threshold),flagged=unname(flag)),
    file.path(output,"diagnostic.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
source_path <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE))
stopifnot(length(source_path)==1L)
sha <- system2("sha256sum",shQuote(source_path),stdout=TRUE)
stopifnot(length(sha)==1L,grepl("^[0-9a-f]{64} ",sha))
write.table(data.frame(key=c("status","scope","native_sample_count","test_sha256",
    "R_version",names(expected),"elapsed_seconds","original_pOOBAH_rule_changed",
    "sample_policy_accepted","scientific_admitted"),
    value=c("passed","previously_qualified_technical_fixture_only",1,
        substr(sha,1L,64L),as.character(getRversion()),unname(versions),
        proc.time()[["elapsed"]]-started,"false","false","false")),
    file.path(output,"receipt.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
