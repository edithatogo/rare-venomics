# Run from the repository root with Rscript --vanilla. No network or installation.
program <- parse(file = "scripts/tests/qualify_reference.R", keep.source = FALSE)
position <- function(expression) {
    found <- which(vapply(program, identical, logical(1), y = expression))
    stopifnot(length(found) == 1L)
    found
}
first <- position(quote(repos <- BiocManager::repositories(version = "3.22")))
last <- position(quote(options(repos = repos)))
stopifnot(first < last)

check_repositories <- function(before, expected, stage = "install") {
    saved <- options("repos")
    output <- tempfile()
    dir.create(output)
    on.exit({
        options(saved)
        unlink(output, recursive = TRUE)
    })
    repos <- before
    # Exercise the production selection, options call and repository receipt.
    for (i in seq.int(first + 1L, last + 1L)) eval(program[[i]])
    stopifnot(identical(getOption("repos"), expected))
    path <- file.path(output, "repositories.tsv")
    if (stage == "install") {
        recorded <- read.delim(path, colClasses = "character", check.names = FALSE)
        stopifnot(identical(names(recorded), c("repository", "url")),
                  identical(recorded$repository, names(expected)),
                  identical(recorded$url, unname(expected)))
    } else {
        stopifnot(!file.exists(path))
    }
}

existing <- c(BioCsoft = "https://example.invalid/bioc",
              CRAN = "https://cloud.r-project.org",
              Annotation = "https://example.invalid/annotation")
selected <- existing
selected["CRAN"] <- "https://cran.r-project.org"
check_repositories(existing, selected)
check_repositories(selected, selected)
check_repositories(existing, selected, "technical")
custom <- existing
custom["CRAN"] <- "https://example.invalid/snapshot"
check_repositories(custom, custom)
check_repositories(existing[-2L], existing[-2L])
message("Five offline repository selections passed")
