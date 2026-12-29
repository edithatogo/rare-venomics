#!/usr/bin/env Rscript
# SPDX-License-Identifier: GPL-2.0-or-later
# Exercise the same call boundaries with invented values and base R only.
source("scripts/native_cohort_qc.R",local=TRUE)
source("tools/sesame-rs/crates/meth-qc/tests/profile_screen.R",local=TRUE)
mock_path <- function(mode="clean") {
    fixture <- new.env(parent=environment(mock_path))
    screen <- function(prefix) {
        result <- getFromNamespace("summarizeWholeBunch","MethylAid")(prefix,rp.zero=TRUE)
        data <- getFromNamespace("prepareData","MethylAid")(result)
        data <- getFromNamespace("updateObject","MethylAid")(data)
        stopifnot(getFromNamespace(".arrayType","MethylAid")(data)=="mock")
        v <- getFromNamespace("as.background","MethylAid")(data)
        data.frame(metric=names(v),value=atlas_qc_fmt(unname(v)),
            reference_threshold=atlas_qc_fmt(unname(atlas_qc_thresholds)),
            flagged=unname(atlas_qc_flags(v)))
    }
    environment(screen) <- fixture
    whole <- function(targets,rp.zero,...) {
        raw <- read.metharray.exp(targets=targets,...)
        if(rp.zero) raw <- replaceZero(raw)
        if (mode=="detection_twice") detectionP(raw,na.rm=TRUE)
        if (mode!="missed") detectionP(raw,na.rm=TRUE)
        summarizeControls(raw)
        summarizeMUvalues(raw)
        raw
    }
    fixture$read.metharray.exp <- function(targets,...)targets
    fixture$replaceZero <- identity
    fixture$detectionP <- function(x,na.rm)stopifnot(na.rm,all(is.finite(x)))
    fixture$summarizeControls <- identity
    fixture$summarizeMUvalues <- identity
    fixture$mode <- mode
    environment(whole) <- fixture
    idx <- 0L
    fixture$getFromNamespace <- function(x,ns){
        stopifnot(identical(ns,"MethylAid"))
        switch(x,summarizeWholeBunch=whole,prepareData=identity,updateObject=identity,
            .arrayType=function(s)"mock",as.background=function(s){
                idx <<- idx+1L
                if(mode=="drift"&&idx==2L)s["MU"] <- s["MU"]+1e-13
                s
            }, stop("not in fixture"))
    }
    screen
}
example <- atlas_qc_thresholds
expected <- data.frame(metric=names(example),value=unname(example),reference_threshold=unname(example),flagged=rep(TRUE,5L))
run <- function(mode="clean",want=expected){
    target <- tempfile()
    stopifnot(dir.create(target))
    on.exit(unlink(target,recursive=TRUE))
    f <- mock_path(mode)
    original <- environment(f)
    report <- profile_screen(f,example,want,target)
    stopifnot(identical(environment(f),original),identical(f(example),f(example)))
    report
}
a <- run()
stopifnot(nrow(a)==13L,ncol(a)==5L,all(is.finite(as.matrix(a[,3:5]))),all(a[,3:5]>=0),
    sum(a$parent=="summarizeWholeBunch")==5L,sum(a$parent=="instrumented")==5L,
    sum(a$parent=="none")==3L)
cases <- c("detection_twice","missed","drift","metric","value","reference_threshold","flagged","absent","list","wide")
for(key in cases) {
    want <- expected
    if (key%in%names(want)) want[[key]][1L] <- switch(key,metric="wrong",value=12,
        reference_threshold=1,flagged=FALSE)
    if(key=="absent")want$value <- NULL
    if(key=="list")want <- as.list(want)
    if(key=="wide")want$value <- I(cbind(want$value,want$value))
    rejected <- tryCatch({run(key,want);FALSE},error=function(e){
        inherits(e,"simpleError")&&grepl("is not TRUE",conditionMessage(e),fixed=TRUE)})
    stopifnot(rejected)
}
cat("OK",nrow(a),"stages and",length(cases),"negative cases\n")
