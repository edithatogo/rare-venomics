#!/usr/bin/env Rscript
# Requires the existing pinned native R/limma environment and #27 exports.
atlas_test_streaming_m <- function(env) {
    root <- tempfile("atlas-streaming-invented-")
    stopifnot(dir.create(root))
    on.exit(unlink(root,recursive=TRUE),add=TRUE)
    probes <- sprintf("cg%08d",seq_len(4L))
    samples <- sprintf("qc-%04d",seq_len(8L))
    tokens <- c("0","-0","+0",".25","-.25","1.","01.000","1e0","1E+0",
        "1e-307","5e-324","1.7976931348623157e308","-1.7976931348623157e308",
        "1e-999","-1e-999","NA")
    values <- matrix(rep(tokens,length.out=length(probes)*length(samples)),nrow=length(probes))
    lines <- function(x=values,p=probes,s=samples) c(paste(c("probe",s),collapse="\t"),
        vapply(seq_along(p),function(i) paste(c(p[i],x[i,]),collapse="\t"),character(1)))
    bytes <- function(x,ending="\n",terminated=TRUE) charToRaw(paste0(
        paste(x,collapse=ending),if (terminated) ending else ""))
    old_reader <- function(path,p,s) {
        m <- env$atlas_read_tsv(path)
        stopifnot(names(m)[1L]=="probe")
        i <- env$atlas_axis(p,m$probe,env$atlas_candidate_probes)
        j <- env$atlas_axis(s,names(m)[-1L],env$atlas_candidate_samples)
        matrix(env$atlas_numeric(as.matrix(m[i,j+1L,drop=FALSE]),allow_na=TRUE),
            nrow=length(p),dimnames=list(p,s))
    }
    accepted <- rejected <- 0L
    agree <- function(name,payload,valid=FALSE,p=probes,s=samples) {
        path <- file.path(root,paste0(name,".tsv"))
        writeBin(payload,path)
        old <- try(old_reader(path,p,s),silent=TRUE)
        new <- try(env$atlas_read_m(path,p,s,env$atlas_candidate_probes,
            env$atlas_candidate_samples),silent=TRUE)
        if (valid) {
            stopifnot(!inherits(old,"try-error"),!inherits(new,"try-error"),
                identical(dim(old),dim(new)),identical(dimnames(old),dimnames(new)),
                identical(writeBin(as.vector(old),raw(),size=8L,endian="little"),
                    writeBin(as.vector(new),raw(),size=8L,endian="little")))
            accepted <<- accepted+1L
        } else {
            stopifnot(inherits(old,"try-error"),inherits(new,"try-error"))
            rejected <<- rejected+1L
        }
    }
    original <- lines()
    agree("numeric-spellings",bytes(original),TRUE)
    agree("CRLF",bytes(original,"\r\n"),TRUE)
    agree("permuted-axes",bytes(lines(values[4:1,8:1],rev(probes),rev(samples))),TRUE)
    missing <- values
    missing[1L,] <- "NA"
    agree("all-NA-row",bytes(lines(missing)),TRUE)
    for (token in c(""," "," 1","1 ","Inf","-Inf","NaN","na",".","1e","1e309",
        "TRUE","FALSE","1,5","0x1p1","1D2","1#x","1e--3","\"1\"","\u22121")) {
        bad <- values
        bad[1L,1L] <- token
        agree(paste0("numeric-reject-",rejected),bytes(lines(bad)))
    }
    agree("empty-file",raw())
    agree("header-only",bytes(original[1L]))
    agree("missing-final-newline",bytes(original,terminated=FALSE))
    agree("blank-line",bytes(c(original,"")))
    agree("missing-row",bytes(original[-length(original)]))
    agree("duplicate-row",bytes(c(original,original[2L])))
    bad <- original
    bad[2L] <- paste0(bad[2L],"\textra")
    agree("wide-row",bytes(bad))
    bad <- original
    bad[2L] <- sub("\t[^\t]*$","",bad[2L])
    agree("short-row",bytes(bad))
    bad <- original
    bad[2L] <- sub("\t[^\t]*$","\t",bad[2L])
    agree("empty-last-cell",bytes(bad))
    bad <- original
    bad[2L] <- sub(probes[1L],"cg99999999",bad[2L],fixed=TRUE)
    agree("unknown-probe",bytes(bad))
    bad <- original
    bad[2L] <- sub(probes[1L],"synthetic-f1",bad[2L],fixed=TRUE)
    agree("wrong-probe-kind",bytes(bad))
    for (header in c(paste(c("wrong",samples),collapse="\t"),
        paste(c("probe",rep(samples[1L],length(samples))),collapse="\t"),
        paste(c("probe",samples[-1L],""),collapse="\t"),
        paste(c("probe",samples[-1L],"qc-9999"),collapse="\t"))) {
        bad <- original
        bad[1L] <- header
        agree(paste0("header-reject-",rejected),bytes(bad))
    }
    invalid <- bytes(original)
    agree("invalid-UTF8",c(invalid[-length(invalid)],as.raw(255L),as.raw(10L)))
    agree("embedded-NUL",append(invalid,as.raw(0L),after=10L))
    # Cross the real 8192-row chunk boundary with unique decimal spellings.
    big_probes <- sprintf("cg%08d",seq_len(8193L))
    big_samples <- sprintf("qc-%04d",seq_len(22L))
    big <- matrix(sprintf("%.17g",(seq_len(length(big_probes)*length(big_samples))-90000)/1048576),
        nrow=length(big_probes))
    big[1L,1L] <- "NA"
    big[8192L,2L] <- "-0"
    big[8193L,3L] <- "5e-324"
    big_lines <- lines(big,big_probes,big_samples)
    agree("unique-cross-boundary",bytes(big_lines),TRUE,big_probes,big_samples)
    agree("unique-permuted-boundary",bytes(lines(big[8193:1,22:1],rev(big_probes),rev(big_samples))),
        TRUE,big_probes,big_samples)
    duplicate <- big_lines
    duplicate[length(duplicate)] <- sub(big_probes[8193L],big_probes[1L],
        duplicate[length(duplicate)],fixed=TRUE)
    agree("duplicate-across-chunks",bytes(duplicate),FALSE,big_probes,big_samples)
    agree("missing-after-full-chunk",bytes(big_lines[-length(big_lines)]),FALSE,big_probes,big_samples)
    data.frame(key=c("streaming_valid_bitwise_equivalence_cases","streaming_strict_rejection_cases",
        "streaming_max_fixture_rows","streaming_max_fixture_samples"),
        value=c(accepted,rejected,length(big_probes),length(big_samples)))
}

atlas_test_candidate_receiving <- function(module) {
    env <- new.env(parent=globalenv())
    sys.source(module,envir=env)
    streaming_checks <- atlas_test_streaming_m(env)
    root <- tempfile("atlas-candidate-invented-")
    stopifnot(dir.create(root))
    on.exit(unlink(root,recursive=TRUE),add=TRUE)
    j <- seq_len(12L)
    samples <- sprintf("qc-%04d",j)
    probes <- sprintf("cg%08d",seq_len(8L))
    X <- cbind(intercept=1,case=(j-1L)%%2L,sex=((j-1L)%/%2L)%%2L,chip=as.integer(j>6L))
    rownames(X) <- samples
    M <- outer(seq_len(8L),j,function(i,k) ((i*13L+k*k+3L*k*i)%%19L-9L)/8)
    dimnames(M) <- list(probes,samples)
    M[2L,1L] <- NA_real_
    M[3L,1:4] <- NA_real_
    M[4L,1:6] <- NA_real_
    M[5L,] <- NA_real_
    # Prove the unchanged numerical entry is never reached for private axes.
    fit_called <- FALSE
    trace("lmFit",where=asNamespace("limma"),print=FALSE,
        tracer=function() {fit_called <<- TRUE;stop("private fit guard missed")})
    fit_error <- try(env$atlas_fit_family(M[1:2,,drop=FALSE],X),silent=TRUE)
    untrace("lmFit",where=asNamespace("limma"))
    stopifnot(inherits(fit_error,"try-error"),!fit_called)
    rejection_count <- 0L
    rejected <- function(expr) {
        stopifnot(inherits(try(force(expr),silent=TRUE),"try-error"))
        rejection_count <<- rejection_count+1L
    }
    write_tsv <- function(x,path) write.table(x,path,sep="\t",quote=FALSE,
        row.names=FALSE,na="NA")
    bundle <- function(path,scope,feature_ids,sample_ids) {
        stopifnot(dir.create(path))
        write_tsv(data.frame(probe=feature_ids,build="hg38",chr="chr1",
            start0=2L*(seq_along(feature_ids)-1L),end0=2L*seq_along(feature_ids)),
            file.path(path,"features.tsv"))
        write_tsv(data.frame(sample=sample_ids,case=X[,"case"]),file.path(path,"samples.tsv"))
        write_tsv(data.frame(sample=rev(sample_ids),X[12:1,,drop=FALSE],check.names=FALSE),
            file.path(path,"design.tsv"))
        values <- M[8:1,12:1,drop=FALSE]
        colnames(values) <- rev(sample_ids)
        write_tsv(data.frame(probe=rev(feature_ids),values,check.names=FALSE),file.path(path,"M.tsv"))
        refresh(path,scope)
    }
    refresh <- function(path,scope="private_hm450_candidate_no_inference") {
        files <- c("features.tsv","samples.tsv","design.tsv","M.tsv")
        write_tsv(data.frame(key=c("scope","scale",files),value=c(scope,"M_log2_ratio",
            vapply(file.path(path,files),env$atlas_sha256,character(1)))),file.path(path,"manifest.tsv"))
        env$atlas_sha256(file.path(path,"manifest.tsv"))
    }
    candidate_path <- file.path(root,"candidate")
    pin <- bundle(candidate_path,"private_hm450_candidate_no_inference",probes,samples)
    synthetic_path <- file.path(root,"synthetic")
    synthetic_pin <- bundle(synthetic_path,"synthetic_only",paste0("synthetic-f",seq_len(8L)),
        paste0("synthetic-s",j))
    original <- env$atlas_read_study(synthetic_path,synthetic_pin)
    expected <- env$atlas_feature_families(original)
    candidate <- env$atlas_read_candidate_study(candidate_path,pin)
    stopifnot(identical(candidate$M,M),identical(candidate$design,X))
    audit <- env$atlas_candidate_audit(candidate)
    expected_audit <- expected$audit
    rownames(expected_audit) <- rownames(audit)
    stopifnot(identical(audit$probe,probes),identical(audit[,-1L],expected_audit[,-1L]),
        !audit$primary[2L],audit$sensitivity[2L],audit$rank[4L]<ncol(X),
        !audit$sensitivity[4L],all(is.na(candidate$M[5L,])))
    rejected(env$atlas_read_study(candidate_path,pin))
    rejected(env$atlas_read_candidate_study(synthetic_path,synthetic_pin))
    rejected(env$atlas_feature_families(candidate))
    rejected(env$atlas_common_regions(candidate,candidate,"unused","unused"))
    for (change in c("axis","role","scope")) {
        bad <- candidate
        if (change=="axis") bad$samples <- bad$samples[12:1,,drop=FALSE]
        if (change=="role") bad$samples$case[1L] <- 1L-bad$samples$case[1L]
        if (change=="scope") bad$scope <- "synthetic_only"
        rejected(env$atlas_candidate_audit(bad))
    }
    mutate <- function(file,change) {
        path <- file.path(candidate_path,file)
        original_bytes <- readLines(path)
        writeLines(change(original_bytes),path)
        rejected(env$atlas_read_candidate_study(candidate_path,refresh(candidate_path)))
        writeLines(original_bytes,path)
        refresh(candidate_path)
    }
    mutate("features.tsv",function(x) {x[2L]<-sub("cg00000001","synthetic-f1",x[2L]);x})
    mutate("features.tsv",function(x) {x[2L]<-sub("chr1","chrX",x[2L]);x})
    mutate("samples.tsv",function(x) {x[2L]<-sub("qc-0001","qc-9999",x[2L]);x})
    # Rehash mutually consistent files but leave one control: unsupported reader domain.
    sample_bytes <- readLines(file.path(candidate_path,"samples.tsv"))
    design_bytes <- readLines(file.path(candidate_path,"design.tsv"))
    values <- read.delim(file.path(candidate_path,"samples.tsv"),check.names=FALSE)
    values$case <- c(0L,rep(1L,11L))
    write_tsv(values,file.path(candidate_path,"samples.tsv"))
    value_design <- read.delim(file.path(candidate_path,"design.tsv"),check.names=FALSE)
    value_design$case <- values$case[match(value_design$sample,values$sample)]
    write_tsv(value_design,file.path(candidate_path,"design.tsv"))
    rejected(env$atlas_read_candidate_study(candidate_path,refresh(candidate_path)))
    writeLines(sample_bytes,file.path(candidate_path,"samples.tsv"))
    writeLines(design_bytes,file.path(candidate_path,"design.tsv"))
    pin <- refresh(candidate_path)
    # Separate process-visible read/audit path must not invoke any fit/E3 function.
    env$atlas_fit_family <- function(...) stop("fit called by preflight")
    env$atlas_common_regions <- function(...) stop("E3 called by preflight")
    output <- file.path(root,"received")
    env$atlas_candidate_receive(candidate_path,pin,output)
    receipt <- read.delim(file.path(output,"receipt.tsv"),stringsAsFactors=FALSE)
    values <- setNames(receipt$value,receipt$key)
    stopifnot(values[["scope"]]=="private_hm450_candidate_no_inference",
        values[["status"]]=="candidate_input_validated_no_inference",
        values[["disease_effects_fitted"]]=="false",
        values[["family_readiness_report_only"]]=="true",
        values[["manifest_sha256"]]==pin,
        values[["audit_sha256"]]==env$atlas_sha256(file.path(output,"audit.tsv")))
    rejected(env$atlas_candidate_receive(candidate_path,pin,output))
    rbind(data.frame(key=c("scope","status","features","samples","rejections","fit_calls",
        "family_arithmetic_matches_synthetic","scientific_admission","disease_effects_fitted"),
        value=c("invented_candidate_schema_only","passed",8L,12L,rejection_count,0L,"true","false","false")),
        streaming_checks)
}

args <- commandArgs(trailingOnly=TRUE)
if (length(args)==3L && identical(args[3L],"candidate-only")) {
    answer <- atlas_test_candidate_receiving(args[1L])
    stopifnot(dir.create(args[2L],mode="0700"))
    write.table(answer,file.path(args[2L],"candidate-tests.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
    quit(status=0L)
}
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
    candidate_checks <- atlas_test_candidate_receiving(args[1L])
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
    atlas_write_result(candidate_checks,file.path(output,"candidate-preflight-tests.tsv"))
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
