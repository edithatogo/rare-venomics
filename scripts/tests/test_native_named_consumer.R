#!/usr/bin/env Rscript
# Requires the existing pinned native R/limma environment and #27 exports.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==4L)
source(args[1L])
reference <- normalizePath(args[2L],mustWork=TRUE)
expected_path <- normalizePath(args[3L],mustWork=TRUE)
output <- args[4L]
test_path <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE))
stopifnot(length(test_path)==1L,!file.exists(output),dir.exists(dirname(output)),
    atlas_sha256(expected_path)==
        "027c4c98e33f00c1aa190702cf9935486f3e210ddd9e1f920014b488c9b04abb")
stopifnot(as.character(packageVersion("limma"))=="3.66.0")
root <- tempfile("atlas-named-")
dir.create(root)
run_tests <- function() {
    on.exit(unlink(root,recursive=TRUE),add=TRUE)
    write_tsv <- function(x,path) write.table(x,path,sep="\t",quote=FALSE,
        row.names=FALSE,na="NA")
    read_ref <- function(name) read.delim(file.path(reference,paste0("synthetic-n1-",name,".tsv")),
        check.names=FALSE,stringsAsFactors=FALSE)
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
    rejected <- function(expr) stopifnot(inherits(try(force(expr),silent=TRUE),"try-error"))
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
    close(original$M,M)
    accepted <- atlas_feature_families(original)
    stopifnot(identical(accepted$primary,features$probe[audit$primary]),
        identical(accepted$sensitivity,features$probe[audit$sensitivity]))
    # A parsed study is mutable: reject subsequent axis/role drift rather
    # than calculating case/control missingness against a different sample order.
    bad <- original
    bad$samples <- bad$samples[rev(seq_len(nrow(bad$samples))),,drop=FALSE]
    rejected(atlas_feature_families(bad))
    bad <- original
    bad$samples$case[1L] <- 1L-bad$samples$case[1L]
    rejected(atlas_feature_families(bad))
    bad <- original
    bad$samples$case[1L] <- NA_integer_
    rejected(atlas_feature_families(bad))
    bad <- original
    bad$samples$case[1L] <- 2L
    rejected(atlas_feature_families(bad))
    bad <- original
    bad$samples$sample[1L] <- "not-synthetic"
    colnames(bad$M)[1L] <- "not-synthetic"
    rownames(bad$design)[1L] <- "not-synthetic"
    rejected(atlas_feature_families(bad))
    for (value in c(Inf,-Inf,NaN)) {
        bad <- original
        bad$M[1L,1L] <- value
        rejected(atlas_feature_families(bad))
    }
    bad <- original
    bad$design[1L,"case"] <- 1-bad$design[1L,"case"]
    rejected(atlas_feature_families(bad))
    bad <- original
    bad$design[1L,"intercept"] <- 0
    rejected(atlas_feature_families(bad))
    # Literal missing measurements remain allowed, not converted to zero.
    missing <- original
    missing$M[1L,1L] <- NA_real_
    checked_missing <- atlas_feature_families(missing)
    stopifnot(!checked_missing$audit$primary[1L],
        checked_missing$audit$control_valid[1L]+checked_missing$audit$case_valid[1L]
        ==sum(is.finite(missing$M[1L,])))
    # Test actual full native fit of the accepted file fixture, not just parsing.
    accepted_fits <- list()
    for (family in c("primary","sensitivity")) {
        received <- atlas_fit_family(original$M[accepted[[family]],,drop=FALSE],original$design)
        expected <- read_ref(family)
        stopifnot(identical(received$id,expected$id))
        for (column in c("effect","ordinary_se","moderated_se","residual_df","moderated_df",
            "p","bh","ci_lower","ci_upper")) {
            stopifnot(max(abs(received[[column]]-expected[[column]]))<=1e-10)
        }
        accepted_fits[[family]] <- received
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
    stale_pin <- set_bundle(path,features,samples,base_design,M)
    tampered <- readLines(file.path(path,"M.tsv"))
    tampered[2L] <- last_field(tampered[2L],"0")
    writeLines(tampered,file.path(path,"M.tsv"))
    rejected(atlas_read_study(path,stale_pin))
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
    frozen <- data.frame(region=atlas_region_id(dfeatures),probe=dfeatures$probe)
    frozen_path <- file.path(root,"frozen.tsv")
    write_tsv(frozen,frozen_path)
    common <- atlas_common_regions(d,r,frozen_path,atlas_sha256(frozen_path))
    stopifnot(identical(common$audit$status,c("tested","tested","insufficient_common",
        "insufficient_common","coordinate_conflict")),
        identical(common$audit$common_count,c(3L,3L,2L,2L,2L)),
        nrow(common$discovery)==2L,nrow(common$replication)==2L,
        identical(common$members$probe,sprintf("synthetic-common-%02d",c(1:3,5:7))),
        !"synthetic-rep-only" %in% common$members$probe)
    close(common$discovery,rbind("chr1:0:1000"=colMeans(dm[1:3,,drop=FALSE]),
        "chr1:1000:2000"=colMeans(dm[5:7,,drop=FALSE])))
    close(common$replication,rbind("chr1:0:1000"=colMeans(rm[1:3,,drop=FALSE]),
        "chr1:1000:2000"=colMeans(rm[4:6,,drop=FALSE])))
    expected_common <- read.delim(expected_path,stringsAsFactors=FALSE)
    common_fits <- list()
    for (study in c("discovery","replication")) {
        design <- if (study=="discovery") d$design else r$design
        fit <- atlas_fit_family(common[[study]],design)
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
        before <- sort(list.files(root,all.files=TRUE,recursive=TRUE,include.dirs=TRUE,no..=TRUE))
        rejected(atlas_write_result(fit,result_path))
        stopifnot(atlas_sha256(result_path)==hash,
            identical(before,sort(list.files(root,all.files=TRUE,recursive=TRUE,
                include.dirs=TRUE,no..=TRUE))))
        common_fits[[study]] <- fit
    }
    # Exercise the complete two-study consumer with independently reordered files.
    dperm <- file.path(root,"discovery-permuted")
    rperm <- file.path(root,"replication-permuted")
    d2 <- atlas_read_study(dperm,set_bundle(dperm,dfeatures,ds,dx,dm,
        sample(nrow(dfeatures)),sample(nrow(ds)),sample(nrow(dx))))
    r2 <- atlas_read_study(rperm,set_bundle(rperm,rfeatures,rs,rx,rm,
        sample(nrow(rfeatures)),sample(nrow(rs)),sample(nrow(rx))))
    reordered <- atlas_common_regions(d2,r2,frozen_path,atlas_sha256(frozen_path))
    stopifnot(identical(common$audit,reordered$audit),identical(common$members,reordered$members))
    close(common$discovery,reordered$discovery)
    close(common$replication,reordered$replication)
    # A replication-only duplicate anchor removes both IDs from regional eligibility.
    duplicate_replication <- r
    duplicate_replication$features$start0[15L] <- 10
    duplicate_replication$features$end0[15L] <- 12
    duplicate_common <- atlas_common_regions(d,duplicate_replication,
        frozen_path,atlas_sha256(frozen_path))
    stopifnot(duplicate_common$audit$status[1L]=="insufficient_common",
        duplicate_common$audit$common_count[1L]==2L,
        !"synthetic-common-01" %in% duplicate_common$members$probe,
        duplicate_common$audit$status[2L]=="tested")
    # When every region is held, retain the full audit and both sample axes.
    held_replication <- r
    held_replication$M[,] <- NA_real_
    all_held <- atlas_common_regions(d,held_replication,
        frozen_path,atlas_sha256(frozen_path))
    stopifnot(nrow(all_held$audit)==nrow(common$audit),
        all(all_held$audit$status %in% c("insufficient_common","coordinate_conflict")),
        all(all_held$audit$common_count==0L),nrow(all_held$members)==0L,
        identical(dim(all_held$discovery),c(0L,ncol(d$M))),
        identical(dim(all_held$replication),c(0L,ncol(r$M))),
        identical(colnames(all_held$discovery),colnames(d$M)),
        identical(colnames(all_held$replication),colnames(r$M)))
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

    # Retain actual synthetic inputs and outputs for independent artifact replay.
    # No success receipt is written until every test and evidence export succeeds.
    stopifnot(dir.create(output))
    bundle_files <- c("manifest.tsv","features.tsv","samples.tsv","design.tsv","M.tsv")
    copy_bundle <- function(from,name) {
        dest <- file.path(output,name)
        stopifnot(dir.create(dest),all(file.copy(file.path(from,bundle_files),dest,overwrite=FALSE)),
            identical(unname(vapply(file.path(from,bundle_files),atlas_sha256,character(1))),
                unname(vapply(file.path(dest,bundle_files),atlas_sha256,character(1)))))
    }
    stopifnot(set_bundle(path,features,samples,base_design,M)==original$manifest_sha256)
    copy_bundle(path,"accepted")
    copy_bundle(dp,"discovery")
    copy_bundle(rp,"replication")
    frozen$region <- atlas_region_id(dfeatures)
    write_tsv(frozen,frozen_path)
    stopifnot(atlas_sha256(frozen_path)==common$frozen_sha256,
        file.copy(frozen_path,file.path(output,"frozen-membership.tsv"),overwrite=FALSE))
    atlas_write_result(accepted$audit,file.path(output,"accepted-probe-audit.tsv"))
    for (family in names(accepted_fits)) {
        atlas_write_result(accepted_fits[[family]],file.path(output,paste0("accepted-",family,".tsv")))
    }
    atlas_write_result(common$audit,file.path(output,"common-region-audit.tsv"))
    atlas_write_result(common$members,file.path(output,"common-region-members.tsv"))
    for (study in names(common_fits)) {
        atlas_write_result(data.frame(region=rownames(common[[study]]),common[[study]],
            check.names=FALSE),file.path(output,paste0("common-",study,"-scores.tsv")))
        atlas_write_result(common_fits[[study]],file.path(output,paste0("common-",study,"-fit.tsv")))
    }
    reference_files <- paste0("synthetic-n1-",c("design","probe-audit","primary","sensitivity"),".tsv")
    source_files <- c(args[1L],test_path,file.path(reference,reference_files),expected_path)
    atlas_write_result(data.frame(role=c("consumer_source","test_source",rep("native_reference",4L),
        "independent_OLS_reference"),file=basename(source_files),
        bytes=unname(file.info(source_files)$size),
        sha256=unname(vapply(source_files,atlas_sha256,character(1)))),
        file.path(output,"source-hashes.tsv"))
    emitted <- sort(list.files(output,recursive=TRUE))
    inventory_hash <- atlas_write_result(data.frame(path=emitted,
        bytes=unname(file.info(file.path(output,emitted))$size),
        sha256=unname(vapply(file.path(output,emitted),atlas_sha256,character(1)))),
        file.path(output,"output-hashes.tsv"))
    summary <- data.frame(key=c("scope","status","clinical_inference","scientific_admission",
        "n1_frozen","R_version","limma_version","single_study_permutations",
        "original_invalid_file_cases","stale_file_hash_rejections","common_study_permutations",
        "integrated_duplicate_anchor_cases","all_held_region_cases","overwrite_cleanup_checks",
        "mutated_study_rejections","missing_measurement_recheck","primary_features",
        "sensitivity_features","frozen_regions","tested_common_regions","common_member_probes",
        "accepted_manifest_sha256","discovery_manifest_sha256","replication_manifest_sha256",
        "frozen_membership_sha256","output_inventory_sha256"),
        value=c("synthetic_only","passed","false","false","false",as.character(getRversion()),
            as.character(packageVersion("limma")),"20","18","1","1","1","1","2","10","1",
            length(accepted$primary),length(accepted$sensitivity),nrow(common$audit),
            nrow(common$discovery),nrow(common$members),original$manifest_sha256,
            d$manifest_sha256,r$manifest_sha256,common$frozen_sha256,inventory_hash))
    summary_hash <- atlas_write_result(summary,file.path(output,"summary.tsv"))
    cat("Synthetic named-file consumer: 20 original permutations, 18 original invalid-file cases;\n",
        "stale-hash, two-study permutation, duplicate-anchor, all-held, exclusive-output cleanup,\n",
        "10 mutated-study rejections, explicit NA recheck, complete fit and exact common-member/score checks passed. Evidence summary SHA-256: ",
        summary_hash,"\n",sep="")
}
run_tests()
