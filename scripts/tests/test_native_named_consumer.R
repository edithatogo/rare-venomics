#!/usr/bin/env Rscript
# Requires the existing pinned native R/limma environment and #27 exports.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==3L)
source(args[1L])
reference <- normalizePath(args[2L],mustWork=TRUE)
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0",
    as.character(packageVersion("limma"))=="3.66.0",!file.exists(args[3L]))
dir.create(args[3L],recursive=TRUE)
output <- normalizePath(args[3L],mustWork=TRUE)
writeLines(c("status=running","scope=synthetic_only","clinical_inference=false",
    "n1_frozen=false"),file.path(output,"disposition.txt"))
capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
root <- tempfile("atlas-named-")
dir.create(root)
run_tests <- function() {
    on.exit(unlink(root,recursive=TRUE),add=TRUE)
    passed <- FALSE
    on.exit(if (!passed) writeLines(c("status=failed","scope=synthetic_only",
        "clinical_inference=false","n1_frozen=false"),file.path(output,"disposition.txt")),
        add=TRUE)
    write_tsv <- function(x,path) write.table(x,path,sep="\t",quote=FALSE,
        row.names=FALSE,na="NA")
    read_ref <- function(name) read.delim(file.path(reference,paste0("synthetic-n1-",name,".tsv")),
        check.names=FALSE,stringsAsFactors=FALSE)
    emit <- function(x,name) atlas_write_result(x,file.path(output,paste0(name,".tsv")))
    preserve_bundle <- function(path,name) {
        dest <- file.path(output,name)
        stopifnot(dir.create(dest),all(file.copy(list.files(path,full.names=TRUE),dest)))
    }
    set_bundle <- function(path,probes,samples,design,M,feature_order=seq_len(nrow(probes)),
        sample_order=seq_len(nrow(samples)),design_order=seq_len(nrow(design))) {
        dir.create(path,showWarnings=FALSE)
        write_tsv(probes,file.path(path,"features.tsv"))
        write_tsv(samples,file.path(path,"samples.tsv"))
        write_tsv(design[design_order,,drop=FALSE],file.path(path,"design.tsv"))
        write_tsv(data.frame(probe=probes$probe[feature_order],
            M[feature_order,sample_order,drop=FALSE],check.names=FALSE),file.path(path,"M.tsv"))
        refresh_manifest(path)
    }
    refresh_manifest <- function(path,scope="synthetic_only",scale="M_log2_ratio") {
        files <- c("features.tsv","samples.tsv","design.tsv","M.tsv")
        write_tsv(data.frame(key=c("scope","scale",files),value=c(scope,scale,
            vapply(file.path(path,files),atlas_sha256,character(1)))),file.path(path,"manifest.tsv"))
        atlas_sha256(file.path(path,"manifest.tsv"))
    }
    close <- function(x,y) stopifnot(identical(dim(x),dim(y)),identical(dimnames(x),dimnames(y)),
        identical(is.na(x),is.na(y)),max(abs(x-y),na.rm=TRUE)<=1e-12)
    rejected_count <- 0L
    rejected <- function(expr) {
        stopifnot(inherits(try(force(expr),silent=TRUE),"try-error"))
        rejected_count <<- rejected_count+1L
    }
    fixture_hashes <- read.table(file.path(reference,"SHA256SUMS"),header=FALSE,
        col.names=c("sha256","file"),stringsAsFactors=FALSE)
    stopifnot(!anyDuplicated(fixture_hashes$file),
        all(vapply(file.path(reference,fixture_hashes$file),atlas_sha256,character(1))==
            fixture_hashes$sha256))
    emit(fixture_hashes,"reference-hashes")
    base_design <- read_ref("design")
    audit <- read_ref("probe-audit")
    features <- data.frame(probe=audit$probe,build="hg38",chr=audit$chr,
        start0=audit$start,end0=audit$start+2L)
    samples <- base_design[,c("sample","case")]
    M <- as.matrix(audit[,samples$sample,drop=FALSE])
    rownames(M) <- features$probe
    path <- file.path(root,"accepted")
    pin <- set_bundle(path,features,samples,base_design,M)
    original <- atlas_read_study(path,pin)
    preserve_bundle(path,"accepted-input")
    close(original$M,M)
    accepted <- atlas_feature_families(original)
    stopifnot(identical(accepted$primary,features$probe[audit$primary]),
        identical(accepted$sensitivity,features$probe[audit$sensitivity]))
    emit(accepted$audit,"feature-audit")
    # Test actual full native fit of the accepted file fixture, not just parsing.
    for (family in c("primary","sensitivity")) {
        received <- atlas_fit_family(original$M[accepted[[family]],,drop=FALSE],original$design)
        expected <- read_ref(family)
        stopifnot(identical(received$id,expected$id))
        for (column in c("effect","ordinary_se","moderated_se","residual_df","moderated_df",
            "p","bh","ci_lower","ci_upper")) {
            stopifnot(max(abs(received[[column]]-expected[[column]]))<=1e-10)
        }
        emit(received,paste0(family,"-fit"))
    }
    set.seed(27112026L)
    for (i in seq_len(20L)) {
        pin <- set_bundle(path,features,samples,base_design,M,
            sample(nrow(features)),sample(nrow(samples)),sample(nrow(base_design)))
        permuted <- atlas_read_study(path,pin)
        close(permuted$M,original$M)
        close(permuted$design,original$design)
    }
    # Tamper with rehashed inputs to exercise the domain guards, not merely hashes.
    mutate_file <- function(name,mutator) {
        set_bundle(path,features,samples,base_design,M)
        target <- file.path(path,name)
        x <- readLines(target)
        writeLines(mutator(x),target)
        pin <- refresh_manifest(path)
        rejected(atlas_read_study(path,pin))
    }
    first_field <- function(line,value) sub("^[^\t]*",value,line)
    last_field <- function(line,value) sub("[^\t]*$",value,line)
    mutate_file("M.tsv",function(x) {x[3L]<-first_field(x[3L],features$probe[1L]);x})
    mutate_file("M.tsv",function(x) {x[1L]<-last_field(x[1L],samples$sample[1L]);x})
    mutate_file("design.tsv",function(x) {x[3L]<-first_field(x[3L],samples$sample[1L]);x})
    mutate_file("design.tsv",function(x) {x[3L]<-first_field(x[3L],"synthetic-unknown");x})
    mutate_file("M.tsv",function(x) x[-2L])
    mutate_file("M.tsv",function(x) {x[2L]<-sub("\t[^\t]*$","",x[2L]);x})
    for (token in c("","NaN","Inf","1e999")) {
        mutate_file("M.tsv",function(x) {x[2L]<-last_field(x[2L],token);x})
    }
    mutate_file("design.tsv",function(x) {x[2L]<-last_field(x[2L],"NA");x})
    mutate_file("design.tsv",function(x) {x[-1L]<-vapply(x[-1L],last_field,character(1),value="0");x})
    set_bundle(path,features,samples,base_design,M)
    rejected(atlas_read_study(path,refresh_manifest(path,scale="beta")))
    rejected(atlas_read_study(path,refresh_manifest(path,scope="clinical")))
    rejected(atlas_read_study(path,paste(rep("0",64L),collapse="")))
    for (change in list(c(2L,"hg19"),c(4L,"-1"),c(4L,"1.5"))) {
        mutate_file("features.tsv",function(x) {
            fields <- strsplit(x[2L],"\t",fixed=TRUE)[[1L]]
            fields[as.integer(change[1L])] <- change[2L]
            x[2L] <- paste(fields,collapse="\t")
            x
        })
    }
    # Unrehashed file changes must fail at the pinned input-byte boundary.
    pin <- set_bundle(path,features,samples,base_design,M)
    cat("\n",file=file.path(path,"M.tsv"),append=TRUE)
    rejected(atlas_read_study(path,pin))
    # Two separate synthetic studies; independent frozen region membership.
    dfeatures <- data.frame(probe=sprintf("synthetic-common-%02d",1:16),build="hg38",chr="chr1",
        start0=c(10,20,30,40,1010,1020,1030,2010,2020,2030,3010,3020,3030,4010,4020,4030))
    dfeatures$end0 <- dfeatures$start0+2
    rfeatures <- dfeatures[c(1:3,5:9,11:16),,drop=FALSE]
    rfeatures$start0[rfeatures$probe=="synthetic-common-16"] <- 4031
    rfeatures$end0 <- rfeatures$start0+2
    rfeatures <- rbind(rfeatures,data.frame(probe="synthetic-rep-only",build="hg38",chr="chr1",start0=50,end0=52))
    ds <- samples
    rs <- samples
    rs$sample <- sub("synthetic-sample","synthetic-rep",rs$sample)
    dx <- base_design
    rx <- base_design[,c("sample","intercept","case","sex","chip2","chip3")]
    rx$sample <- rs$sample
    make_m <- function(f,s,effect) {
        j <- seq_len(nrow(s))
        z <- outer(seq_len(nrow(f)),j,function(i,j) sin(i*j*.31)+cos(i*j*.13)*.4)+
            outer(rep(effect,nrow(f)),s$case)
        dimnames(z) <- list(f$probe,s$sample)
        z
    }
    dm <- make_m(dfeatures,ds,.6)
    rm <- make_m(rfeatures,rs,.4)
    rm["synthetic-common-13",1L] <- NA_real_
    dp <- file.path(root,"discovery")
    rp <- file.path(root,"replication")
    d <- atlas_read_study(dp,set_bundle(dp,dfeatures,ds,dx,dm))
    r <- atlas_read_study(rp,set_bundle(rp,rfeatures,rs,rx,rm))
    preserve_bundle(dp,"discovery-input")
    preserve_bundle(rp,"replication-input")
    frozen <- data.frame(region=atlas_region_id(dfeatures),probe=dfeatures$probe)
    frozen_path <- file.path(root,"frozen.tsv")
    write_tsv(frozen,frozen_path)
    stopifnot(file.copy(frozen_path,file.path(output,"frozen-members.tsv")))
    common <- atlas_common_regions(d,r,frozen_path,atlas_sha256(frozen_path))
    stopifnot(identical(common$audit$status,c("tested","tested","insufficient_common",
        "insufficient_common","coordinate_conflict")),
        identical(common$audit$common_count,c(3L,3L,2L,2L,2L)),
        nrow(common$discovery)==2L,nrow(common$replication)==2L,
        !"synthetic-rep-only" %in% common$members$probe)
    emit(common$audit,"common-audit")
    emit(common$members,"common-members")
    emit(data.frame(study=c("accepted","discovery","replication"),
        manifest_sha256=c(original$manifest_sha256,d$manifest_sha256,r$manifest_sha256)),
        "input-manifests")
    close(common$discovery,rbind("chr1:0:1000"=colMeans(dm[1:3,,drop=FALSE]),
        "chr1:1000:2000"=colMeans(dm[5:7,,drop=FALSE])))
    expected_common <- read.delim(file.path(reference,"expected-common-ols.tsv"),stringsAsFactors=FALSE)
    for (study in c("discovery","replication")) {
        design <- if (study=="discovery") d$design else r$design
        fit <- atlas_fit_family(common[[study]],design)
        emit(data.frame(region=rownames(common[[study]]),common[[study]],check.names=FALSE),
            paste0(study,"-common-scores"))
        emit(fit,paste0(study,"-common-fit"))
        expected <- expected_common[expected_common$study==study,,drop=FALSE]
        stopifnot(nrow(fit)==2L,identical(fit$id,rownames(common[[study]])),
            identical(fit$id,expected$region),all(fit$residual_df==expected$df),
            max(abs(fit$effect-expected$effect))<=1e-10,
            max(abs(fit$ordinary_se-expected$ordinary_se))<=1e-10,
            max(abs(fit$bh-p.adjust(fit$p,"BH")))<=1e-12)
        result_path <- file.path(root,paste0(study,"-fit.tsv"))
        hash <- atlas_write_result(fit,result_path)
        received <- atlas_read_tsv(result_path)
        stopifnot(atlas_sha256(result_path)==hash,identical(received$id,fit$id))
        for (col in names(fit)[-1L]) stopifnot(identical(atlas_numeric(received[[col]]),as.numeric(fit[[col]])))
        rejected(atlas_write_result(fit,result_path))
        stopifnot(atlas_sha256(result_path)==hash)
    }
    # A valid comparison can have no testable regions. Preserve every hold and
    # both zero-row sample axes; do not fit an empty moderation/BH family.
    held <- r
    held$M[,] <- NA_real_
    empty <- atlas_common_regions(d,held,frozen_path,atlas_sha256(frozen_path))
    stopifnot(nrow(empty$audit)==5L,!any(empty$audit$status=="tested"),
        nrow(empty$members)==0L,identical(dim(empty$discovery),c(0L,ncol(d$M))),
        identical(dim(empty$replication),c(0L,ncol(r$M))),
        identical(colnames(empty$discovery),colnames(d$M)),
        identical(colnames(empty$replication),colnames(r$M)))
    emit(empty$audit,"all-held-audit")
    emit(empty$members,"all-held-members")
    rejected(atlas_fit_family(empty$discovery,d$design))
    rejected(atlas_common_regions(d,r,frozen_path,paste(rep("0",64L),collapse="")))
    # Removing a discovery member from a still-large-enough frozen bin must reject.
    write_tsv(frozen[-1L,,drop=FALSE],frozen_path)
    rejected(atlas_common_regions(d,r,frozen_path,atlas_sha256(frozen_path)))
    write_tsv(rbind(frozen,frozen[1L,]),frozen_path)
    rejected(atlas_common_regions(d,r,frozen_path,atlas_sha256(frozen_path)))
    frozen$region[1L] <- "chr1:5000:6000"
    write_tsv(frozen,frozen_path)
    rejected(atlas_common_regions(d,r,frozen_path,atlas_sha256(frozen_path)))
    stopifnot(!atlas_reference_has_duplicate_anchor(dfeatures)[1L])
    duplicated_anchor <- dfeatures
    duplicated_anchor$start0[2L] <- duplicated_anchor$start0[1L]
    duplicated_anchor$end0[2L] <- duplicated_anchor$end0[1L]
    stopifnot(identical(which(atlas_reference_has_duplicate_anchor(duplicated_anchor)),1:2))
    emit(data.frame(metric=c("permutations","expected_rejections","primary_features",
        "sensitivity_features","tested_common_regions","held_common_regions",
        "all_held_regions"),value=c(20L,rejected_count,length(accepted$primary),
        length(accepted$sensitivity),sum(common$audit$status=="tested"),
        sum(common$audit$status!="tested"),nrow(empty$audit))),"checks")
    capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
    writeLines(c("status=passed","scope=synthetic_only","clinical_inference=false",
        "n1_frozen=false"),file.path(output,"disposition.txt"))
    paths <- sort(list.files(output,recursive=TRUE))
    emit(data.frame(file=paths,sha256=unname(vapply(file.path(output,paths),atlas_sha256,
        character(1)))),"output-hashes")
    passed <- TRUE
    cat("Synthetic named-file consumer: 20 permutations, ",rejected_count,
        " expected rejections, complete native fits, common-member and all-held checks passed.\n",sep="")
}
run_tests()
