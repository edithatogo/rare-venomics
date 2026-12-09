#!/usr/bin/env Rscript
# Native per-pair QC only. Selection, adjudication and disease inference are external.

atlas_qc_sha256 <- function(path) {
    value <- system2("sha256sum",shQuote(path),stdout=TRUE,stderr=TRUE)
    stopifnot(length(value)==1L,grepl("^[0-9a-f]{64} ",value))
    substr(value,1L,64L)
}

atlas_qc_emit <- function(value,path) {
    stopifnot(!file.exists(path))
    write.table(value,path,sep="\t",quote=FALSE,row.names=FALSE,na="NA")
}

atlas_qc_fmt <- function(value) ifelse(is.na(value),NA_character_,sprintf("%.17g",value))
atlas_qc_thresholds <- c(MU=10.5,OP=11.75,BS=12.75,HC=13.25,DP=0.95)

atlas_qc_flags <- function(value) {
    stopifnot(identical(names(value),names(atlas_qc_thresholds)),all(is.finite(value)),
        value[["DP"]]>=0,value[["DP"]]<=1)
    value<=atlas_qc_thresholds
}

atlas_qc_valid <- function(beta,p,mask,bead_mask) {
    stopifnot(length(beta)==length(p),length(beta)==length(mask),
        length(beta)==length(bead_mask))
    is.finite(beta)&beta>0&beta<1&is.finite(p)&p>=0&p<=0.05&
        !is.na(mask)&!mask&!is.na(bead_mask)&!bead_mask
}

atlas_qc_references <- function(output) {
    expected <- c(sesame="1.28.1",sesameData="1.28.0",MethylAid="1.44.0",
        minfi="1.56.0",IlluminaHumanMethylation450kmanifest="0.4.0")
    stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0",
        as.character(BiocManager::version())=="3.22")
    versions <- vapply(names(expected),function(p) as.character(packageVersion(p)),character(1))
    stopifnot(identical(versions,expected))
    suppressPackageStartupMessages(library(sesame))
    suppressPackageStartupMessages(library(sesameData))
    catalogue <- sesameDataList(full=TRUE)
    masks <- grep("^KYCG\\.HM450\\.Mask",catalogue$Title,value=TRUE,ignore.case=TRUE)
    required <- unique(c("idatSignature","HM450.address","HM450.probeInfo",masks))
    stopifnot(length(masks)>0L,all(required %in% catalogue$Title),
        isTRUE(sesameDataCache(required)))
    titles <- c("HM450.address","KYCG.HM450.Mask.20220123")
    pins <- c("0c8ee2cb6305d5f4c9be1f3e31aeba432153d579cbf2349fba6e13dbe5c2fc71",
        "89e7956fdeaf251bddfd6b6b0d771e5546af0f0173b9d166ef345ca3daf9c8c5")
    for (i in seq_along(titles)) {
        temporary <- tempfile(fileext=".rds")
        saveRDS(sesameDataGet(titles[i]),temporary,version=3)
        observed <- atlas_qc_sha256(temporary)
        unlink(temporary)
        stopifnot(observed==pins[i])
    }
    manifest <- sesameDataGet("HM450.address")
    ids <- manifest$ordering$Probe_ID
    stopifnot(length(ids)==486427L,!anyNA(ids),!anyDuplicated(ids))
    annotation <- sesameData::sesameData_getManifestGRanges("HM450",genome="hg38")
    stopifnot(inherits(annotation,"GRanges"),length(annotation)>0L,
        length(names(annotation))==length(annotation),!anyNA(names(annotation)),
        all(nzchar(names(annotation))),!anyDuplicated(names(annotation)))
    chr <- as.character(GenomicRanges::seqnames(annotation))
    position <- GenomicRanges::start(annotation)
    end <- GenomicRanges::end(annotation)
    autosomal <- chr %in% paste0("chr",1:22)&is.finite(position)&position>0&
        is.finite(end)&end>=position
    mask_names <- recommendedMaskNames()[["HM450"]]
    stopifnot(all(c("mapping","sub30_copy") %in% mask_names),
        all(mask_names %in% listAvailableMasks("HM450")))
    recommended <- getMask("HM450",mask_names="recommended")
    stopifnot(length(recommended)>0L,!anyNA(recommended))
    cpg <- ids[grepl("^cg[0-9]+$",ids)]
    annotated <- cpg[cpg %in% names(annotation)]
    autosomal_ids <- annotated[annotated %in% names(annotation)[autosomal]]
    eligible <- sort(setdiff(autosomal_ids,recommended),method="radix")
    stopifnot(length(eligible)==408966L,!anyDuplicated(eligible))
    writeLines(eligible,file.path(output,"denominator.txt"))
    denominator_sha <- atlas_qc_sha256(file.path(output,"denominator.txt"))
    stopifnot(denominator_sha=="1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366")
    atlas_qc_emit(data.frame(reference=c(titles,"eligible_ids"),
        sha256=c(pins,denominator_sha)),file.path(output,"references.tsv"))
    list(ids=ids,eligible=eligible,controls=manifest$controls)
}

atlas_qc_methylaid <- function(prefix) {
    # Same native methods and singleton-axis repair as the received #107 comparator.
    suppressPackageStartupMessages(library(MethylAid))
    targets <- data.frame(Basename=prefix,Sample_Name="qc-input",None=1L)
    s <- getFromNamespace("summarizeWholeBunch","MethylAid")(targets,
        rp.zero=TRUE,verbose=FALSE)
    sample_id <- rownames(s@targets)
    stopifnot(length(sample_id)==1L,identical(colnames(s@MU),sample_id),
        identical(names(s@DPfreq),sample_id),identical(dim(s@MU),c(2L,1L)),
        all(is.finite(s@MU)),all(s@MU>0))
    addresses <- as.character(s@controls$Address)
    stopifnot(length(addresses)>0L,!anyNA(addresses),!anyDuplicated(addresses))
    singleton <- function(x) {
        stopifnot(is.matrix(x),ncol(x)==1L,nrow(x)==length(addresses),
            !anyDuplicated(rownames(x)),setequal(rownames(x),addresses))
        if (is.null(colnames(x))) colnames(x) <- sample_id
        stopifnot(identical(colnames(x),sample_id))
        x
    }
    s@Rcontrols <- singleton(s@Rcontrols)
    s@Gcontrols <- singleton(s@Gcontrols)
    s@plotdata <- getFromNamespace("prepareData","MethylAid")(s)
    s <- getFromNamespace("updateObject","MethylAid")(s)
    stopifnot(identical(getFromNamespace(".arrayType","MethylAid")(s),"hm450k"),
        setequal(as.character(s@plotdata$Samples),sample_id))
    d <- s@plotdata
    np <- d[d$Type=="NON-POLYMORPHIC",,drop=FALSE]
    bs <- d[d$Type=="BISULFITE CONVERSION I",,drop=FALSE]
    hyb <- d[d$Type=="HYBRIDIZATION",,drop=FALSE]
    required <- list(np$IntGrn[np$ExtendedType %in% c("NP (C)","NP (G)")],
        np$IntRed[np$ExtendedType %in% c("NP (A)","NP (T)")],
        bs$IntGrn[grepl("C1|C2|C3",bs$ExtendedType)],
        bs$IntRed[grepl("C4|C5|C6",bs$ExtendedType)],
        hyb$IntGrn[grepl("High",hyb$ExtendedType)],
        hyb$IntGrn[grepl("Low",hyb$ExtendedType)])
    stopifnot(identical(lengths(required),c(2L,2L,3L,3L,1L,1L)),
        all(vapply(required,function(x) all(is.finite(x)),logical(1))))
    background <- getFromNamespace("as.background","MethylAid")(s)
    stopifnot(all(vapply(background,function(x) nrow(x)==1L,logical(1))))
    value <- c(MU=background$MU$x,OP=background$NP$x,BS=background$BSI$x,
        HC=background$HYB$x,DP=unname(s@DPfreq))
    data.frame(metric=names(value),value=atlas_qc_fmt(unname(value)),
        reference_threshold=atlas_qc_fmt(unname(atlas_qc_thresholds)),
        flagged=unname(atlas_qc_flags(value)))
}

atlas_qc_sesame <- function(prefix,reference,output) {
    # Use the received native canonical-controls branch; no IDAT/parser/mask port.
    raw <- readIDATpair(prefix,platform="HM450",min_beads=3L)
    stopifnot(identical(raw$Probe_ID,reference$ids),!anyNA(raw$mask))
    canonical <- reference$controls
    stopifnot(is.data.frame(canonical),all(c("Address","Type") %in% names(canonical)),
        nrow(canonical)>0L,!anyNA(canonical$Address),
        !anyDuplicated(as.character(canonical$Address)),!anyNA(canonical$Type),
        all(nzchar(as.character(canonical$Type))))
    address <- as.character(canonical$Address)
    reader <- getFromNamespace("readIDAT","sesame")
    green <- reader(paste0(prefix,"_Grn.idat"))$Quants
    red <- reader(paste0(prefix,"_Red.idat"))$Quants
    stopifnot(!anyDuplicated(rownames(green)),!anyDuplicated(rownames(red)),
        identical(rownames(green),rownames(red)),
        all(c("Mean","NBeads") %in% colnames(green)),
        all(c("Mean","NBeads") %in% colnames(red)))
    g <- as.numeric(green[match(address,rownames(green)),"Mean"])
    r <- as.numeric(red[match(address,rownames(red)),"Mean"])
    available <- is.finite(g)&is.finite(r)
    original <- raw
    attr(raw,"controls") <- NULL
    stopifnot(is.null(attr(raw,"controls")),identical(sdfPlatform(raw),"HM450"),
        identical(names(raw),names(original)),
        all(vapply(names(raw),function(k) identical(raw[[k]],original[[k]]),logical(1))))
    controls <- sesame::controls(raw)
    stopifnot(is.data.frame(controls),all(c("Address","Type","UG","UR") %in% names(controls)),
        identical(as.character(controls$Address),address),
        identical(as.character(controls$Type),as.character(canonical$Type)),
        all(paste0("ctl_",address[available]) %in% raw$Probe_ID),
        identical(as.numeric(controls$UG[available]),g[available]),
        identical(as.numeric(controls$UR[available]),r[available]),
        identical(is.finite(controls$UG)&is.finite(controls$UR),available))
    rm(green,red,original)
    negative_controls <- getFromNamespace("negControls","sesame")
    negative_rows <- grepl("negative",tolower(as.character(canonical$Type)))
    stopifnot(any(negative_rows&available),
        identical(as.numeric(negative_controls(raw)$G),as.numeric(controls$UG[negative_rows])),
        identical(as.numeric(negative_controls(raw)$R),as.numeric(controls$UR[negative_rows])))
    qcd <- prepSesame(raw,"QCD")
    after_qcd <- sesame::controls(qcd)
    negative <- negative_controls(qcd)
    stopifnot(is.null(attr(qcd,"controls")),
        identical(as.character(after_qcd$Address),address),
        identical(as.character(after_qcd$Type),as.character(canonical$Type)),
        nrow(negative)==sum(negative_rows),
        identical(as.numeric(negative$G),as.numeric(after_qcd$UG[negative_rows])),
        identical(as.numeric(negative$R),as.numeric(after_qcd$UR[negative_rows])),
        any(is.finite(negative$G)&is.finite(negative$R)))
    p <- pOOBAH(qcd,return.pval=TRUE,combine.neg=TRUE)
    detected <- pOOBAH(qcd,pval.threshold=0.05,combine.neg=TRUE)
    stopifnot(identical(negative_controls(detected),negative))
    processed <- noob(detected,combine.neg=TRUE)
    beta <- getBetas(processed)
    unmasked <- getBetas(processed,mask=FALSE)
    stopifnot(identical(names(beta),reference$ids),identical(names(p),reference$ids),
        identical(names(unmasked),reference$ids),!anyNA(processed$mask),
        all(is.na(p)|(is.finite(p)&p>=0&p<=1)),
        all(is.na(unmasked)|(is.finite(unmasked)&unmasked>=0&unmasked<=1)),
        all(processed$mask[raw$mask]),all(is.na(beta[raw$mask])),
        all(is.na(beta[processed$mask])),
        identical(beta[!processed$mask],unmasked[!processed$mask]))
    at <- match(reference$eligible,reference$ids)
    stopifnot(!anyNA(at))
    valid <- atlas_qc_valid(beta[at],p[at],processed$mask[at],raw$mask[at])
    reasons <- cbind(bead_or_missing_address=raw$mask[at],
        detection_missing=!is.finite(p[at]),
        detection_above_threshold=is.finite(p[at])&p[at]>0.05,
        processing_mask=processed$mask[at],
        beta_missing_or_nonfinite=!is.finite(unmasked[at]),
        beta_endpoint=is.finite(unmasked[at])&(unmasked[at]==0|unmasked[at]==1))
    stopifnot(!anyNA(reasons),!anyNA(valid),
        identical(unname(valid),unname(rowSums(reasons)==0L)))
    remaining <- rep(TRUE,length(at))
    exclusive <- integer(ncol(reasons))
    for (i in seq_len(ncol(reasons))) {
        exclusive[i] <- sum(remaining&reasons[,i])
        remaining <- remaining&!reasons[,i]
    }
    M <- rep(NA_real_,length(at))
    M[valid] <- log2(beta[at][valid]/(1-beta[at][valid]))
    stopifnot(sum(valid)+sum(exclusive)==408966L,
        identical(unname(remaining),unname(valid)),
        all(is.finite(M[valid])),all(is.na(M[!valid])))
    con <- gzfile(file.path(output,"probe-qc.tsv.gz"),"wt")
    write.table(data.frame(Probe_ID=reference$eligible,pOOBAH=atlas_qc_fmt(p[at]),
        beta=atlas_qc_fmt(beta[at]),unmasked_beta=atlas_qc_fmt(unmasked[at]),M=atlas_qc_fmt(M),
        bead_or_missing_address=raw$mask[at],processing_mask=processed$mask[at],valid=valid),
        con,sep="\t",quote=FALSE,row.names=FALSE,na="NA")
    close(con)
    atlas_qc_emit(data.frame(reason=c(colnames(reasons),"valid"),
        marginal=c(colSums(reasons),sum(valid)),exclusive=c(exclusive,sum(valid))),
        file.path(output,"probe-exclusions.tsv"))
    c(valid=sum(valid),invalid=sum(!valid))
}

atlas_qc_run <- function(prefix,output) {
    old_umask <- Sys.umask("0077")
    on.exit(Sys.umask(old_umask))
    stopifnot(dir.exists(output),length(list.files(output,all.files=TRUE,no..=TRUE))==0L)
    Sys.chmod(output,"0700")
    paths <- paste0(prefix,c("_Grn.idat","_Red.idat"))
    stopifnot(all(file.exists(paths)))
    before <- vapply(paths,atlas_qc_sha256,character(1))
    reference <- atlas_qc_references(output)
    screen <- atlas_qc_methylaid(prefix)
    atlas_qc_emit(screen,file.path(output,"sample-screen.tsv"))
    counts <- atlas_qc_sesame(prefix,reference,output)
    stopifnot(identical(before,vapply(paths,atlas_qc_sha256,character(1))))
    capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
    atlas_qc_emit(data.frame(key=c("scope","status","fixed_denominator","valid_measurements",
        "invalid_measurements","flagged_metrics","scientific_admission","sample_admission",
        "n1_frozen","disease_effects_fitted"),value=c("assay_only_qc_no_inference",
        "native_qc_completed",408966L,unname(counts),sum(screen$flagged),
        "false","false","false","false")),file.path(output,"receipt.tsv"))
    invisible(counts)
}

if (sys.nframe()==0L) {
    args <- commandArgs(trailingOnly=TRUE)
    stopifnot(length(args)==2L)
    atlas_qc_run(args[1L],args[2L])
}
