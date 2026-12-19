#!/usr/bin/env Rscript
# Profile the unchanged reference driver with its original trailing arguments.
driver <- Sys.getenv("PERFORMANCE_R_DRIVER",unset="")
output <- Sys.getenv("PERFORMANCE_R_OUTPUT",unset="")
stopifnot(nzchar(driver),file.exists(driver),nzchar(output),!dir.exists(output))
stopifnot(dir.create(output,recursive=FALSE))
run_profile <- function() {
    profile_output <- normalizePath(output,mustWork=TRUE)
    raw <- file.path(profile_output,"private-Rprof.txt")
    memory <- isTRUE(capabilities("profmem"))
    completed <- FALSE
    Rprof(raw,interval=0.01,memory.profiling=memory,gc.profiling=TRUE)
    on.exit({
        Rprof(NULL)
        tryCatch({
            summary <- summaryRprof(raw,memory=if (memory) "both" else "none")
            frames <- summary$by.total
            keep <- seq_len(min(nrow(frames),128L))
            functions <- data.frame(
                function_name=substr(rownames(frames)[keep],1L,200L),
                total_seconds=frames$total.time[keep],
                self_seconds=frames$self.time[keep],
                positive_memory_delta_mib=if (memory) frames$mem.total[keep] else rep(NA_real_,length(keep)),
                stringsAsFactors=FALSE)
            names(functions)[1L] <- "function"
            write.table(functions,file.path(profile_output,"profile-functions.tsv"),
                sep="\t",quote=FALSE,row.names=FALSE,na="")
            write.table(data.frame(
                metric=c("sampling_seconds","interval_seconds","memory_profiling","completed"),
                value=c(summary$sampling.time,0.01,as.integer(memory),as.integer(completed))),
                file.path(profile_output,"profile-metadata.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
        },finally=unlink(raw))
    },add=TRUE)
    source(driver,local=.GlobalEnv,echo=FALSE,keep.source=TRUE)
    completed <- TRUE
}
run_profile()
