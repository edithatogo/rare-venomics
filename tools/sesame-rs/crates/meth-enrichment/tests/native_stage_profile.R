# SPDX-License-Identifier: GPL-2.0-only
# Repeat selected installed R calls only after both original stages succeed.
# The measurements overlap. They are not a decomposition of elapsed time.
new_clock <- function() {
    rows <- list()
    measure <- function(stage, items, expr) {
        stopifnot(!stage %in% names(rows), length(items)==1L, items>0L)
        before <- proc.time()
        value <- force(expr)
        delta <- unname((proc.time()-before)[1:3])
        stopifnot(all(is.finite(delta)), all(delta>=0))
        rows[[stage]] <<- data.frame(stage=stage, items=items,
            user_s=delta[1], system_s=delta[2], elapsed_s=delta[3])
        value
    }
    list(measure=measure, rows=function() do.call(rbind,unname(rows)))
}

check_values <- function(value, reference, decisions=FALSE) {
    expected <- as.numeric(reference)
    stopifnot(length(value)>0L, length(value)==length(expected),
        all(is.finite(value)), all(is.finite(expected)),
        all(abs(value-expected)<=1e-12))
    if (decisions) stopifnot(all((value<=0.05)==(expected<=0.05)))
}

measure_family <- function(clock, family, terms, audit, genes, tail_sum) {
    member <- terms$collection==family
    allowed <- c("tested","no_gene_in_tested_universe")
    stopifnot(all(terms$disposition[member] %in% allowed),
        !anyDuplicated(terms$set_id[member]),
        all((terms$disposition[member]=="tested")==(as.integer(terms$N[member])>0L)))
    x <- terms[member & terms$disposition=="tested",]
    y <- audit[audit$collection==family,]
    n <- nrow(x)
    stopifnot(n>0L, identical(x$set_id,y$set_id),
        all(y$native_zero_fallback=="FALSE"))
    sizes <- as.integer(x$N)
    fractional <- as.numeric(x$fractional_DE)
    draws <- as.integer(x$draws)
    odds <- as.numeric(x$odds)
    stopifnot(all(sizes<genes), all(odds>0), all(is.finite(odds)),
        all(floor(fractional)==as.integer(x$native_integer_DE)))
    # The original call receives the fractional value, even below one.
    native <- clock$measure(paste0(family,"_tail"), n,
        vapply(seq_len(n), function(i)
            tail_sum(fractional[i], sizes[i], genes-sizes[i], draws[i], odds[i]),
            numeric(1)))
    # A change to exact zero alters the original fallback branch, even
    # when the absolute difference is smaller than the numeric tolerance.
    stopifnot(all((native==0)==as.logical(y$native_zero_fallback)))
    check_values(native, y$original_tail_sum)
    check_values(native, x$raw_p)
    raw <- as.numeric(x$raw_p)
    received <- as.numeric(x$received_p)
    stopifnot(all(received>=0 & received<=1))
    # Keep the full original family, including invalid raw values above one.
    raw_bh <- clock$measure(paste0(family,"_raw_BH"), n,
        stats::p.adjust(raw, method="BH"))
    received_bh <- clock$measure(paste0(family,"_received_BH"), n,
        stats::p.adjust(received, method="BH"))
    check_values(raw_bh, x$raw_fdr, decisions=TRUE)
    check_values(received_bh, x$received_fdr, decisions=TRUE)
}

sha256 <- function(path) {
    x <- system2("sha256sum", shQuote(path), stdout=TRUE, stderr=TRUE, timeout=60)
    stopifnot(is.null(attr(x,"status")), length(x)==1L, grepl("^[0-9a-f]{64} ",x))
    substr(x,1L,64L)
}

profile_reference <- function(path, exchange) {
    # Exact synthetic universe and independent PR/main exchange from PR 540.
    stopifnot(sha256(path)=="8ac65d26d6921225995b7c18a25e8e709de8b25f41c53b6330c52f5a70cb6115")
    pins <- c(
        "annotation-aliases"="d48bc29423ec7a6a01210378e660b6da00ef6a5318f6ca288da9cfdfaa412814",
        "cpg-gene-pairs"="98e830106d7cd474d1c129b9fc8d5ed402368d4d184b1ba4bf16777ac8dc4193",
        "cpg-universe"="c6a144c759c830ed9f5a64afb5fe83b0826c69ea75d28d870dcec3cff135bdd6",
        "gene-universe"="8033c55a209a61736c9b61aa8f308f1fb3f75362842b535ce2b4b16831f00396",
        "metadata"="ac399880a2d4491b3d8ad135ed3fa2c80dd25daf80461ee5c46b386294ddf92e",
        "native-function-hashes"="235fdc8ccb8f685b1b14ac417a3da06a8c8d848d881f2b1886ceb61b0a25a9c1",
        "native-tail-audit"="690dda623cb7c16d757b9a0880210f006ddc4ce23603194edc8a853fdfe0c4d2",
        "set-index"="a0679bf341bdbf7e993c4b4822ae9530a87e61a3cf94c5833586f43d8879b1c4",
        "set-intermediates"="a9c906b182dc10394fd9e8420f72ef5d81aebbd57ab66502c70750e2ba9dd113",
        "set-membership"="06af28be444e88453e3d911066f5ee4c919abff89865b34245cb50598a54b681")
    table_path <- function(key) file.path(exchange,paste0(key,".tsv"))
    for (key in names(pins)) stopifnot(sha256(table_path(key))==pins[[key]])
    read_tsv <- function(key) read.delim(table_path(key),colClasses="character",
        na.strings=character(), check.names=FALSE, quote="", comment.char="")
    probes <- read_tsv("cpg-universe")
    pairs <- read_tsv("cpg-gene-pairs")
    genes <- read_tsv("gene-universe")
    terms <- read_tsv("set-intermediates")
    audit <- read_tsv("native-tail-audit")
    universe <- readLines(path)
    selected <- universe[seq.int(1L,length(universe),by=20L)]
    stopifnot(identical(universe,probes$cpg),
        identical(selected,universe[probes$selected=="TRUE"]))
    suppressPackageStartupMessages(library(missMethyl))
    stopifnot(as.character(packageVersion("missMethyl"))=="1.44.0",
        as.character(packageVersion("BiasedUrn"))=="2.0.12")
    flatten <- getFromNamespace(".getFlatAnnotation","missMethyl")
    estimate <- getFromNamespace(".estimatePWF","missMethyl")
    clock <- new_clock()
    anno <- clock$measure("annotation_subset",length(universe),{
        original <- minfi::getAnnotation(
            IlluminaHumanMethylation450kanno.ilmn12.hg19::IlluminaHumanMethylation450kanno.ilmn12.hg19)
        index <- match(universe,rownames(original))
        original[index[!is.na(index)],,drop=FALSE]
    })
    rm(original)
    stopifnot(identical(rownames(anno),universe[probes$annotation_present=="TRUE"]))
    flat <- clock$measure("flatten",nrow(anno),flatten("450K",anno))
    stopifnot(identical(as.character(flat$cpg),pairs$cpg),
        identical(as.character(flat$entrezid),pairs$entrez_id))
    mapped <- clock$measure("mapping_inclusive",length(universe),
        missMethyl::getMappedEntrezIDs(sig.cpg=selected,all.cpg=universe,
            array.type="450K",anno=anno,genomic.features="ALL"))
    stopifnot(identical(as.character(mapped$universe),genes$entrez_id),
        identical(as.logical(mapped$de),as.logical(genes$selected)),
        identical(as.integer(mapped$freq),as.integer(genes$probe_frequency)))
    bias <- as.vector(mapped$equiv)
    check_values(bias,genes$equivalent_cpg)
    pwf <- clock$measure("pwf",nrow(genes),estimate(D=mapped$de,bias=bias))
    check_values(pwf,genes$pwf)
    tail_sum <- function(x,red,white,draws,odds) {
        BiasedUrn::pWNCHypergeo(x,red,white,draws,odds,lower.tail=FALSE)+
            BiasedUrn::dWNCHypergeo(x,red,white,draws,odds)
    }
    for (family in c("GO","Reactome"))
        measure_family(clock,family,terms,audit,nrow(genes),tail_sum)
    result <- clock$rows()
    stopifnot(nrow(result)==10L)
    result$exchange_sha256 <- pins[["set-intermediates"]]
    result
}

if (sys.nframe()==0L) {
    args <- commandArgs(trailingOnly=TRUE)
    stopifnot(length(args)==3L, !file.exists(args[[3L]]))
    result <- profile_reference(args[[1L]],args[[2L]])
    script <- grep("^--file=",commandArgs(),value=TRUE)
    stopifnot(length(script)==1L)
    result$profiler_sha256 <- sha256(sub("^--file=","",script))
    write.table(result,file=args[[3L]],sep="\t",quote=FALSE,row.names=FALSE)
}
