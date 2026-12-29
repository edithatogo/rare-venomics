# SPDX-License-Identifier: GPL-2.0-or-later
# Diagnostic only. The caller runs once unchanged, then again with timers
# around its local lookups. No namespace, function body or default changes.
profile_screen <- function(screen,prefix,expected,scratch) {
    stopifnot(is.data.frame(expected),nrow(expected)==5L,
        is.double(expected[["value"]]),is.null(dim(expected[["value"]])),
        all(is.finite(expected[["value"]])))
    spans <- list()
    timed <- function(stage,expression) {
        start <- proc.time()
        answer <- force(expression)
        elapsed <- (proc.time()-start)[c("elapsed","user.self","sys.self")]
        stopifnot(is.null(spans[[stage]]),all(is.finite(elapsed)),all(elapsed>=0))
        spans[[stage]] <<- unname(elapsed)
        answer
    }
    wrap <- function(stage,original) {
        force(stage)
        force(original)
        function(...) timed(stage,original(...))
    }
    children <- c("read.metharray.exp","replaceZero","detectionP",
        "summarizeControls","summarizeMUvalues")
    transforms <- c("prepareData","updateObject",".arrayType","as.background")
    # Use fresh parent environments for the two local function copies.
    # Forward every call to the same installed implementation.
    original <- timed("original",screen(prefix))
    diagnostic <- screen
    enclosing <- environment(screen)
    local_calls <- new.env(parent=enclosing)
    local_calls$getFromNamespace <- function(x,ns) {
        stopifnot(identical(ns,"MethylAid"))
        implementation <- get("getFromNamespace",envir=enclosing)(x,ns)
        if (x=="summarizeWholeBunch") {
            nested <- new.env(parent=environment(implementation))
            for (key in children) {
                nested[[key]] <- wrap(key,get(key,envir=parent.env(nested)))
            }
            environment(implementation) <- nested
        } else stopifnot(x %in% transforms)
        wrap(x,implementation)
    }
    environment(diagnostic) <- local_calls
    replay <- timed("instrumented",diagnostic(prefix))
    stopifnot(identical(original,replay),is.data.frame(original),
        identical(dim(original),c(5L,4L)),
        identical(names(original),c("metric","value","reference_threshold","flagged")),
        identical(original$metric,names(atlas_qc_thresholds)),
        identical(original$metric,expected$metric),
        identical(original$reference_threshold,atlas_qc_fmt(expected$reference_threshold)),
        identical(original$flagged,expected$flagged),
        all(abs(as.numeric(original$value)-expected$value)<=1e-12))
    path <- file.path(scratch,"sample-screen.tsv")
    timed("serialize",atlas_qc_emit(original,path))
    reference <- file.path(scratch,"replayed-screen.tsv")
    atlas_qc_emit(replay,reference)
    stopifnot(file.size(path)>0,identical(atlas_qc_sha256(path),atlas_qc_sha256(reference)))
    stages <- c("original",children,"summarizeWholeBunch",transforms,"instrumented","serialize")
    stopifnot(identical(names(spans),stages))
    counters <- do.call(rbind,unname(spans))
    data.frame(stage=stages,
        parent=c("none",rep("summarizeWholeBunch",length(children)),
            rep("instrumented",1L+length(transforms)),"none","none"),
        elapsed_s=counters[,1L],user_self_s=counters[,2L],system_self_s=counters[,3L])
}
