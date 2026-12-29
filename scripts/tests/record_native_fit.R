# Only for the two unmeasured warmups on the fixed invented scale fixture.
native_file <- Sys.getenv("SCALE_PROBE_CONSUMER")
source(native_file)
atlas_fit_family <- local({
    original <- atlas_fit_family
    function(Y,X) {
        fit <- original(Y,X)
        stopifnot(identical(names(fit),c("id","effect","ordinary_se","moderated_se",
            "residual_df","moderated_df","p","bh","ci_lower","ci_upper")),
            nrow(fit) %in% c(388717L,396817L),ncol(Y) %in% c(22L,36L))
        path <- tempfile("rank-replay-")
        on.exit(unlink(path))
        writeBin(serialize(fit,NULL,version=3L,xdr=TRUE),path)
        target <- file.path(Sys.getenv("SCALE_PROBE_OUTPUT"),paste0(nrow(fit),".sha256"))
        stopifnot(!file.exists(target))
        writeLines(atlas_sha256(path),target)
        fit
    }
})
