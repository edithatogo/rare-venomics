#!/usr/bin/env Rscript
# SPDX-License-Identifier: GPL-2.0-only
# Independent native intermediate export for the meth-enrichment Rust boundary.
# The default profile follows the pinned public-reference Actions stage.
# The explicit Kabuki profile is invoked only by the approved private orchestrator.
kabuki_counts <- function(family) {
    switch(family,primary=c(385605L,283L),sensitivity=c(401271L,272L),
        stop("Unknown frozen Kabuki family"))
}
validate_kabuki_inputs <- function(universe,foreground,expected) {
    stopifnot(is.data.frame(universe),is.data.frame(foreground),
        identical(names(universe),"probe"),
        identical(names(foreground),c("probe","selected")),
        length(expected)==2L,all(is.finite(expected)),all(expected>0L),
        all(expected==floor(expected)),nrow(universe)==expected[1L],
        nrow(foreground)==expected[2L],!anyNA(universe),!anyNA(foreground),
        is.character(universe$probe),is.character(foreground$probe),
        is.character(foreground$selected),!anyDuplicated(universe$probe),
        !anyDuplicated(foreground$probe),all(grepl("^cg[0-9]{8}$",universe$probe)),
        all(grepl("^cg[0-9]{8}$",foreground$probe)),
        all(foreground$selected=="TRUE"),
        identical(universe$probe[universe$probe %in% foreground$probe],foreground$probe))
    list(universe=universe$probe,selected=foreground$probe)
}
# Same zero-DE receiving policy as qualify_reference.R. Native probabilities
# remain preserved separately; no candidate value enters this reference receipt.
receive_zero_count_tails <- function(native) {
    stopifnot(nrow(native)>0L,!anyDuplicated(rownames(native)),
        all(c("N","DE","P.DE","FDR") %in% colnames(native)),
        all(is.finite(native$N)),all(native$N>0),all(native$N==floor(native$N)),
        all(is.finite(native$DE)),all(native$DE>=0),
        all(native$DE==floor(native$DE)),all(native$DE<=native$N),
        all(is.finite(native$P.DE)),all(is.finite(native$FDR)),
        all(native$FDR>=0 & native$FDR<=1))
    zero <- native$DE==0
    stopifnot(all(abs(native$P.DE[zero]-1)<=1e-12),
        all(native$P.DE[!zero]>=0 & native$P.DE[!zero]<=1),
        isTRUE(all.equal(native$FDR,p.adjust(native$P.DE,"BH"),
            tolerance=1e-12,check.attributes=FALSE)))
    received <- native
    received$P.DE[zero] <- 1
    received$FDR <- p.adjust(received$P.DE,"BH")
    stopifnot(identical(rownames(received),rownames(native)),
        identical(received$N,native$N),identical(received$DE,native$DE),
        identical(received$P.DE[!zero],native$P.DE[!zero]),
        all(received$P.DE>=0 & received$P.DE<=1),
        all(received$FDR>=0 & received$FDR<=1),
        max(abs(received$FDR-native$FDR))<=1e-12,
        identical(received$FDR<=0.05,native$FDR<=0.05))
    received
}
test_kabuki_profile <- function() {
    stopifnot(identical(kabuki_counts("primary"),c(385605L,283L)),
        identical(kabuki_counts("sensitivity"),c(401271L,272L)))
    reject <- function(value) inherits(try(force(value),silent=TRUE),"try-error")
    stopifnot(reject(kabuki_counts("synthetic")),reject(kabuki_counts("Primary")))
    universe <- data.frame(probe=c("cg00000004","cg00000002","cg00000009"))
    foreground <- data.frame(probe=c("cg00000004","cg00000009"),
        selected=c("TRUE","TRUE"))
    observed <- validate_kabuki_inputs(universe,foreground,c(3L,2L))
    stopifnot(identical(observed$universe,universe$probe),
        identical(observed$selected,foreground$probe),
        reject(validate_kabuki_inputs(universe,foreground,c(4L,2L))),
        reject(validate_kabuki_inputs(universe,foreground,c(3L,1L))),
        reject(validate_kabuki_inputs(universe,foreground[2:1,],c(3L,2L))))
    wrong <- foreground
    wrong$probe[2L] <- "cg00000008"
    stopifnot(reject(validate_kabuki_inputs(universe,wrong,c(3L,2L))))
    wrong <- foreground
    wrong$selected[2L] <- "FALSE"
    stopifnot(reject(validate_kabuki_inputs(universe,wrong,c(3L,2L))))
    wrong <- universe
    wrong$probe[3L] <- wrong$probe[1L]
    stopifnot(reject(validate_kabuki_inputs(wrong,foreground,c(3L,2L))))
    wrong <- universe
    wrong$probe[1L] <- "cg1"
    stopifnot(reject(validate_kabuki_inputs(wrong,foreground,c(3L,2L))))
    wrong <- foreground
    names(wrong)[2L] <- "selection"
    stopifnot(reject(validate_kabuki_inputs(universe,wrong,c(3L,2L))))
    native <- data.frame(N=c(14L,24L,8L),DE=c(0L,0L,2L),
        P.DE=c(1.0000000000000113,0.9999999999999897,0.025))
    native$FDR <- p.adjust(native$P.DE,"BH")
    original <- native
    received <- receive_zero_count_tails(native)
    stopifnot(identical(native,original),identical(received$P.DE,c(1,1,0.025)),
        identical(received$FDR,p.adjust(c(1,1,0.025),"BH")),
        identical(rownames(received),rownames(native)))
    for(p in c(0.025,0.025+1e-12)) {
        boundary <- data.frame(N=c(8L,8L),DE=c(2L,2L),P.DE=c(p,0.5))
        boundary$FDR <- p.adjust(boundary$P.DE,"BH")
        observed <- receive_zero_count_tails(boundary)
        stopifnot(identical(observed,boundary),
            identical(observed$FDR[1L]<=0.05,p==0.025))
    }
    wrong <- native
    wrong$P.DE[3L] <- 1.0000000000000113
    wrong$FDR <- p.adjust(wrong$P.DE,"BH")
    stopifnot(reject(receive_zero_count_tails(wrong)))
    wrong <- native
    wrong$P.DE[1L] <- 0.99
    wrong$FDR <- p.adjust(wrong$P.DE,"BH")
    stopifnot(reject(receive_zero_count_tails(wrong)))
    wrong <- native
    wrong$P.DE[3L] <- NA_real_
    stopifnot(reject(receive_zero_count_tails(wrong)))
    wrong <- native
    wrong$FDR[3L] <- 0.9
    stopifnot(reject(receive_zero_count_tails(wrong)))
    wrong <- native[-1L,]
    stopifnot(reject(receive_zero_count_tails(wrong)))
}
if(identical(commandArgs(trailingOnly=TRUE),"--kabuki-profile-self-test")) {
    test_kabuki_profile()
    cat("Invented Kabuki profile and native receiver controls passed.\n")
    quit(save="no",status=0L)
}
args <- commandArgs(trailingOnly=TRUE)
empirical <- length(args)==6L && identical(args[1L],"--kabuki-family")
if(length(args)!=4L && !empirical) stop(paste(
    "usage: meth_enrichment_reference.R UNIVERSE_FILE REACTOME_FILE",
    "ORIGINAL_OUTPUT_DIR EXCHANGE_DIR; or --kabuki-family FAMILY",
    "UNIVERSE_TSV FOREGROUND_TSV REACTOME_FILE EXCHANGE_DIR"))
family <- if(empirical) args[2L] else "synthetic"
expected <- if(empirical) kabuki_counts(family) else c(4000L,200L)
universe_path <- normalizePath(args[if(empirical) 3L else 1L],mustWork=TRUE)
foreground_path <- if(empirical) normalizePath(args[4L],mustWork=TRUE) else NULL
reactome_path <- normalizePath(args[if(empirical) 5L else 2L],mustWork=TRUE)
original <- if(empirical) NULL else normalizePath(args[3L],mustWork=TRUE)
output <- args[if(empirical) 6L else 4L]
if(dir.exists(output) && length(list.files(output,all.files=TRUE,no..=TRUE)))
    stop("Exchange output must be empty; refuse to mix qualification runs")
dir.create(output,recursive=TRUE,showWarnings=FALSE)
output <- normalizePath(output,mustWork=TRUE)
stopifnot(!identical(output,original))
options(warn=1,digits=17)
Sys.setenv(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
start <- proc.time()
sha256 <- function(path) {
    value <- system2("sha256sum",shQuote(path),stdout=TRUE,stderr=TRUE,timeout=60)
    stopifnot(is.null(attr(value,"status")),length(value)==1L,
        grepl("^[0-9a-f]{64} ",value))
    substr(value,1L,64L)
}
fmt <- function(x) sprintf("%.17g",x)
# These are requested precisions, not certified error bounds. Keep failed
# diagnostics as explicit rows without replacing any original native result.
evaluate_tail <- function(value) tryCatch({
    value <- force(value)
    stopifnot(length(value)==1L,is.finite(value))
    list(value=fmt(value),status="computed")
},error=function(error) list(value="NA",status=paste0("error:",
    substr(gsub("[\t\r\n]"," ",conditionMessage(error)),1L,512L))))
emit <- function(x,name) {
    stopifnot(is.data.frame(x),!anyDuplicated(names(x)))
    write.table(x,file.path(output,name),sep="\t",quote=FALSE,
        row.names=FALSE,na="NA",eol="\n")
}
read_tsv <- function(path) read.delim(path,check.names=FALSE,quote="",
    comment.char="",colClasses="character",na.strings=character())
input_pins <- c(universe=sha256(universe_path),
    if(empirical) c(foreground=sha256(foreground_path)) else NULL)
near <- function(x,y) {
    length(x)==length(y) && all(is.finite(x)) && all(is.finite(y)) &&
        all(abs(x-y)<=1e-12 | abs(x-y)<=1e-12*pmax(abs(x),abs(y)))
}
pins <- c(missMethyl="1.44.0",BiasedUrn="2.0.12",limma="3.66.0",
    minfi="1.56.0",GO.db="3.22.0",org.Hs.eg.db="3.22.0",
    IlluminaHumanMethylation450kanno.ilmn12.hg19="0.6.1")
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0")
for(package in names(pins)) {
    stopifnot(requireNamespace(package,quietly=TRUE),
        identical(as.character(packageVersion(package)),unname(pins[[package]])))
}
suppressPackageStartupMessages(library(missMethyl))
stopifnot(identical(formals(BiasedUrn::pWNCHypergeo)$precision,1e-7),
    identical(formals(BiasedUrn::dWNCHypergeo)$precision,1e-7))
emit(data.frame(package=names(pins),version=unname(pins),
    license=vapply(names(pins),function(package)
        as.character(packageDescription(package,fields="License")),character(1))),
    "packages.tsv")
# Serialize the installed original function bodies for provenance, never a port.
functions <- list(
    getMappedEntrezIDs=missMethyl::getMappedEntrezIDs,
    getFlatAnnotation=getFromNamespace(".getFlatAnnotation","missMethyl"),
    estimatePWF=getFromNamespace(".estimatePWF","missMethyl"),
    tricubeMovingAverage=limma::tricubeMovingAverage,
    gometh=missMethyl::gometh,gsameth=missMethyl::gsameth,
    pWNCHypergeo=BiasedUrn::pWNCHypergeo,dWNCHypergeo=BiasedUrn::dWNCHypergeo)
function_hashes <- vapply(names(functions),function(name) {
    path <- file.path(output,paste0("native-function-",name,".R"))
    writeLines(deparse(functions[[name]],control="all"),path,useBytes=TRUE)
    sha256(path)
},character(1))
emit(data.frame(name=names(function_hashes),sha256=unname(function_hashes)),
    "native-function-hashes.tsv")
if(empirical) {
    inputs <- validate_kabuki_inputs(read_tsv(universe_path),
        read_tsv(foreground_path),expected)
    universe <- inputs$universe
    selected <- inputs$selected
} else {
    universe <- readLines(universe_path,warn=FALSE)
    stopifnot(length(universe)==4000L,!anyNA(universe),!anyDuplicated(universe),
        all(grepl("^cg[0-9]{8}$",universe)))
    selected <- universe[seq.int(1L,length(universe),by=20L)]
    stopifnot(length(selected)==200L)
}
anno <- minfi::getAnnotation(
    IlluminaHumanMethylation450kanno.ilmn12.hg19::IlluminaHumanMethylation450kanno.ilmn12.hg19)
stopifnot(!anyDuplicated(rownames(anno)))
annotation_index <- match(universe,rownames(anno))
present <- !is.na(annotation_index)
anno <- anno[annotation_index[present],,drop=FALSE]
stopifnot(identical(rownames(anno),universe[present]),
    identical(as.character(anno$Name),universe[present]))
annotation_rds <- file.path(output,"native-tested-annotation.rds")
saveRDS(anno,annotation_rds,version=3)
annotation_sha <- sha256(annotation_rds)
flat <- functions$getFlatAnnotation("450K",anno)
flat[] <- lapply(flat,as.character)
stopifnot(all(flat$cpg %in% universe[present]),!anyNA(flat$cpg),
    !anyNA(flat$entrezid),all(grepl("^[0-9]+$",flat$entrezid)),
    !anyDuplicated(flat[,c("cpg","entrezid")]))
multiplicity <- table(flat$cpg)
multiplicity_by_pair <- as.integer(multiplicity[flat$cpg])
mapped <- getMappedEntrezIDs(sig.cpg=selected,all.cpg=universe,
    array.type="450K",anno=anno,genomic.features="ALL")
stopifnot(identical(names(mapped$freq),mapped$universe),
    identical(names(mapped$equiv),mapped$universe),
    identical(mapped$fract.counts$sigid,mapped$sig.eg))
pwf <- functions$estimatePWF(D=mapped$de,bias=as.vector(mapped$equiv))
fraction <- numeric(length(mapped$universe))
fraction[match(mapped$sig.eg,mapped$universe)] <- mapped$fract.counts$frac
counts <- tabulate(match(flat$cpg,universe),nbins=length(universe))
disposition <- ifelse(!present,"absent_from_hg19_annotation",
    ifelse(counts==0L,"present_no_native_gene_mapping",
        ifelse(counts==1L,"one_native_gene","multiple_native_genes")))
emit(data.frame(ordinal=seq_along(universe),cpg=universe,
    selected=universe %in% selected,annotation_present=present,
    gene_mapped=counts>0L,disposition=disposition),"cpg-universe.tsv")
emit(data.frame(native_ordinal=seq_len(nrow(flat)),cpg=flat$cpg,
    entrez_id=flat$entrezid,genomic_group=flat$group,
    multimap_count=multiplicity_by_pair,
    inverse_multimap_weight=fmt(1/multiplicity_by_pair)),"cpg-gene-pairs.tsv")
emit(data.frame(native_ordinal=seq_len(nrow(flat)),cpg=flat$cpg,
    symbol=flat$symbol,native_alias=flat$alias,entrez_id=flat$entrezid),
    "annotation-aliases.tsv")
emit(data.frame(native_ordinal=seq_along(mapped$universe),
    entrez_id=mapped$universe,selected=as.logical(mapped$de),
    probe_frequency=as.integer(mapped$freq),
    equivalent_cpg=fmt(as.vector(mapped$equiv)),
    selected_fractional_count=fmt(fraction),pwf=fmt(pwf)),"gene-universe.tsv")
# Separately exercise the installed original smoother at short/even/odd widths,
# tied biases, both boundaries, alternating and constant selection vectors.
pwf_cases <- list()
for(n in c(1:10,31:33,127L)) for(pattern in c("zero","one","alternating","edges")) {
    d <- switch(pattern,zero=rep(0L,n),one=rep(1L,n),
        alternating=as.integer(seq_len(n)%%2L==0L),
        edges=as.integer(seq_len(n) %in% c(1L,n)))
    bias <- rep(c(1,2,1.5,3),length.out=n)
    p <- functions$estimatePWF(d,bias)
    pwf_cases[[length(pwf_cases)+1L]] <- data.frame(
        case=paste(n,pattern,sep="-"),ordinal=seq_len(n),selected=as.logical(d),
        equivalent_cpg=fmt(bias),pwf=fmt(p))
}
emit(do.call(rbind,pwf_cases),"pwf-cases.tsv")
go <- getFromNamespace(".getGO","missMethyl")()
go_native <- gometh(sig.cpg=selected,all.cpg=universe,collection="GO",
    array.type="450K",anno=anno,plot.bias=FALSE,prior.prob=TRUE,
    equiv.cpg=TRUE,fract.counts=TRUE,genomic.features="ALL",sig.genes=FALSE)
stopifnot(identical(sha256(reactome_path),
    "272ca73c16eb285be1698e07c81912335a1d3804e125f789f5160dff150be243"),
    file.info(reactome_path)$size==97248132)
pathways <- read.delim(reactome_path,header=FALSE,quote="",comment.char="",
    colClasses="character",check.names=FALSE)
stopifnot(ncol(pathways)==6L,nrow(pathways)==781553L,!anyNA(pathways),
    length(unique(pathways[[6L]]))==16L)
names(pathways) <- c("gene","pathway","url","name","evidence","species")
human <- pathways[pathways$species=="Homo sapiens",]
rm(pathways)
stopifnot(nrow(human)==157638L,all(grepl("^R-HSA-[0-9]+$",human$pathway)),
    setequal(human$evidence,c("IEA","TAS")))
numeric_id <- grepl("^[1-9][0-9]*$",human$gene)
stopifnot(sum(!numeric_id)==224L,length(unique(human$gene[!numeric_id]))==22L)
pairs <- unique(human[numeric_id,c("gene","pathway")])
stopifnot(nrow(pairs)==140535L,length(unique(pairs$gene))==11470L,
    length(unique(pairs$pathway))==2861L)
reactome_sets <- split(pairs$gene,pairs$pathway)
rm(human,pairs)
invisible(gc(full=TRUE))
reactome_native <- gsameth(sig.cpg=selected,all.cpg=universe,
    collection=reactome_sets,array.type="450K",anno=anno,plot.bias=FALSE,
    prior.prob=TRUE,equiv.cpg=TRUE,fract.counts=TRUE,genomic.features="ALL",
    sig.genes=FALSE)
collections <- list(GO=go$idList,Reactome=reactome_sets)
natives <- list(GO=go_native,Reactome=reactome_native)
prefixes <- c(GO="enrichment",Reactome="reactome")
all_sets <- all_members <- all_intermediates <- all_audits <- list()
all_convergence <- list()
source_failures <- character()
for(collection in names(collections)) {
    sets <- collections[[collection]]
    native <- natives[[collection]]
    stopifnot(length(sets)>0L,!is.null(names(sets)),!anyDuplicated(names(sets)),
        all(vapply(sets,function(x) !anyNA(x) && !anyDuplicated(x) &&
            all(grepl("^[0-9]+$",x)),logical(1))))
    eligible <- lapply(sets,intersect,mapped$universe)
    sizes <- lengths(eligible)
    expected_ids <- names(sets)[sizes>0L]
    stopifnot(identical(rownames(native),expected_ids),
        all(sizes<length(mapped$universe)))
    emit(data.frame(set_id=rownames(native),N=native$N,DE=native$DE,
        raw_p=fmt(native$P.DE),raw_fdr=fmt(native$FDR)),
        paste0("independent-",collection,"-native.tsv"))
    # Preserve the independent exchange even when the original stage failed.
    # Missing/invalid original receipt becomes NA and a failing exit status,
    # never a locally reconstructed substitute for the historical receiver.
    received <- tryCatch({
        if(empirical) {
            accepted <- receive_zero_count_tails(native)
            emit(data.frame(set_id=rownames(accepted),N=accepted$N,DE=accepted$DE,
                P.DE=fmt(accepted$P.DE),FDR=fmt(accepted$FDR)),
                paste0("current-",collection,"-received.tsv"))
            data.frame(P.DE=fmt(accepted$P.DE),FDR=fmt(accepted$FDR))
        } else {
            raw <- read_tsv(file.path(original,paste0(prefixes[[collection]],"-raw.tsv")))
            candidate <- read_tsv(file.path(original,paste0(prefixes[[collection]],"-received.tsv")))
            stopifnot(identical(raw[[1L]],expected_ids),identical(candidate[[1L]],expected_ids),
                identical(as.integer(raw$N),as.integer(native$N)),
                identical(as.integer(raw$DE),as.integer(native$DE)),
                identical(raw$N,candidate$N),identical(raw$DE,candidate$DE),
                near(as.numeric(raw$P.DE),native$P.DE),near(as.numeric(raw$FDR),native$FDR),
                identical(as.numeric(raw$FDR)<=0.05,native$FDR<=0.05))
            candidate
        }
    },error=function(error) {
        source_failures <<- c(source_failures,paste(collection,conditionMessage(error)))
        data.frame(P.DE=rep("NA",nrow(native)),FDR=rep("NA",nrow(native)))
    })
    # The default profile keeps the historical receiver. The explicit private
    # profile receives this invocation's original native probabilities.
    all_sets[[collection]] <- data.frame(collection=collection,set_id=names(sets),
        source_genes=lengths(sets),eligible_genes=sizes,
        disposition=ifelse(sizes>0L,"tested","no_gene_in_tested_universe"))
    members <- data.frame(collection=collection,
        set_id=rep(names(sets),lengths(sets)),entrez_id=unlist(sets,use.names=FALSE))
    members$in_native_universe <- members$entrez_id %in% mapped$universe
    all_members[[collection]] <- members
    rows <- vector("list",length(sets))
    audits <- vector("list",length(expected_ids))
    convergence <- vector("list",length(expected_ids))
    tested <- 0L
    for(i in seq_along(sets)) {
        id <- names(sets)[i]
        if(sizes[i]==0L) {
            rows[[i]] <- data.frame(collection=collection,set_id=id,
                disposition="no_gene_in_tested_universe",N=0L,
                fractional_DE=NA_character_,native_integer_DE=NA_integer_,
                draws=length(mapped$sig.eg),pwf_inside=NA_character_,
                pwf_outside=NA_character_,odds=NA_character_,raw_p=NA_character_,
                received_p=NA_character_,raw_fdr=NA_character_,received_fdr=NA_character_)
            next
        }
        tested <- tested+1L
        in_set <- mapped$universe %in% sets[[i]]
        # Use the original gsameth arithmetic, including its fractional argument.
        fractional <- sum((mapped$sig.eg %in% sets[[i]])*mapped$fract.counts$frac)
        inside <- sum(pwf[in_set])/sizes[i]
        outside <- sum(pwf[!in_set])/(length(mapped$universe)-sizes[i])
        odds <- inside/outside
        stopifnot(is.finite(odds),odds>0,sizes[i]==native$N[tested],
            floor(fractional)==native$DE[tested])
        legacy <- BiasedUrn::pWNCHypergeo(fractional,sizes[i],
            length(mapped$universe)-sizes[i],length(mapped$sig.eg),odds,
            lower.tail=FALSE)+BiasedUrn::dWNCHypergeo(fractional,sizes[i],
                length(mapped$universe)-sizes[i],length(mapped$sig.eg),odds)
        fallback <- legacy==0
        final <- if(fallback) stats::phyper(q=fractional-0.5,
            m=length(mapped$sig.eg),n=length(mapped$universe)-length(mapped$sig.eg),
            k=sizes[i],lower.tail=FALSE) else legacy
        stopifnot(near(final,native$P.DE[tested]))
        direct <- BiasedUrn::pWNCHypergeo(as.integer(fractional)-1L,sizes[i],
            length(mapped$universe)-sizes[i],length(mapped$sig.eg),odds,
            precision=1e-12,lower.tail=FALSE)
        if(empirical && native$DE[tested]==0L) stopifnot(
            fractional>=0,fractional<1,direct==1)
        # Distinguish native approximation precision from p-plus-density
        # arithmetic on the same unrounded original parameters. No Rust output
        # participates in any of these independent native calculations.
        default_direct <- evaluate_tail(BiasedUrn::pWNCHypergeo(
            as.integer(fractional)-1L,sizes[i],length(mapped$universe)-sizes[i],
            length(mapped$sig.eg),odds,lower.tail=FALSE))
        precise_sum <- evaluate_tail(BiasedUrn::pWNCHypergeo(fractional,sizes[i],
            length(mapped$universe)-sizes[i],length(mapped$sig.eg),odds,
            precision=1e-12,lower.tail=FALSE)+BiasedUrn::dWNCHypergeo(
                fractional,sizes[i],length(mapped$universe)-sizes[i],
                length(mapped$sig.eg),odds,precision=1e-12))
        tighter_direct <- evaluate_tail(BiasedUrn::pWNCHypergeo(
            as.integer(fractional)-1L,sizes[i],length(mapped$universe)-sizes[i],
            length(mapped$sig.eg),odds,precision=1e-14,lower.tail=FALSE))
        finest_direct <- evaluate_tail(BiasedUrn::pWNCHypergeo(
            as.integer(fractional)-1L,sizes[i],length(mapped$universe)-sizes[i],
            length(mapped$sig.eg),odds,precision=1e-16,lower.tail=FALSE))
        convergence[[tested]] <- data.frame(collection=collection,set_id=id,
            default_direct=default_direct$value,default_status=default_direct$status,
            precise_sum=precise_sum$value,precise_sum_status=precise_sum$status,
            tighter_direct=tighter_direct$value,tighter_status=tighter_direct$status,
            finest_direct=finest_direct$value,finest_status=finest_direct$status)
        rows[[i]] <- data.frame(collection=collection,set_id=id,disposition="tested",
            N=sizes[i],fractional_DE=fmt(fractional),native_integer_DE=floor(fractional),
            draws=length(mapped$sig.eg),pwf_inside=fmt(inside),pwf_outside=fmt(outside),
            odds=fmt(odds),raw_p=fmt(native$P.DE[tested]),
            received_p=received$P.DE[tested],raw_fdr=fmt(native$FDR[tested]),
            received_fdr=received$FDR[tested])
        audits[[tested]] <- data.frame(collection=collection,set_id=id,
            original_tail_sum=fmt(legacy),native_zero_fallback=fallback,
            precise_inclusive_tail=fmt(direct))
    }
    stopifnot(tested==nrow(native))
    all_intermediates[[collection]] <- do.call(rbind,rows)
    all_audits[[collection]] <- do.call(rbind,audits)
    all_convergence[[collection]] <- do.call(rbind,convergence)
}
emit(do.call(rbind,all_sets),"set-index.tsv")
emit(do.call(rbind,all_members),"set-membership.tsv")
emit(do.call(rbind,all_intermediates),"set-intermediates.tsv")
emit(do.call(rbind,all_audits),"native-tail-audit.tsv")
emit(do.call(rbind,all_convergence),"native-tail-convergence.tsv")
# Native golden grid is separate from the Rust sequence-enumeration tests.
urn <- expand.grid(red=c(1L,2L,4L,9L),white=c(1L,3L,8L),
    odds=c(0.1,0.5,1,2,10),fraction=c(0,0.75),KEEP.OUT.ATTRS=FALSE)
urn_rows <- list()
for(i in seq_len(nrow(urn))) {
    x <- urn[i,]
    for(draws in unique(c(0L,1L,min(x$red+x$white,4L),x$red+x$white))) {
        for(q in seq.int(0L,x$red)) {
            fractional <- min(x$red,q+x$fraction)
            raw <- BiasedUrn::pWNCHypergeo(fractional,x$red,x$white,draws,
                x$odds,lower.tail=FALSE)+BiasedUrn::dWNCHypergeo(fractional,
                    x$red,x$white,draws,x$odds)
            direct <- BiasedUrn::pWNCHypergeo(q-1L,x$red,x$white,draws,x$odds,
                precision=1e-12,lower.tail=FALSE)
            urn_rows[[length(urn_rows)+1L]] <- data.frame(red=x$red,white=x$white,
                draws=draws,odds=fmt(x$odds),fractional_DE=fmt(fractional),
                native_integer_DE=q,raw_sum=fmt(raw),precise_inclusive_tail=fmt(direct))
        }
    }
}
emit(do.call(rbind,urn_rows),"urn-cases.tsv")
capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
elapsed <- proc.time()-start
emit(data.frame(metric=c("elapsed_seconds","user_seconds","system_seconds"),
    value=fmt(elapsed[c("elapsed","user.self","sys.self")])),"native-resource-observations.tsv")
emit(data.frame(status=if(length(source_failures)) "failed" else "passed",
    reason=if(length(source_failures)) gsub("[\t\r\n]"," ",paste(source_failures,collapse="; "))
        else if(empirical) "both current pinned native families received"
        else "both original full-family outputs received"),
    if(empirical) "native-source-qualification.tsv" else "original-source-qualification.tsv")
source_hash <- function(name) {
    if(empirical) return("not_applicable")
    path <- file.path(original,name)
    if(file.exists(path)) sha256(path) else "MISSING"
}
stopifnot(identical(sha256(universe_path),unname(input_pins["universe"])))
if(empirical) stopifnot(identical(sha256(foreground_path),unname(input_pins["foreground"])))
metadata <- c(schema=if(empirical) "kabuki-enrichment-exchange-v1"
    else "meth-enrichment-exchange-v1",platform="450K",build="hg19",
    annotation_release="IlluminaHumanMethylation450kanno.ilmn12.hg19@0.6.1",
    universe_sha256=sha256(universe_path),annotation_rds_sha256=annotation_sha,
    reactome_sha256=sha256(reactome_path),generator_sha256=sha256(
        sub("^--file=","",commandArgs()[grepl("^--file=",commandArgs())][1L])),
    native_revision="3ca88f7dada1aece92cf3f9776eaf50ac010471e",
    native_gometh_blob="38e2798e6aff380a71123dbf84cfc7508429ecbf",
    native_gsameth_blob="3fd70d39460b2248f7063bc8ac03ff890d9c549a",
    native_mapping_blob="ab5cf5b864a224f2e7acb8f74e993b641e2f73e2",
    limma_revision="1c4b97114f1fd662b4a4b609cba4ebab72654822",
    container_digest=if(empirical) "not_asserted" else
        "sha256:67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f",
    tested_probes=length(universe),selected_probes=length(selected),
    genes=length(mapped$universe),selected_genes=length(mapped$sig.eg),
    original_go_raw_sha256=source_hash("enrichment-raw.tsv"),
    original_go_received_sha256=source_hash("enrichment-received.tsv"),
    original_reactome_raw_sha256=source_hash("reactome-raw.tsv"),
    original_reactome_received_sha256=source_hash("reactome-received.tsv"),
    annotation_license=as.character(packageDescription(
        "IlluminaHumanMethylation450kanno.ilmn12.hg19",fields="License")),reactome_license="CC0-1.0",
    thread_policy="OMP=1;OPENBLAS=1;MKL=1",
    tail_convergence_requested_precisions="default=1e-7;precise=1e-12;tighter=1e-14;finest=1e-16",
    original_source_qualified=if(empirical) "not_applicable"
        else if(length(source_failures)) "false" else "true",
    scientific_admission="false")
if(empirical) metadata <- c(metadata,input_family=family,
    reference_origin="current_pinned_native",
    native_family_received=if(length(source_failures)) "false" else "true",
    foreground_sha256=sha256(foreground_path),runtime_R=as.character(getRversion()),
    runtime_platform=R.version$platform)
emit(data.frame(key=names(metadata),value=unname(metadata)),"metadata.tsv")
# Retain source descriptions and database provenance, separately from payloads.
# Missing source dates remain missing; package versions are not source dates.
# Only seven original DESCRIPTION files are copied. Annotation/SQLite payloads
# stay in the installed runtime; the inventory contains package-relative paths.
annotation_package <- "IlluminaHumanMethylation450kanno.ilmn12.hg19"
annotation_directory <- system.file("data",package=annotation_package,mustWork=TRUE)
annotation_files <- sort(list.files(annotation_directory,all.files=TRUE,no..=TRUE))
stopifnot(length(annotation_files)>0L,length(annotation_files)<=64L,
    all(grepl("^[A-Za-z0-9][A-Za-z0-9_.-]*$",annotation_files)))
database_objects <- list(GO.db=GO.db::GO.db,org.Hs.eg.db=org.Hs.eg.db::org.Hs.eg.db)
database_files <- c(GO.db="GO.sqlite",org.Hs.eg.db="org.Hs.eg.sqlite")
native_inputs <- data.frame(package=names(pins),version=unname(pins),
    role="description",relative_path="DESCRIPTION")
native_inputs <- rbind(native_inputs,
    data.frame(package=annotation_package,version=unname(pins[[annotation_package]]),
        role="annotation_data",relative_path=file.path("data",annotation_files)),
    data.frame(package=names(database_files),version=unname(pins[names(database_files)]),
        role="annotation_database",relative_path=file.path("extdata",database_files)))
native_paths <- vapply(seq_len(nrow(native_inputs)),function(i)
    system.file(native_inputs$relative_path[i],package=native_inputs$package[i],
        mustWork=TRUE),character(1))
native_sizes <- vapply(native_paths,function(path) {
    size <- file.info(path)$size
    stopifnot(file_test("-f",path),identical(Sys.readlink(path),""),
        is.finite(size),size>0,size<=512*1024^2)
    size
},numeric(1))
stopifnot(sum(native_sizes)<=1024^3,
    all(native_sizes[native_inputs$role=="description"]<=64*1024),
    !anyDuplicated(native_inputs[,c("package","relative_path")]))
native_inputs$size_bytes <- format(native_sizes,scientific=FALSE,trim=TRUE)
native_inputs$sha256 <- vapply(native_paths,sha256,character(1))
emit(native_inputs,"native-installed-inputs.tsv")
stopifnot(file.info(file.path(output,"native-installed-inputs.tsv"))$size<=64*1024)
for(i in which(native_inputs$role=="description")) {
    destination <- file.path(output,paste0("native-package-",native_inputs$package[i],
        "-DESCRIPTION"))
    stopifnot(!file.exists(destination),
        file.copy(native_paths[i],destination,overwrite=FALSE,
            copy.mode=FALSE,copy.date=FALSE),
        file.info(destination)$size==native_sizes[i],
        identical(sha256(destination),native_inputs$sha256[i]))
}
for(package in names(database_objects)) {
    database <- database_objects[[package]]
    expected <- system.file(file.path("extdata",database_files[[package]]),
        package=package,mustWork=TRUE)
    stopifnot(identical(normalizePath(AnnotationDbi::dbfile(database),mustWork=TRUE),
        normalizePath(expected,mustWork=TRUE)))
    details <- AnnotationDbi::metadata(database)
    stopifnot(is.data.frame(details),identical(names(details),c("name","value")),
        nrow(details)>0L,nrow(details)<=256L,
        is.character(details$name),is.character(details$value),
        !anyNA(details$name),all(nzchar(details$name)),!anyDuplicated(details$name),
        all(nchar(details$name,type="bytes")<=128L),
        !any(grepl("[[:cntrl:]]",details$name)))
    values <- details$value[!is.na(details$value)]
    stopifnot(all(nchar(values,type="bytes")<=8192L),
        !any(grepl("[[:cntrl:]]",values)))
    # Account for the header, separators, and the existing explicit NA spelling.
    encoded_values <- ifelse(is.na(details$value),"NA",details$value)
    stopifnot(11+sum(nchar(details$name,type="bytes")+
        nchar(encoded_values,type="bytes")+2)<=64*1024)
    name <- paste0("native-database-",package,"-metadata.tsv")
    emit(details,name)
    stopifnot(file.info(file.path(output,name))$size<=64*1024)
}
files <- sort(list.files(output,full.names=TRUE))
files <- files[basename(files)!="sha256sums.txt"]
hashes <- vapply(files,sha256,character(1))
writeLines(paste(hashes,basename(files),sep="  "),file.path(output,"sha256sums.txt"))
cat("Native enrichment intermediate exchange complete: ",
    length(universe)," CpGs; ",length(mapped$universe)," genes; ",
    sum(vapply(natives,nrow,integer(1)))," tested sets in separate GO/Reactome families.\n",sep="")

if(length(source_failures)) stop(if(empirical)
    "Current native family receiving failed; independent evidence retained" else
    "Original native stage could not be qualified; complete independent evidence retained")
