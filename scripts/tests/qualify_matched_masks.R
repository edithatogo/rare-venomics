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
# Bridge only unmatched canonical controls, not arbitrary biological probes.
align_controls <- function(r_ids, c_order, controls) {
    stopifnot(!anyNA(r_ids),!anyDuplicated(r_ids),
        identical(names(c_order),c("Probe_ID","M","U","col")),
        !anyNA(c_order$Probe_ID),!anyDuplicated(c_order$Probe_ID),
        length(r_ids)==nrow(c_order),!anyNA(controls$Address),
        !anyDuplicated(as.character(controls$Address)),!anyNA(controls$Type))
    native_control_ids <- paste0("ctl_",controls$Address)
    r_only <- setdiff(r_ids,c_order$Probe_ID)
    c_only <- which(!(c_order$Probe_ID %in% r_ids))
    stopifnot(setequal(r_only,native_control_ids),
        length(c_only)==length(native_control_ids),
        all(c_order$col[c_only]=="2"),all(is.na(c_order$M[c_only])),
        !anyNA(c_order$U[c_only]),!anyDuplicated(c_order$U[c_only]),
        setequal(as.character(c_order$U[c_only]),as.character(controls$Address)))
    join <- match(as.character(c_order$U[c_only]),as.character(controls$Address))
    stopifnot(!anyNA(join))
    c_negative <- grepl("negative",c_order$Probe_ID[c_only],ignore.case=TRUE)
    r_negative <- grepl("negative",controls$Type[join],ignore.case=TRUE)
    mapped <- c_order$Probe_ID
    mapped[c_only] <- native_control_ids[join]
    stopifnot(!anyDuplicated(mapped),setequal(mapped,r_ids))
    list(mapped=mapped,aliases=data.frame(C_ID=c_order$Probe_ID[c_only],
        R_ID=mapped[c_only],Address=as.character(c_order$U[c_only]),
        Type=as.character(controls$Type[join]),C_negative=c_negative,
        R_negative=r_negative,stringsAsFactors=FALSE))
}
toy_c <- data.frame(Probe_ID=c("cg1","negative_a","staining_b"),M=c(4L,NA,NA),
    U=c(3L,11L,12L),col=c("G","2","2"),stringsAsFactors=FALSE)
toy_r <- c("ctl_12","cg1","ctl_11")
toy_ctl <- data.frame(Address=c(12L,11L),Type=c("STAINING","NEGATIVE"))
stopifnot(identical(align_controls(toy_r,toy_c,toy_ctl)$mapped,c("cg1","ctl_11","ctl_12")))
for (bad in list(transform(toy_c,Probe_ID=c("cg2","negative_a","staining_b")),
                 transform(toy_c,U=c(3L,11L,11L)))) {
    stopifnot(inherits(try(align_controls(toy_r,bad,toy_ctl),silent=TRUE),"try-error"))
}
# Distinct classification is not an accepted equivalence; it is an
# explicitly measured discrepancy used in a separate controlled diagnostic.
toy_diff <- align_controls(toy_r,transform(toy_c,
    Probe_ID=c("cg1","staining_a","staining_b")),toy_ctl)$aliases
stopifnot(sum(toy_diff$C_negative!=toy_diff$R_negative)==1L,
    toy_diff$Address[toy_diff$C_negative!=toy_diff$R_negative]=="11")
c_order <- read.delim(gzfile(ordering_path),stringsAsFactors=FALSE,check.names=FALSE)
controls <- sesameDataGet("HM450.address")$controls
stopifnot(nrow(controls)==850L)
bridge <- align_controls(ids,c_order,controls)
c_ids <- c_order$Probe_ID
mapped_r_ids <- bridge$mapped
stopifnot(nrow(bridge$aliases)==850L)
write.table(bridge$aliases,file.path(root,"control-aliases.tsv"),sep="\t",
    quote=FALSE,row.names=FALSE)
ids <- c_ids
writeLines(ids,file.path(root,"R_ids.txt"))
stopifnot(sha(file.path(root,"R_ids.txt"))=="c209c3788843d3f08950806b8dd240aaa0e6646d697a67ba710c11c2903f49ad")
q <- mapped_r_ids %in% getMask("HM450",mask_names="recommended")
bg <- mapped_r_ids %in% getFromNamespace("nonuniqMask","sesame")("HM450")
stopifnot(!anyNA(q),!anyNA(bg),any(q),any(bg))
writeLines(as.character(as.integer(q)),file.path(root,"R_Q.txt"))
writeLines(as.character(as.integer(bg)),file.path(root,"R_BG.txt"))
write.table(data.frame(key=c("scope","address_rds_sha256","mask_rds_sha256","ordered_ids_sha256","original_R_order_sha256",
    "Q_count","background_count","Q_vector_sha256","background_vector_sha256","control_alias_count","control_alias_sha256",
    "negative_class_disagreements","C_negative_count","R_negative_count","control_semantics_equal"),
    value=c("complete_independent_reference_mask_diagnostic",pins,sha(file.path(root,"R_ids.txt")),original_order_hash,
    sum(q),sum(bg),sha(file.path(root,"R_Q.txt")),sha(file.path(root,"R_BG.txt")),
    nrow(bridge$aliases),sha(file.path(root,"control-aliases.tsv")),
    sum(bridge$aliases$C_negative!=bridge$aliases$R_negative),
    sum(bridge$aliases$C_negative),sum(bridge$aliases$R_negative),
    all(bridge$aliases$C_negative==bridge$aliases$R_negative))),
    file.path(root,"mask-oracle-receipt.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
capture.output(sessionInfo(),file=file.path(root,"mask-oracle-session.txt"))
