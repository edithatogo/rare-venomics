#!/usr/bin/env Rscript
# Exact independent mask lineage comparison on the public unrelated technical fixture.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==1L,dir.exists(args[1L]),getRversion()>="4.5.0",getRversion()<"4.6.0")
root <- args[1L]
expected <- c(sesame="1.28.1",sesameData="1.28.0")
stopifnot(identical(vapply(names(expected),function(p) as.character(packageVersion(p)),character(1)),expected))
suppressPackageStartupMessages(library(sesame))
suppressPackageStartupMessages(library(sesameData))
titles <- c("HM450.address","KYCG.HM450.Mask.20220123")
stopifnot(isTRUE(sesameDataCache(titles)))
pins <- c("0c8ee2cb6305d5f4c9be1f3e31aeba432153d579cbf2349fba6e13dbe5c2fc71",
    "89e7956fdeaf251bddfd6b6b0d771e5546af0f0173b9d166ef345ca3daf9c8c5")
sha <- function(p) {
    s <- system2("sha256sum",shQuote(p),stdout=TRUE,stderr=TRUE)
    stopifnot(length(s)==1L,grepl("^[0-9a-f]{64} ",s))
    substr(s,1,64)
}
for (i in seq_along(titles)) {
    p <- tempfile(fileext=".rds")
    saveRDS(sesameDataGet(titles[i]),p,version=3)
    stopifnot(sha(p)==pins[i])
    unlink(p)
}
ids <- sesameDataGet("HM450.address")$ordering$Probe_ID
stopifnot(length(ids)==486427L,!anyDuplicated(ids))
writeLines(ids,file.path(root,"R_original_ids.txt"))
original_order_hash <- sha(file.path(root,"R_original_ids.txt"))
ordering_path <- file.path(root,"C_ordering.tsv.gz")
stopifnot(sha(ordering_path)=="e659fe9983df66a20eacff97b98dd08e225963cead5d512d11d6c38a7e9136f6")
c_ids <- read.delim(gzfile(ordering_path),stringsAsFactors=FALSE,check.names=FALSE)$Probe_ID
stopifnot(length(c_ids)==length(ids),!anyDuplicated(c_ids),!anyNA(c_ids),setequal(c_ids,ids))
ids <- c_ids
writeLines(ids,file.path(root,"R_ids.txt"))
stopifnot(sha(file.path(root,"R_ids.txt"))=="c209c3788843d3f08950806b8dd240aaa0e6646d697a67ba710c11c2903f49ad")
q <- ids %in% getMask("HM450",mask_names="recommended")
bg <- ids %in% getFromNamespace("nonuniqMask","sesame")("HM450")
stopifnot(!anyNA(q),!anyNA(bg),any(q),any(bg))
writeLines(as.character(as.integer(q)),file.path(root,"R_Q.txt"))
writeLines(as.character(as.integer(bg)),file.path(root,"R_BG.txt"))
write.table(data.frame(key=c("scope","address_rds_sha256","mask_rds_sha256","ordered_ids_sha256","original_R_order_sha256",
    "Q_count","background_count","Q_vector_sha256","background_vector_sha256"),
    value=c("complete_independent_reference_mask_diagnostic",pins,sha(file.path(root,"R_ids.txt")),original_order_hash,
    sum(q),sum(bg),sha(file.path(root,"R_Q.txt")),sha(file.path(root,"R_BG.txt")))),
    file.path(root,"mask-oracle-receipt.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
capture.output(sessionInfo(),file=file.path(root,"mask-oracle-session.txt"))
