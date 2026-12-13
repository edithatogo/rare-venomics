# Execute unchanged pinned upstream function definitions, with invented values.
args <- commandArgs(TRUE)
stopifnot(length(args) == 3L, getRversion() == "4.5.2")
stopifnot(as.character(packageVersion("dplyr")) == "1.1.4")
invisible(Sys.setlocale("LC_COLLATE", "C"))
source_dir <- args[1L]
fixture_dir <- args[2L]
output <- args[3L]
stopifnot(!file.exists(output))

# Evaluate exact function-definition expressions from verified original files.
# No function body, namespace call or missing-value rule is replaced. The
# vector paths with explicit mapping need dplyr, not sesameData or BiocParallel.
selected <- c("remove_suffix", "betasCollapseToPfx", "convertProbeID", "mLiftOver")
reference <- new.env(parent=globalenv())
loaded <- character()
for (filename in c("sesame.R", "mLiftOver.R")) {
    for (expression in parse(file.path(source_dir, filename), keep.source=TRUE)) {
        if (is.call(expression) && identical(expression[[1L]], as.name("<-")) &&
                is.symbol(expression[[2L]])) {
            name <- as.character(expression[[2L]])
            if (name %in% selected) {
                stopifnot(!(name %in% loaded))
                eval(expression, envir=reference)
                loaded <- c(loaded, name)
            }
        }
    }
}
stopifnot(setequal(loaded, selected))
values <- read.delim(file.path(fixture_dir, "values.tsv"), check.names=FALSE,
                    na.strings="NA", colClasses=c("character", "numeric", "numeric"))
mapping <- read.delim(file.path(fixture_dir, "mapping.tsv"), check.names=FALSE,
                     na.strings="NA", colClasses="character")
stopifnot(identical(names(values), c("Probe_ID", "A", "B")), nrow(values) == 8L)
stopifnot(identical(names(mapping), c("ID_source", "ID_target")), nrow(mapping) == 9L)
result <- list()
for (sample in c("A", "B")) {
    original <- setNames(values[[sample]], values$Probe_ID)
    lifted <- reference$mLiftOver(original, target_platform="EPIC",
        source_platform="EPICv2", mapping=mapping, impute=FALSE, BPPARAM=NULL)
    collapsed <- reference$betasCollapseToPfx(original, BPPARAM=NULL)
    for (method in c("first_source_row", "mean_observed")) {
        received <- if (method == "first_source_row") lifted else collapsed
        result[[length(result)+1L]] <- data.frame(
            method=method, target_id=names(received), assay_id=sample,
            value=vapply(received, function(value) {
                if (is.na(value)) "NA" else format(value, digits=17, trim=TRUE)
            }, character(1)), stringsAsFactors=FALSE)
    }
}
write.table(do.call(rbind, result), file=output, sep="\t", row.names=FALSE,
            quote=FALSE, na="NA")
cat("reference_mode\tunchanged_source_functions_not_installed_sesame_package\n")
cat("R_version\t", as.character(getRversion()), "\n", sep="")
cat("dplyr_version\t", as.character(packageVersion("dplyr")), "\n", sep="")
sessionInfo()
