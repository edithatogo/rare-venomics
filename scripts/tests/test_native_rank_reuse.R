#!/usr/bin/env Rscript
# Paired synthetic validation diagnostic. Never source the patch in a production job.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==6L,args[6] %in% c("22","36"),dir.exists(args[5]))
scale <- args[1]
arms <- setNames(args[2:3],c("A","B"))
recorder <- args[4]
output <- args[5]
n <- args[6]
stopifnot(Sys.getenv("OPENBLAS_NUM_THREADS")=="1",Sys.getenv("OMP_NUM_THREADS")=="1")
files <- c(scale=scale,arms,recorder=recorder)
pins <- c(scale="ad83ad002f2df44673a8ee3bf5edaf5a5f361d7d5093e76147e86fb2e4412825",
    A="e8dc8ce1c2d224480b49ba486d22f86a3ce353b08986b6454f79968881915d77",
    B="5d8cabc371cb3062999e81294ae0b421fb1bb9a5673b01f7fb26ba27136e0535",
    recorder="409b078afb302b944cb057636b366b4f47b009dd495ecb4f54feb639ebf3a97b")
reference <- new.env()
sys.source(arms[["A"]],envir=reference)
sha <- reference$atlas_sha256
assert_pins <- function() stopifnot(identical(vapply(files,sha,character(1)),pins))
assert_pins()

# Mask order is critical. Removing two controls leaves the case term estimable.
# Removing both cases has the same count but makes the term unidentifiable.
check_designs <- function(paths) {
    samples <- sprintf("synthetic-s%02d",1:10)
    X <- cbind(intercept=1,case=as.numeric(1:10>=9))
    rownames(X) <- samples
    Y <- outer(1:30,1:10,function(i,j) ((i*j^2+3*i^2*j)%%71)/64)
    dimnames(Y) <- list(paste0("synthetic-f",1:30),samples)
    Y[seq_len(10),1:2] <- NA_real_
    Y[11:19,3:4] <- NA_real_
    Y[20:29,1:2] <- NA_real_
    invalid <- Y
    invalid[11,] <- 0
    invalid[11,9:10] <- NA_real_
    few <- Y
    few[11,1:2] <- NA_real_
    fail <- function(call,reason) {
        msg <- tryCatch({force(call);""},error=conditionMessage)
        stopifnot(grepl(reason,msg,fixed=TRUE))
    }
    fits <- lapply(seq_along(paths),function(arm) {
        target <- new.env(parent=globalenv())
        sys.source(paths[[arm]],envir=target)
        # Count only direct validation on the small controls, outside timing.
        calls <- 0L
        target$qr <- function(...) {
            calls <<- calls+1L
            base::qr(...)
        }
        fit <- target$atlas_fit_family
        value <- fit(Y,X)
        stopifnot(calls==c(30L,4L)[arm])
        singular <- X
        singular[,2] <- 0
        calls <- 0L
        fail(fit(Y[30L,,drop=FALSE],singular),"rank")
        stopifnot(calls==1L)
        fail(fit(invalid,X),"rank")
        fail(fit(few,X),"sum(keep)")
        calls <- 0L
        stopifnot(identical(value,fit(Y,X)),calls==c(30L,4L)[arm])
        value
    })
    stopifnot(identical(fits[[1L]],fits[[2L]]))
}

read_tsv <- function(folder,name) {
    read.delim(file.path(folder,name),colClasses="character",check.names=FALSE)
}
receipt <- function(folder) {
    r <- read_tsv(folder,"receipt.tsv")
    setNames(r$value,r$key)
}
check_times <- function(folder,record,fit,parent) {
    stages <- c("construct","write_inputs","read_study","verify_study",
        "release_input","select_families","verify_families",
        "primary_fit","primary_check","primary_summary_gc",
        "sensitivity_fit","sensitivity_check","sensitivity_summary_gc","export_and_recheck")
    tab <- read_tsv(folder,"stage-times.tsv")
    fields <- c("start_seconds","elapsed_seconds","user_self_seconds","system_self_seconds")
    stopifnot(identical(names(tab),c("process_id","stage",fields)),
        identical(tab$stage,stages),length(unique(tab$process_id))==1L,
        all(grepl("^[1-9][0-9]*$",tab$process_id)))
    seconds <- vapply(tab[fields],as.numeric,numeric(length(stages)))
    span <- seconds[,"elapsed_seconds"]
    child <- as.numeric(record[["elapsed_seconds"]])
    # The exported decimals can round. Parent and child use separate process clocks.
    parts <- c(sum(span[1:2]),sum(span[3:4]),sum(span[6:7]),sum(span[8:9]),sum(span[11:12]))
    totals <- c(record[c("generation_seconds","read_seconds","family_seconds")],fit$elapsed_seconds)
    stopifnot(all(is.finite(seconds)),all(seconds>=0),sum(span)>0,
        max(abs(seconds[,"start_seconds"]-c(0,head(cumsum(span),-1L))))<=1e-8,
        max(abs(parts-as.numeric(totals)))<=1e-8,
        is.finite(child),child>0,sum(span)<=child+1e-8)
    if (!is.null(parent)) stopifnot(is.finite(parent),parent>0,child<=parent+0.01)
}
aggregate <- function(folder,parent=NULL) {
    record <- receipt(folder)
    fit <- read_tsv(folder,"fit-summary.tsv")
    stopifnot(record[["status"]]=="passed",record[["scope"]]=="synthetic_only",
        record[["samples"]]==n,record[["test_sha256"]]==pins[["scale"]],
        identical(fit$family,c("primary","sensitivity")),
        identical(fit$features,c("388717","396817")))
    check_times(folder,record,fit,parent)
    list(input=sha(file.path(folder,"input-hashes.tsv")),
        receipt=record[!names(record) %in% c("consumer_sha256","generation_seconds",
            "read_seconds","family_seconds","elapsed_seconds","peak_process_rss_bytes")],
        fit=fit[names(fit)!="elapsed_seconds"])
}

check_designs(arms)
expected <- aggregate(output)
stopifnot(receipt(output)[["consumer_sha256"]]==pins[["A"]])
target <- file.path(output,"rank-comparison")
stopifnot(dir.create(target))
journal <- file.path(target,"times.tsv")
schedule <- c("AB","AB","BA","BA","AB")
for (block in seq_along(schedule)-1L) {
    for (position in 1:2) {
        arm <- substr(schedule[block+1L],position,position)
        result <- file.path(target,paste0(block,arm))
        stopifnot(dir.create(result))
        warmup <- block==0L
        if (warmup) {
            Sys.setenv(SCALE_PROBE_CONSUMER=arms[[arm]],SCALE_PROBE_OUTPUT=result)
        } else {
            Sys.unsetenv(c("SCALE_PROBE_CONSUMER","SCALE_PROBE_OUTPUT"))
        }
        consumer <- if (warmup) recorder else arms[[arm]]
        argv <- c("--vanilla",shQuote(c(scale,consumer,result,n)))
        start <- proc.time()[["elapsed"]]
        status <- system2(file.path(R.home("bin"),"Rscript"),argv)
        elapsed <- proc.time()[["elapsed"]]-start
        row <- data.frame(block=block,position=position,arm=arm,warmup=warmup,
            samples=n,source_sha256=pins[[arm]],status=status,elapsed_seconds=elapsed)
        first <- block==0L&&position==1L
        write.table(row,journal,quote=FALSE,sep="\t",row.names=FALSE,
            col.names=first,append=!first)
        stopifnot(status==0L,is.finite(elapsed),elapsed>0,identical(aggregate(result,elapsed),expected),
            receipt(result)[["consumer_sha256"]]==sha(consumer))
        if (warmup) {
            digests <- vapply(c("388717","396817"),function(size) {
                value <- readLines(file.path(result,paste0(size,".sha256")))
                stopifnot(length(value)==1L,grepl("^[0-9a-f]{64}$",value))
                value
            },character(1))
            if (position==1L) original <- digests else stopifnot(identical(original,digests))
        }
    }
}
assert_pins()
receipt_path <- file.path(target,"completion.tsv")
proof <- data.frame(status="passed",samples=n,commands=10L,measured_pairs=4L,
    journal_sha256=sha(journal),primary_sha256=original[[1L]],
    sensitivity_sha256=original[[2L]],promotion=FALSE,scientific_admission=FALSE)
temp <- tempfile("pending-",tmpdir=target)
write.table(proof,temp,quote=FALSE,sep="\t",row.names=FALSE)
stopifnot(file.rename(temp,receipt_path))
