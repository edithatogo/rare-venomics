#!/usr/bin/env Rscript
# Bounded invented coefficient diagnostic, not a full empirical-Bayes family.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==4L,args[2L] %in% c("18","22"),
    args[3L] %in% c("Haswell","Cooperlake"))
root <- args[1L]
n <- as.integer(args[2L])
requested <- args[3L]
out <- file.path(root,requested)
dir.create(out,showWarnings=FALSE)
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0",
    as.character(packageVersion("limma"))=="3.66.0",
    as.character(packageVersion("statmod"))=="1.5.2",
    Sys.getenv("OPENBLAS_CORETYPE")==requested,
    Sys.getenv("OPENBLAS_NUM_THREADS")=="1",Sys.getenv("OMP_NUM_THREADS")=="1")
suppressPackageStartupMessages(library(limma))
capture.output(sessionInfo(),file=file.path(out,"session-info.txt"))
dyn.load(args[4L])
observe_state <- function(suffix="") {
    state <- .Call("blas_state",PACKAGE="blas_rounding_state")
    # Retain raw resolution before checking invariants, including failed runs.
    write.table(data.frame(key=names(state),value=as.character(state)),
        file.path(out,paste0("blas-state",suffix,".tsv")),
        sep="\t",quote=FALSE,row.names=FALSE)
    symbols <- c("openblas_get_config","openblas_get_corename",
        "openblas_get_num_threads","ddot_","dnrm2_","daxpy_")
    reported <- vapply(state[4:9],identity,character(1))
    paths <- vapply(reported,normalizePath,character(1),mustWork=TRUE)
    hashes <- vapply(paths,function(path) {
        hash <- system2("sha256sum",shQuote(path),stdout=TRUE)
        stopifnot(length(hash)==1L,is.null(attr(hash,"status")),
            grepl("^[0-9a-f]{64}  ",hash))
        substr(hash,1L,64L)
    },character(1))
    libraries <- data.frame(state_key=names(reported),symbol=symbols,
        reported_path=unname(reported),path=unname(paths),sha256=unname(hashes))
    write.table(libraries,file.path(out,paste0("symbol-libraries",suffix,".tsv")),
        sep="\t",quote=FALSE,row.names=FALSE)
    list(state=state,libraries=libraries)
}
before <- observe_state()
state <- before$state
stopifnot(identical(state$core,requested),identical(state$threads,1L),
    startsWith(state$configuration,"OpenBLAS 0.3.26 "),
    length(unique(before$libraries$path[1:3]))==1L)
# Packaged libblas entry points may be separate from the OpenBLAS query library.
# These are RTLD_DEFAULT symbol origins, not a trace of internal kernel calls.

read_matrix <- function(name) {
    data <- read.csv(file.path(root,"fixture",name),check.names=FALSE)
    ids <- data[[1L]]
    data <- as.matrix(data[,-1L,drop=FALSE])
    rownames(data) <- ids
    data
}
input <- read_matrix("input_log2.csv")
given_design <- read_matrix("design.csv")
given_contrast <- read_matrix("contrasts.csv")
i <- scan(file.path(root,"feature-numbers.txt"),what=integer(),quiet=TRUE)
stopifnot(length(i)==nrow(input),!anyDuplicated(i),all(i>=1L & i<=408966L))
# Same exact dyadic recipe as the unchanged qualify_rust_scale_oracle.R.
j <- seq_len(n)
case <- (j-1L)%%2L
sex <- (j%/%3L)%%2L
chips <- if (n==22L) 5L else 4L
chip <- ((j-1L)%/%2L)%%chips+1L
batch <- outer(chip,seq.int(2L,chips),"==")
colnames(batch) <- paste0("chip",seq.int(2L,chips))
design <- cbind(intercept=rep(1,n),case=case,sex=sex,batch)
rownames(design) <- sprintf("synthetic-s%02d",j)
M <- matrix(0,nrow=length(i),ncol=n,
    dimnames=list(sprintf("synthetic-f%06d",i),rownames(design)))
for (k in j) {
    M[,k] <- ((i%%23L)-11L)/16 + ((i%%31L)-15L)/16*case[k] +
        sex[k]/8 + chip[k]/16 +
        ((i%%7L)+1L)*(((i%%97L+13L*k+(i%%17L)*k*k)%%29L)-14L)/128
}
M[i%%101L==2L,1L] <- NA_real_
contrast <- matrix(0,nrow=ncol(design),ncol=1L,
    dimnames=list(colnames(design),"case"))
contrast["case",1L] <- 1
stopifnot(identical(M,input),identical(dimnames(design),dimnames(given_design)),
    all(design==given_design),identical(dimnames(contrast),dimnames(given_contrast)),
    all(contrast==given_contrast),anyNA(M),qr(design)$rank==ncol(design))
fit <- contrasts.fit(lmFit(M,design),contrast)
effect <- as.numeric(fit$coefficients[,1L])
unscaled <- as.numeric(fit$stdev.unscaled[,1L])
after <- observe_state("-after")
stopifnot(all(is.finite(effect)),all(is.finite(unscaled)),
    identical(before,after))
hex <- vapply(effect,function(x)
    paste(format(writeBin(x,raw(),size=8L,endian="big")),collapse=""),character(1))
result <- data.frame(feature_id=rownames(M),estimate=sprintf("%.17g",effect),
    estimate_hex=hex,stdev_unscaled=sprintf("%.17g",unscaled),
    sigma=sprintf("%.17g",fit$sigma),
    ordinary_se=sprintf("%.17g",fit$sigma*unscaled),df_residual=fit$df.residual)
write.csv(result,file.path(out,"coefficients.csv"),row.names=FALSE)
writeLines(c("input_binary64_identical=true","design_identical=true",
    "contrast_identical=true","blas_state_unchanged=true",
    "symbol_library_map_unchanged=true"),file.path(out,"verification.txt"))
