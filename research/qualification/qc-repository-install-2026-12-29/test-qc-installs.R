# Run from the repository root under R 4.5. This calls no external installer.
source("research/qualification/t09-source-integration-2026-12-27/test-reference-repositories.R")

check_install <- function(stage, before, after, packages, fail = NULL) {
    saved <- options("repos", "timeout", "Ncpus", "warn")
    root <- tempfile()
    dir.create(root)
    on.exit({
        options(saved)
        unlink(root, recursive = TRUE)
    })
    calls <- list()
    bioc <- list(
        version = function() "3.22",
        repositories = function(version) {
            stopifnot(identical(version, "3.22"))
            before
        },
        install = function(pkgs, version, ask, update, Ncpus) {
            stopifnot(identical(version, "3.22"), identical(Ncpus, 2L),
                      identical(ask, FALSE), identical(update, FALSE))
            calls[[length(calls) + 1L]] <<- list(pkgs, getOption("repos"))
            if (identical(fail, "hard")) stop("installer failed")
            if (identical(fail, "missing")) warning("install incomplete")
        }
    )
    # Intercept namespace calls in the original parsed expressions.
    env <- new.env(parent = baseenv())
    env[["::"]] <- function(package, name) {
        key <- as.character(substitute(name))
        stopifnot(identical(substitute(package), quote(BiocManager)), key %in% names(bioc))
        bioc[[key]]
    }
    env$commandArgs <- function(trailingOnly) {
        stopifnot(trailingOnly)
        c(root, root, stage, root)
    }
    env$quit <- function(save, status) {
        stopifnot(identical(save, "no"), identical(status, 0L))
        stop("finished QC install")
    }
    env$write.table <- utils::write.table
    env$packageVersion <- function(...) stop("reference version check")
    env$installed.packages <- function(noCache) {
        stopifnot(identical(noCache, TRUE))
        names <- if (identical(fail, "missing")) packages[-1L] else packages
        matrix(names, ncol = 1L, dimnames = list(names, "Package"))
    }
    loaded <- character()
    env$loadNamespace <- function(package) {
        stopifnot(length(calls) == 1L, identical(package, "MethylAid"))
        loaded <<- c(loaded, package)
        if (identical(fail, "dependency")) stop("no package called hexbin")
        invisible(env)
    }
    warned <- FALSE
    result <- withCallingHandlers(tryCatch({
        for (expr in program) eval(expr, env)
        "unexpected end"
    }, error = conditionMessage), warning = function(w) {
        stopifnot(identical(conditionMessage(w), "install incomplete"))
        warned <<- TRUE
        invokeRestart("muffleWarning")
    })
    stopifnot(identical(warned, identical(fail, "missing")))
    qc <- stage %in% c("qc_cohort_install", "qc_array_install")
    expected <- if (identical(fail, "hard")) {
        "installer failed"
    } else if (identical(fail, "missing")) {
        "Missing QC package after installation"
    } else if (identical(fail, "dependency")) {
        "no package called hexbin"
    } else if (qc) {
        "finished QC install"
    } else "reference version check"
    stopifnot(identical(result, expected), identical(getOption("repos"), after))
    wanted <- if (is.null(packages)) list() else list(list(packages, after))
    stopifnot(identical(calls, wanted))
    should_load <- qc && !identical(fail, "hard") && !identical(fail, "missing")
    stopifnot(identical(loaded, if (should_load) "MethylAid" else character()))
    if (qc) {
        stopifnot(identical(options("timeout", "Ncpus", "warn"), saved[-1L]))
    }
    stopifnot(identical(list.files(root), if (stage == "install") "repositories.tsv" else character()))
}

stages <- list(install = c("sesame", "sesameData", "limma", "missMethyl"),
               qc_cohort_install = "MethylAid",
               qc_array_install = c("MethylAid", "minfi", "IlluminaHumanMethylation450kmanifest"))
for (stage in names(stages)) {
    check_install(stage, existing, selected, stages[[stage]])
    check_install(stage, custom, custom, stages[[stage]])
    check_install(stage, existing[-2L], existing[-2L], stages[[stage]])
    check_install(stage, existing, selected, stages[[stage]], fail = "hard")
    if (stage != "install") {
        for (reason in c("missing", "dependency")) {
            check_install(stage, existing, selected, stages[[stage]], fail = reason)
        }
    }
}
for (stage in c("technical", "limma", "enrichment", "annotation")) {
    check_install(stage, existing, selected, NULL)
}
for (bad in c("qc_c", "qc_a", "qc_install")) {
    env <- new.env(parent = baseenv())
    env$commandArgs <- function(...) c(".", ".", bad, ".")
    result <- tryCatch({
        for (expr in program) {
            eval(expr, env)
            if (exists("scratch", envir = env, inherits = FALSE)) break
        }
        "accepted"
    }, error = conditionMessage)
    stopifnot(!identical(result, "accepted"), !exists("scratch", envir = env, inherits = FALSE))
}
message("Sixteen install cases, four existing non-installation stages and three invalid names passed")
