#!/usr/bin/env Rscript
# Full-sized invented-data receiving and whole-family native limma test.
# No IDATs, real genomic coordinates, biological measurements or cohort admission.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==3L,args[3L] %in% c("22","36"))
source(args[1L])
output <- args[2L]
n <- as.integer(args[3L])
p <- 408966L
stopifnot(dir.exists(output),!file.exists(file.path(output,"receipt.tsv")),
    !file.exists(file.path(output,"stage-times.tsv")),
    getRversion()>="4.5.0",getRversion()<"4.6.0",
    as.character(packageVersion("limma"))=="3.66.0")

# Disjoint R-process intervals. The elapsed clock includes waiting for children.
# Neither self CPU clock includes child processes. Allow ties at clock resolution.
scale_times <- function(ticks) {
    stages <- c("start","construct","write_inputs","read_study","verify_study",
        "release_input","select_families","verify_families",
        "primary_fit","primary_check","primary_summary_gc",
        "sensitivity_fit","sensitivity_check","sensitivity_summary_gc","export_and_recheck")
    stopifnot(identical(names(ticks),stages))
    times <- t(vapply(ticks,function(tick) {
        stopifnot(inherits(tick,"proc_time"))
        tick[c("elapsed","user.self","sys.self")]
    },numeric(3)))
    spans <- diff(times)
    stopifnot(all(is.finite(times)),all(times>=0),all(spans>=0),sum(spans[,1L])>0)
    data.frame(process_id=Sys.getpid(),stage=stages[-1L],
        start_seconds=times[-nrow(times),1L]-times[1L,1L],
        elapsed_seconds=spans[,1L],user_self_seconds=spans[,2L],
        system_self_seconds=spans[,3L],row.names=NULL)
}

run_scale <- function() {
    ticks <- list()
    mark <- function(stage) {
        now <- proc.time()
        stopifnot(is.null(ticks[[stage]]))
        ticks[[stage]] <<- now
        now[["elapsed"]]
    }
    started <- mark("start")
    root <- tempfile("atlas-scale-")
    stopifnot(dir.create(root))
    on.exit(unlink(root,recursive=TRUE),add=TRUE)
    write_tsv <- function(x,path) write.table(x,path,sep="\t",quote=FALSE,
        row.names=FALSE,na="NA")
    i <- seq_len(p)
    j <- seq_len(n)
    kind <- i%%101L
    probes <- sprintf("synthetic-f%06d",i)
    samples <- sprintf("synthetic-s%d-%02d",n,j)
    case <- (j-1L)%%2L
    cov1 <- (j*7L)%%19L-9L
    cov2 <- (j%/%3L)%%2L
    chip <- (j-1L)%%5L+1L
    batch <- outer(chip,2:5,"==")
    colnames(batch) <- paste0("chip",2:5)
    X <- cbind(intercept=rep(1,n),case=case,cov1=cov1,cov2=cov2,batch)
    rownames(X) <- samples
    stopifnot(ncol(X)==8L,qr(X)$rank==8L)
    features <- data.frame(probe=probes,build="hg38",
        chr=ifelse(kind==4L,"chrX","chr1"),start0=2L*(i-1L),end0=2L*i)
    sample_table <- data.frame(sample=samples,case=case)
    # Exact dyadic numbers and varying residual variance, not simulated disease biology.
    M <- matrix(0,nrow=p,ncol=n,dimnames=list(probes,samples))
    for (k in j) {
        M[,k] <- ((i%%23L)-11L)/16 + ((i%%31L)-15L)/16*case[k] +
            cov1[k]/32 + cov2[k]/8 + chip[k]/16 +
            ((i%%7L)+1L)*(((i%%97L+13L*k+(i%%17L)*k*k)%%29L)-14L)/128
    }
    M[kind==0L,] <- NA_real_
    M[kind==1L,case==0L] <- NA_real_
    M[kind %in% c(2L,3L),1L] <- NA_real_
    M[kind==3L,2L] <- NA_real_
    mark("construct")
    # Reverse actual matrix axes and design rows; the named manifests are authoritative.
    write_tsv(features,file.path(root,"features.tsv"))
    write_tsv(sample_table,file.path(root,"samples.tsv"))
    write_tsv(data.frame(sample=samples[rev(j)],X[rev(j),,drop=FALSE],
        check.names=FALSE),file.path(root,"design.tsv"))
    write_tsv(data.frame(probe=probes[rev(i)],M[rev(i),rev(j),drop=FALSE],
        check.names=FALSE),file.path(root,"M.tsv"))
    files <- c("features.tsv","samples.tsv","design.tsv","M.tsv")
    pins <- vapply(file.path(root,files),atlas_sha256,character(1))
    manifest <- file.path(root,"manifest.tsv")
    write_tsv(data.frame(key=c("scope","scale",files),
        value=c("synthetic_only","M_log2_ratio",unname(pins))),manifest)
    pin <- atlas_sha256(manifest)
    read_start <- mark("write_inputs")
    generation_seconds <- read_start-started
    study <- atlas_read_study(root,pin)
    mark("read_study")
    stopifnot(identical(study$M,M),identical(study$design,X),
        identical(study$features$probe,probes),
        identical(study$samples$sample,samples),
        identical(study$samples$case,case))
    read_seconds <- mark("verify_study")-read_start
    rm(M)
    invisible(gc(full=TRUE))
    family_start <- mark("release_input")
    families <- atlas_feature_families(study)
    mark("select_families")
    primary <- which(kind>=5L)
    sensitivity <- which(kind>=5L|kind %in% c(2L,3L))
    stopifnot(identical(families$primary,probes[primary]),
        identical(families$sensitivity,probes[sensitivity]))
    # Never split the native moderation or BH family; group only the OLS oracle.
    rows <- list(primary=primary,sensitivity=sensitivity)
    summaries <- list()
    fit_start <- mark("verify_families")
    family_seconds <- fit_start-family_start
    for (family in names(rows)) {
        # Include selection, matrix slicing and the complete native call in fit.
        selected <- rows[[family]]
        fit <- atlas_fit_family(study$M[selected,,drop=FALSE],study$design)
        mark(paste0(family,"_fit"))
        stopifnot(identical(fit$id,probes[selected]))
        errors <- c(effect=0,ordinary_se=0,df=0)
        for (pattern in c("complete","one_missing","two_missing")) {
            at <- switch(pattern,complete=which(kind[selected]>=5L),
                one_missing=which(kind[selected]==2L),
                two_missing=which(kind[selected]==3L))
            if (!length(at)) next
            keep <- switch(pattern,complete=j,one_missing=j[-1L],
                two_missing=j[-c(1L,2L)])
            design <- X[keep,,drop=FALSE]
            stopifnot(qr(design)$rank==8L)
            df <- length(keep)-ncol(design)
            # Independent normal-equation check for this well-conditioned invented design.
            inv <- solve(crossprod(design))
            Y <- study$M[selected[at],keep,drop=FALSE]
            coeff <- (Y%*%design)%*%inv
            residual <- Y-coeff%*%t(design)
            se <- sqrt(rowSums(residual^2)/df*inv[2L,2L])
            errors["effect"] <- max(errors["effect"],abs(fit$effect[at]-coeff[,2L]))
            errors["ordinary_se"] <- max(errors["ordinary_se"],abs(fit$ordinary_se[at]-se))
            errors["df"] <- max(errors["df"],abs(fit$residual_df[at]-df))
            rm(Y,coeff,residual,se)
        }
        p_error <- max(abs(fit$p-2*pt(-abs(fit$effect/fit$moderated_se),fit$moderated_df)))
        bh_error <- max(abs(fit$bh-p.adjust(fit$p,"BH")))
        half <- qt(.975,fit$moderated_df)*fit$moderated_se
        ci_error <- max(abs(fit$ci_lower-(fit$effect-half)),
            abs(fit$ci_upper-(fit$effect+half)))
        stopifnot(errors["effect"]<=1e-10,errors["ordinary_se"]<=1e-10,
            errors["df"]==0,p_error<=1e-10,bh_error<=1e-12,ci_error<=1e-10)
        checked <- mark(paste0(family,"_check"))
        summaries[[family]] <- data.frame(family=family,features=length(selected),
            effect_error=unname(errors["effect"]),ordinary_se_error=unname(errors["ordinary_se"]),
            df_error=unname(errors["df"]),p_error=p_error,bh_error=bh_error,ci_error=ci_error,
            elapsed_seconds=checked-fit_start)
        rm(fit,half)
        invisible(gc(full=TRUE))
        fit_start <- mark(paste0(family,"_summary_gc"))
    }
    write_tsv(do.call(rbind,summaries),file.path(output,"fit-summary.tsv"))
    stopifnot(atlas_sha256(manifest)==pin,
        identical(vapply(file.path(root,files),atlas_sha256,character(1)),pins))
    write_tsv(data.frame(file=files,bytes=file.info(file.path(root,files))$size,
        sha256=unname(pins)),file.path(output,"input-hashes.tsv"))
    capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
    mark("export_and_recheck")
    write_tsv(scale_times(ticks),file.path(output,"stage-times.tsv"))
    source_path <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE))
    stopifnot(length(source_path)==1L)
    # Linux process high-water RSS, not a container-wide peak.
    hwm <- grep("^VmHWM:",readLines("/proc/self/status"),value=TRUE)
    peak <- if (length(hwm)==1L)
        as.numeric(sub("^VmHWM:[[:space:]]*([0-9]+)[[:space:]]*kB$","\\1",hwm))*1024 else NA_real_
    stopifnot(is.na(peak)||is.finite(peak)&&peak>0)
    write_tsv(data.frame(key=c("status","scope","features","samples","design_columns",
        "primary_features","sensitivity_features","manifest_sha256","consumer_sha256",
        "test_sha256","R_version","limma_version","generation_seconds","read_seconds",
        "family_seconds","elapsed_seconds","peak_process_rss_bytes","scientific_admitted",
        "official_owner_device_accepted","n1_frozen","independent_ebayes_oracle"),
        value=c("passed","synthetic_only",p,n,ncol(X),length(primary),length(sensitivity),pin,
            atlas_sha256(args[1L]),atlas_sha256(source_path),as.character(getRversion()),
            as.character(packageVersion("limma")),generation_seconds,read_seconds,family_seconds,
            proc.time()[["elapsed"]]-started,peak,"false","false","false","false")),
        file.path(output,"receipt.tsv"))
}
run_scale()
