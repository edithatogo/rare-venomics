#!/usr/bin/env Rscript
# SPDX-License-Identifier: GPL-2.0-or-later
# Bounded original-runtime oracle for array-v1. Run only on approved hosted CI.
# Full probe/control inputs and outputs are ephemeral; retain aggregate evidence.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==3L)
prefix <- args[[1L]]
candidate <- args[[2L]]
output <- args[[3L]]
stopifnot(file.exists(candidate),dir.exists(output))
source("scripts/native_cohort_qc.R")
source("tools/sesame-rs/crates/meth-qc/tests/profile_screen.R")
expected_versions <- c(MethylAid="1.44.0",minfi="1.56.0",matrixStats="1.6.0",
    IlluminaHumanMethylation450kmanifest="0.4.0")
comparisons <- list()
hashes <- list()
executions <- list()
started <- proc.time()[["elapsed"]]

record <- function(case,field,pass,rows=1L,max_abs_error=0) {
    comparisons[[length(comparisons)+1L]] <<- data.frame(case=case,field=field,
        rows=rows,pass=isTRUE(pass),max_abs_error=atlas_qc_fmt(max_abs_error))
}
check <- function(case,field,condition) {
    record(case,field,isTRUE(condition))
    if (!isTRUE(condition)) stop(paste(case,field,"contract failed"))
}
compare_numeric <- function(case,field,actual,expected,tolerance=1e-12) {
    shape <- length(actual)==length(expected)
    if (!shape) {
        record(case,field,FALSE,length(expected),Inf)
        return(invisible(FALSE))
    }
    tokens <- as.character(actual)
    actual <- suppressWarnings(as.numeric(tokens))
    lexical <- all(!is.na(tokens) & (tokens=="NA" | is.finite(actual)))
    expected <- as.numeric(expected)
    missing <- identical(is.na(actual),is.na(expected))
    observed <- !is.na(expected)
    valid <- lexical && all(is.finite(actual[observed])) &&
        all(is.finite(expected[observed]))
    errors <- abs(actual[observed]-expected[observed])
    maximum <- if (length(errors) && all(is.finite(errors))) max(errors) else
        if (!length(errors)) 0 else Inf
    record(case,field,missing&&valid&&maximum<=tolerance,length(expected),maximum)
}
read_output <- function(directory,file,header) {
    value <- read.delim(file.path(directory,file),check.names=FALSE,
        colClasses="character",na.strings=NULL)
    stopifnot(identical(names(value),header))
    value
}
remember <- function(case,path) {
    hashes[[length(hashes)+1L]] <<- data.frame(case=case,file=basename(path),
        bytes=file.info(path)$size,sha256=atlas_qc_sha256(path))
}
write_input <- function(value,path) {
    atlas_qc_emit(value,path)
    path
}
run_candidate <- function(case,arguments,expected_success=TRUE) {
    log_path <- tempfile()
    on.exit(unlink(log_path),add=TRUE)
    status <- system2(candidate,shQuote(arguments),stdout=log_path,stderr=log_path,
        timeout=180L)
    executions[[length(executions)+1L]] <<- data.frame(case=case,
        exit_status=status,expected_success=expected_success,
        pass=identical(status==0L,expected_success))
    if (!identical(status==0L,expected_success)) {
        message(paste(readLines(log_path,warn=FALSE),collapse="\n"))
        stop(paste("candidate exit contract failed:",case))
    }
}
native_background <- function(green,red,negative) {
    stopifnot(identical(dimnames(green),dimnames(red)),
        all(negative %in% rownames(green)))
    g <- green[negative,,drop=FALSE]
    r <- red[negative,,drop=FALSE]
    ids <- colnames(g)
    data.frame(assay_id=rep(ids,each=2L),channel=rep(c("Grn","Red"),length(ids)),
        location=as.vector(rbind(matrixStats::colMedians(g,na.rm=TRUE),
            matrixStats::colMedians(r,na.rm=TRUE))),
        scale=as.vector(rbind(matrixStats::colMads(g,na.rm=TRUE),
            matrixStats::colMads(r,na.rm=TRUE))),
        present=as.vector(rbind(colSums(!is.na(g)),colSums(!is.na(r)))),
        missing=as.vector(rbind(colSums(is.na(g)),colSums(is.na(r)))))
}
compare_detection <- function(case,directory,p,background) {
    actual <- read_output(directory,"detection.tsv",
        c("assay_id","probe_id","p","passing","missing"))
    check(case,"complete_detection_axes",
        identical(actual$assay_id,rep(colnames(p),each=nrow(p))) &&
        identical(actual$probe_id,rep(rownames(p),ncol(p))))
    expected <- as.vector(p)
    compare_numeric(case,"complete_detection_probabilities",actual$p,expected)
    record(case,"exact_detection_pass_flags",
        identical(actual$passing,as.character(!is.na(expected)&expected<0.01)),length(expected))
    record(case,"exact_detection_missing_flags",
        identical(actual$missing,as.character(is.na(expected))),length(expected))
    b <- read_output(directory,"background.tsv",
        c("assay_id","channel","location","scale","present","missing"))
    check(case,"background_axes",identical(b$assay_id,background$assay_id) &&
        identical(b$channel,background$channel))
    for (field in c("location","scale")) {
        compare_numeric(case,paste0("background_",field),b[[field]],background[[field]])
    }
    for (field in c("present","missing")) {
        record(case,paste0("background_",field),
            identical(b[[field]],as.character(background[[field]])),nrow(background))
    }
    for (file in c("detection.tsv","background.tsv")) remember(case,file.path(directory,file))
}
native_detection <- NULL

invented_oracle <- function(scratch) {
    # Only annotation lookup is adapted. The original executable detection body
    # and actual R pnorm/matrixStats functions perform every numerical operation.
    values <- c(NA_integer_,0L,seq_len(1000L),2000L,65535L)
    designs <- rep(c("Grn","Red","II"),each=length(values))
    locus <- sprintf("invented-%05d",seq_along(designs))
    maddr <- as.character(2L*seq_along(locus))
    uaddr <- as.character(2L*seq_along(locus)-1L)
    mapping <- data.frame(Name=locus,AddressA=uaddr,AddressB=maddr,design=designs)
    negative <- as.character(100000L+seq_len(5L))
    address <- unique(c(uaddr,maddr[designs!="II"],negative))
    assays <- c("ordinary-z","ordinary-a","even-missing","zero-mad","one-control",
        "green-missing","red-missing","both-missing","high-background","small-mad")
    green <- red <- matrix(1,nrow=length(address),ncol=length(assays),
        dimnames=list(address,assays))
    negative_green <- list(c(80,90,100,110,120),c(50,75,100,125,150),
        c(0,90,110,NA,NA),rep(100,5),c(100,NA,0,NA,0),
        c(0,NA,0,NA,0),c(90,95,100,105,110),rep(NA_real_,5),
        c(50000,55000,60000,65000,65535),c(99,100,101,100,99))
    negative_red <- list(c(90,95,100,105,110),c(70,80,100,120,130),
        c(80,100,120,0,NA),rep(100,5),c(NA,100,0,NA,0),
        c(90,95,100,105,110),c(0,NA,0,NA,0),rep(NA_real_,5),
        c(50000,55000,60000,65000,65535),c(99,100,101,100,101))
    signal_rows <- list()
    negative_rows <- list()
    for (j in seq_along(assays)) {
        m <- rep(values,3L)
        u <- m
        if (j==2L) u[!is.na(u)&u>0] <- pmin(65535,u[!is.na(u)&u>0]+31)
        ig <- designs=="Grn"
        ir <- designs=="Red"
        ii <- designs=="II"
        green[match(maddr[ig],address),j] <- m[ig]
        green[match(uaddr[ig],address),j] <- u[ig]
        red[match(maddr[ir],address),j] <- m[ir]
        red[match(uaddr[ir],address),j] <- u[ir]
        green[match(uaddr[ii],address),j] <- m[ii]
        red[match(uaddr[ii],address),j] <- u[ii]
        green[match(negative,address),j] <- negative_green[[j]]
        red[match(negative,address),j] <- negative_red[[j]]
        signal_rows[[j]] <- data.frame(assay_id=assays[j],probe_id=locus,
            design=designs,methylated=m,unmethylated=u)
        negative_rows[[j]] <- data.frame(assay_id=assays[j],control_id=negative,
            green=negative_green[[j]],red=negative_red[[j]])
    }
    original <- minfi::RGChannelSet(Green=green,Red=red,
        annotation=c(array="IlluminaHumanMethylation450k",annotation="ilmn12.hg19"))
    zeroed <- getFromNamespace("replaceZero","MethylAid")(original)
    annotation_env <- new.env(parent=environment(native_detection))
    annotation_env$getManifestInfo <- function(object,what) {
        stopifnot(identical(what,"locusNames"))
        locus
    }
    annotation_env$getControlAddress <- function(object,controlType) {
        stopifnot(identical(controlType,"NEGATIVE"))
        negative
    }
    annotation_env$getProbeInfo <- function(object,type) {
        design <- switch(type,"I-Green"="Grn","I-Red"="Red","II"="II",
            stop("unexpected native probe query"))
        mapping[mapping$design==design,c("Name","AddressA","AddressB"),drop=FALSE]
    }
    original_body <- body(native_detection)
    oracle <- native_detection
    environment(oracle) <- annotation_env
    stopifnot(identical(body(oracle),original_body),
        identical(formals(oracle),formals(native_detection)))
    p <- oracle(zeroed,na.rm=TRUE)
    stopifnot(identical(dimnames(p),list(locus,assays)))
    signal_path <- write_input(do.call(rbind,signal_rows),file.path(scratch,"invented-signals.tsv"))
    control_path <- write_input(do.call(rbind,negative_rows),file.path(scratch,"invented-negatives.tsv"))
    destination <- file.path(scratch,"invented-result")
    run_candidate("invented_native_detection",c("detect",signal_path,control_path,destination))
    compare_detection("invented_native_detection",destination,p,
        native_background(minfi::getGreen(zeroed),minfi::getRed(zeroed),negative))
    remember("invented_native_detection",signal_path)
    remember("invented_native_detection",control_path)

    # Deterministic common feature/control permutation, with different assay
    # intensities and intentionally unsorted sample names.
    feature_order <- rev(seq_along(locus))
    assay_order <- rev(seq_along(assays))
    permuted_signals <- do.call(rbind,lapply(assay_order,
        function(j) signal_rows[[j]][feature_order,,drop=FALSE]))
    permuted_controls <- do.call(rbind,lapply(assay_order,
        function(j) negative_rows[[j]][5:1,,drop=FALSE]))
    perm_signal <- write_input(permuted_signals,file.path(scratch,"permuted-signals.tsv"))
    perm_control <- write_input(permuted_controls,file.path(scratch,"permuted-negatives.tsv"))
    perm_destination <- file.path(scratch,"permuted-result")
    run_candidate("invented_axis_permutation",c("detect",perm_signal,perm_control,perm_destination))
    compare_detection("invented_axis_permutation",perm_destination,
        p[feature_order,assay_order,drop=FALSE],
        native_background(minfi::getGreen(zeroed)[,assay_order,drop=FALSE],
            minfi::getRed(zeroed)[,assay_order,drop=FALSE],rev(negative)))

    # Negative transport cases must terminate with a nonzero result.
    duplicate <- signal_rows[[1L]][1:3,,drop=FALSE]
    duplicate$probe_id[2L] <- duplicate$probe_id[1L]
    malformed <- write_input(duplicate,file.path(scratch,"duplicate-probe.tsv"))
    run_candidate("duplicate_probe_rejected",c("detect",malformed,control_path,
        file.path(scratch,"duplicate-result")),FALSE)
    mismatched <- do.call(rbind,signal_rows[1:2])
    mismatched$probe_id[nrow(signal_rows[[1L]])+1L] <- "unrelated-axis"
    malformed <- write_input(mismatched,file.path(scratch,"mismatched-axis.tsv"))
    short_controls <- write_input(do.call(rbind,negative_rows[1:2]),
        file.path(scratch,"two-assay-negatives.tsv"))
    run_candidate("mismatched_feature_axis_rejected",c("detect",malformed,short_controls,
        file.path(scratch,"mismatch-result")),FALSE)
    # Exact signal-domain failure cannot be accepted as a floating value.
    invalid <- signal_rows[[1L]]
    invalid$methylated[3L] <- 65536
    malformed <- write_input(invalid,file.path(scratch,"out-of-range-signal.tsv"))
    run_candidate("out_of_range_signal_rejected",c("detect",malformed,control_path,
        file.path(scratch,"range-result")),FALSE)
}

canonical_controls <- function(raw) {
    controls <- as.data.frame(minfi::getProbeInfo(raw,type="Control"))
    old <- c("Color_Channel","Name")
    new <- c("Color","ExtendedType")
    if (all(old %in% names(controls))) names(controls)[match(old,names(controls))] <- new
    stopifnot(all(c("Address","Type","Color","ExtendedType") %in% names(controls)),
        !anyNA(controls$Address),!anyDuplicated(as.character(controls$Address)))
    controls
}
native_control_selection <- function(controls) {
    select <- function(type,expression,exact=FALSE) {
        found <- which(controls$Type==type & if (exact)
            controls$ExtendedType==expression else grepl(expression,controls$ExtendedType))
        stopifnot(length(found)==1L)
        found
    }
    selected <- c(
        select("NON-POLYMORPHIC","NP (C)",TRUE),
        select("NON-POLYMORPHIC","NP (G)",TRUE),
        select("NON-POLYMORPHIC","NP (A)",TRUE),
        select("NON-POLYMORPHIC","NP (T)",TRUE),
        vapply(paste0("C",1:6),function(x) select("BISULFITE CONVERSION I",x),integer(1)),
        select("HYBRIDIZATION","High"),select("HYBRIDIZATION","Low"))
    stopifnot(length(selected)==12L,!anyDuplicated(selected))
    unname(selected)
}
native_control_roles <- function(controls) {
    # Original as.background chooses channels from Type/ExtendedType and the
    # IntGrn/IntRed fields. Its numerical body never consults control Color.
    # Preserve Color as provenance; do not reinterpret annotation labels as channels.
    selected <- native_control_selection(controls)
    roles <- rep("NA",nrow(controls))
    roles[controls$Type=="NEGATIVE"] <- "Both"
    roles[selected] <- c("Grn","Grn","Red","Red",rep("Grn",3L),rep("Red",3L),
        "Grn","Grn")
    roles
}
control_annotation_inventory <- function(controls,roles) {
    stopifnot(is.data.frame(controls),all(c("Type","Color") %in% names(controls)),
        nrow(controls)>0L,nrow(controls)<=65536L,length(roles)==nrow(controls),
        !anyNA(roles),all(roles %in% c("Grn","Red","Both","NA")))
    colors <- as.character(controls$Color)
    missing_color <- is.na(colors)
    colors[missing_color] <- "<missing>"
    kinds <- as.character(controls$Type)
    stopifnot(!anyNA(kinds),all(nchar(kinds)<=128L),all(nchar(colors)<=128L),
        !any(grepl("[\r\n\t]",kinds)),!any(grepl("[\r\n\t]",colors)),
        length(unique(kinds))<=32L)
    rows <- data.frame(type=kinds,native_color=colors,
        native_color_missing=missing_color,method_channel=roles)
    # Original Color is annotation, not a small channel enum. Aggregate only
    # observed tuples; a Cartesian table can expand beyond the input bound.
    inventory <- aggregate(list(controls=rep.int(1L,nrow(rows))),by=rows,FUN=sum)
    stopifnot(nrow(inventory)<=nrow(controls),all(inventory$controls>0L),
        sum(inventory$controls)==nrow(controls))
    inventory
}
record_control_annotation <- function(controls,roles,scratch) {
    inventory <- control_annotation_inventory(controls,roles)
    atlas_qc_emit(inventory,file.path(output,"native-control-colour-inventory.tsv"))
    # Full original public annotation remains ephemeral. Retain only its hash.
    path <- write_input(controls[,c("Address","Type","Color","ExtendedType")],
        file.path(scratch,"native-original-control-annotation.tsv"))
    remember("original_control_annotation_before_method_roles",path)
}
qualify_control_annotation_inventory <- function() {
    palette <- sprintf("synthetic-palette-%03d",seq_len(257L))
    colors <- c(palette,NA_character_,"<missing>",palette[c(1L,257L)],
        NA_character_,"<missing>")
    controls <- data.frame(Type=rep("NEGATIVE",length(colors)),Color=colors)
    roles <- rep("Both",nrow(controls))
    inventory <- control_annotation_inventory(controls,roles)
    check("control_annotation_inventory","all_original_palette_labels",
        nrow(inventory)==259L && all(palette %in% inventory$native_color) &&
        sum(inventory$controls)==nrow(controls))
    expected <- rep.int(1L,length(palette))
    expected[c(1L,257L)] <- 2L
    check("control_annotation_inventory","duplicate_tuple_counts",
        all(inventory$controls[match(palette,inventory$native_color)]==expected))
    sentinel <- inventory[inventory$native_color=="<missing>",,drop=FALSE]
    check("control_annotation_inventory","missing_and_literal_label_distinct",
        nrow(sentinel)==2L && setequal(sentinel$native_color_missing,c(FALSE,TRUE)) &&
        all(sentinel$controls==2L))
    reversed <- rev(seq_len(nrow(controls)))
    check("control_annotation_inventory","order_invariant_complete_inventory",
        identical(inventory,control_annotation_inventory(controls[reversed,,drop=FALSE],
            roles[reversed])))
    malformed <- controls
    malformed$Color[1L] <- "embedded\tseparator"
    missing_type <- controls
    missing_type$Type[1L] <- NA_character_
    too_long <- controls
    too_long$Color[1L] <- paste(rep("x",129L),collapse="")
    too_many <- controls[rep(1L,65537L),,drop=FALSE]
    for (case in c("malformed","missing_type","too_long","too_many")) {
        value <- get(case)
        rejected <- inherits(try(control_annotation_inventory(value,
            rep("Both",nrow(value))),silent=TRUE),"try-error")
        check("control_annotation_inventory",paste0(case,"_rejected"),rejected)
    }
}
qualify_control_roles <- function(controls,roles) {
    changed_colors <- controls
    changed_colors$Color <- rep(c("synthetic-palette","NA"),length.out=nrow(controls))
    check("control_role_transport","original_colour_not_a_channel",
        identical(native_control_roles(changed_colors),roles))
    permutation <- rev(seq_len(nrow(controls)))
    check("control_role_transport","control_order_preserved",
        identical(native_control_roles(controls[permutation,,drop=FALSE]),roles[permutation]))
    selected <- native_control_selection(controls)
    missing <- controls[-selected[1L],,drop=FALSE]
    duplicated <- rbind(controls,controls[selected[1L],,drop=FALSE])
    ambiguous <- controls
    ambiguous$ExtendedType[selected[5L]] <- "C1 C2"
    for (case in c("missing","duplicated","ambiguous")) {
        value <- get(case)
        rejected <- inherits(try(native_control_roles(value),silent=TRUE),"try-error")
        check("control_role_transport",paste0(case,"_subtype_rejected"),rejected)
    }
}
native_intermediates <- function(raw,controls,mu) {
    addresses <- as.character(controls$Address)
    g <- minfi::getGreen(raw)
    r <- minfi::getRed(raw)
    stopifnot(identical(colnames(g),colnames(mu)),identical(colnames(r),colnames(mu)))
    selected <- addresses[native_control_selection(controls)]
    fields <- c("methylated_median","unmethylated_median","np_c_green","np_g_green",
        "np_a_red","np_t_red","bs_c1_green","bs_c2_green","bs_c3_green",
        "bs_c4_red","bs_c5_red","bs_c6_red","hyb_high_green","hyb_low_green")
    rows <- lapply(seq_len(ncol(g)),function(j) {
        v <- vapply(seq_along(selected),function(k)
            if (k %in% c(3,4,8,9,10)) r[selected[k],j] else g[selected[k],j],numeric(1))
        stopifnot(all(is.finite(v)),all(v>0))
        data.frame(assay_id=colnames(g)[j],field=fields,value=unname(c(mu[,j],v)))
    })
    do.call(rbind,rows)
}
native_summary <- function(raw,p) {
    ids <- colnames(raw)
    control <- getFromNamespace("summarizeControls","MethylAid")(raw)
    mu <- getFromNamespace("summarizeMUvalues","MethylAid")(raw)
    stopifnot(identical(colnames(mu),ids),all(is.finite(mu)),all(mu>0),
        identical(colnames(control$R),ids),identical(colnames(control$G),ids))
    summary <- new("summarizedData",
        targets=data.frame(Sample_Name=ids,None=1L,row.names=ids),
        controls=control$TypeControl,Rcontrols=as.matrix(control$R),
        Gcontrols=as.matrix(control$G),MU=mu,
        DPfreq=colSums(p<0.01,na.rm=TRUE)/nrow(p))
    summary@plotdata <- getFromNamespace("prepareData","MethylAid")(summary)
    summary <- getFromNamespace("updateObject","MethylAid")(summary)
    stopifnot(identical(getFromNamespace(".arrayType","MethylAid")(summary),"hm450k"))
    background <- getFromNamespace("as.background","MethylAid")(summary)
    for (name in c("MU","NP","BSI")) {
        stopifnot(setequal(rownames(background[[name]]),ids),
            !anyDuplicated(rownames(background[[name]])))
    }
    hyb <- summary@plotdata[summary@plotdata$Type=="HYBRIDIZATION",,drop=FALSE]
    hyb <- hyb[order(hyb$Samples),,drop=FALSE]
    hyb_ids <- as.character(hyb$Samples[grepl("High",hyb$ExtendedType)])
    stopifnot(length(hyb_ids)==length(ids),setequal(hyb_ids,ids),!anyDuplicated(hyb_ids))
    values <- cbind(MU=background$MU[ids,"x"],OP=background$NP[ids,"x"],
        BS=background$BSI[ids,"x"],
        HC=setNames(background$HYB$x,hyb_ids)[ids],DP=summary@DPfreq[ids])
    stopifnot(identical(dim(values),c(length(ids),5L)),all(is.finite(values)))
    thresholds <- atlas_qc_thresholds
    rows <- do.call(rbind,lapply(seq_along(ids),function(j) {
        value <- values[j,]
        names(value) <- names(thresholds)
        data.frame(assay_id=ids[j],metric=names(thresholds),value=unname(value),
            reference_threshold=unname(thresholds),flagged=unname(atlas_qc_flags(value)),
            detection_total=nrow(p),detection_passing=sum(p[,j]<0.01,na.rm=TRUE),
            detection_missing=sum(is.na(p[,j])))
    }))
    list(summary=rows,intermediates=native_intermediates(raw,canonical_controls(raw),mu))
}
compare_array <- function(case,directory,raw,p,negative,summary) {
    compare_detection(case,directory,p,
        native_background(minfi::getGreen(raw),minfi::getRed(raw),negative))
    mu <- minfi::preprocessRaw(raw)
    methylated <- minfi::getMeth(mu)
    unmethylated <- minfi::getUnmeth(mu)
    stopifnot(setequal(rownames(methylated),rownames(p)),
        !anyDuplicated(rownames(methylated)),
        identical(dimnames(methylated),dimnames(unmethylated)),
        identical(colnames(methylated),colnames(p)))
    # Complete, explicitly checked identity join to the native detection axis.
    order <- match(rownames(p),rownames(methylated))
    stopifnot(!anyNA(order),length(order)==nrow(methylated))
    signals <- read_output(directory,"signals.tsv",
        c("assay_id","probe_id","methylated","unmethylated"))
    check(case,"complete_signal_axes",
        identical(signals$assay_id,rep(colnames(p),each=nrow(p))) &&
        identical(signals$probe_id,rep(rownames(p),ncol(p))))
    compare_numeric(case,"methylated_raw_signals",signals$methylated,
        as.vector(methylated[order,,drop=FALSE]),0)
    compare_numeric(case,"unmethylated_raw_signals",signals$unmethylated,
        as.vector(unmethylated[order,,drop=FALSE]),0)
    native <- summary$summary
    actual <- read_output(directory,"summary.tsv",names(native))
    check(case,"summary_axes",identical(actual$assay_id,native$assay_id) &&
        identical(actual$metric,native$metric))
    compare_numeric(case,"all_five_summary_values",actual$value,native$value)
    compare_numeric(case,"exact_summary_thresholds",actual$reference_threshold,
        native$reference_threshold,0)
    for (field in c("flagged","detection_total","detection_passing","detection_missing")) {
        record(case,paste0("exact_summary_",field),
            identical(actual[[field]],as.character(native[[field]])),nrow(native))
    }
    if (case=="original_HM450_two_position_axis") {
        # Retain only complete aggregate screens from the existing one original
        # public HM450 input in its two transport positions. The downstream
        # receiver projects these exact five named rows; no per-probe export
        # or new normalization/tolerance is added.
        native$value <- atlas_qc_fmt(native$value)
        native$reference_threshold <- atlas_qc_fmt(native$reference_threshold)
        native_path <- file.path(output,"screen-shadow-native.tsv")
        rust_path <- file.path(output,"screen-shadow-rust.tsv")
        atlas_qc_emit(native,native_path)
        atlas_qc_emit(actual,rust_path)
        remember("downstream_screen_shadow",native_path)
        remember("downstream_screen_shadow",rust_path)
    }
    native <- summary$intermediates
    actual <- read_output(directory,"intermediates.tsv",names(native))
    check(case,"intermediate_axes",identical(actual$assay_id,native$assay_id) &&
        identical(actual$field,native$field))
    compare_numeric(case,"all_raw_control_and_mu_intermediates",actual$value,native$value,0)
    for (file in c("signals.tsv","summary.tsv","intermediates.tsv")) {
        remember(case,file.path(directory,file))
    }
}

real_oracle <- function(scratch) {
    paths <- paste0(prefix,c("_Grn.idat","_Red.idat"))
    expected_hashes <- c(
        "80ebef9ba5dcacdd1d0c70da9e06ee3d4c914552240858811704638fcfdfe6bd",
        "0c12f9867f6e8c22056192185a810d2d1436362a67a607e395c66357844612be")
    stopifnot(all(file.exists(paths)),all(file.info(paths)$size==8095289),
        identical(unname(vapply(paths,atlas_qc_sha256,character(1))),expected_hashes))
    for (path in paths) remember("original_public_HM450_pair",path)
    raw <- minfi::read.metharray.exp(targets=data.frame(Basename=prefix,
        Sample_Name="original-technical-fixture"),verbose=FALSE)
    stopifnot(ncol(raw)==1L)
    # Two named positions from ONE original technical fixture test transport.
    # They are explicitly not two people, independent biological samples, or
    # evidence of array/platform-wide admission.
    raw <- raw[,c(1L,1L)]
    ids <- c("technical-z","technical-a")
    colnames(raw) <- ids
    raw <- getFromNamespace("replaceZero","MethylAid")(raw)
    p <- native_detection(raw,na.rm=TRUE)
    stopifnot(identical(colnames(p),ids),!anyDuplicated(rownames(p)),nrow(p)>400000L)
    probes <- do.call(rbind,lapply(c("I-Green","I-Red","II"),function(type) {
        info <- as.data.frame(minfi::getProbeInfo(raw,type=type))
        data.frame(probe_id=as.character(info$Name),
            m_address=if (type=="II") rep(NA_character_,nrow(info)) else as.character(info$AddressB),
            u_address=as.character(info$AddressA),
            channel=switch(type,"I-Green"="Grn","I-Red"="Red","II"="II"))
    }))
    stopifnot(!anyDuplicated(probes$probe_id),setequal(probes$probe_id,rownames(p)),
        nrow(probes)==nrow(p))
    probes <- probes[match(rownames(p),probes$probe_id),,drop=FALSE]
    controls <- canonical_controls(raw)
    roles <- native_control_roles(controls)
    record_control_annotation(controls,roles,scratch)
    qualify_control_roles(controls,roles)
    exported_controls <- data.frame(address=as.character(controls$Address),
        type=as.character(controls$Type),extended_type=as.character(controls$ExtendedType),
        channel=roles)
    manifest <- write_input(probes,file.path(scratch,"native-manifest.tsv"))
    control <- write_input(exported_controls,file.path(scratch,"native-controls.tsv"))
    pair_table <- data.frame(assay_id=ids,green=paths[1L],red=paths[2L])
    pairs <- write_input(pair_table,file.path(scratch,"native-pairs.tsv"))
    destination <- file.path(scratch,"native-array-result")
    run_candidate("original_HM450_two_position_axis",
        c("array",manifest,control,pairs,destination))
    negative <- minfi::getControlAddress(raw,controlType="NEGATIVE")
    expected <- native_summary(raw,p)
    # Reuse one original, never count the two transport positions as people.
    reference <- expected$summary[expected$summary$assay_id==ids[1L],,drop=FALSE]
    timings <- profile_screen(atlas_qc_methylaid,prefix,reference,scratch)
    check("singleton_screen","complete_checked_replay",
        nrow(timings)==13L && !anyDuplicated(timings$stage) &&
        all(is.finite(as.matrix(timings[,3:5]))) && all(timings[,3:5]>=0))
    atlas_qc_emit(timings,file.path(output,"singleton-profile.tsv"))
    compare_array("original_HM450_two_position_axis",destination,raw,p,negative,expected)
    for (path in c(manifest,control,pairs)) remember("original_HM450_two_position_axis",path)

    wrong_role <- exported_controls
    wrong_role$channel[native_control_selection(controls)[1L]] <- "Red"
    malformed_controls <- write_input(wrong_role,file.path(scratch,"wrong-method-channel.tsv"))
    run_candidate("incorrect_selected_method_channel_rejected",
        c("array",manifest,malformed_controls,pairs,file.path(scratch,"wrong-channel-result")),FALSE)

    # Re-run a full native feature/assay permutation, without filtering loci.
    reverse_manifest <- write_input(probes[nrow(probes):1L,,drop=FALSE],
        file.path(scratch,"native-reversed-manifest.tsv"))
    reverse_controls <- write_input(exported_controls[nrow(exported_controls):1L,,drop=FALSE],
        file.path(scratch,"native-reversed-controls.tsv"))
    reverse_pairs <- write_input(pair_table[2:1,,drop=FALSE],
        file.path(scratch,"native-reversed-pairs.tsv"))
    destination <- file.path(scratch,"native-reversed-result")
    run_candidate("original_HM450_axis_permutation",
        c("array",reverse_manifest,reverse_controls,reverse_pairs,destination))
    reordered <- raw[,2:1]
    reordered_p <- p[nrow(p):1L,2:1,drop=FALSE]
    compare_array("original_HM450_axis_permutation",destination,reordered,reordered_p,
        rev(negative),native_summary(reordered,reordered_p))

    duplicate_pairs <- pair_table
    duplicate_pairs$assay_id[2L] <- duplicate_pairs$assay_id[1L]
    malformed <- write_input(duplicate_pairs,file.path(scratch,"duplicate-assay.tsv"))
    run_candidate("duplicate_array_assay_rejected",
        c("array",manifest,control,malformed,file.path(scratch,"duplicate-array-result")),FALSE)
    record("qualification_scope","one_original_technical_input_only",TRUE,1L)
    record("qualification_scope","two_transport_positions_not_independent_samples",TRUE,2L)
}

verify_original_sources <- function(scratch) {
    # Immutable source identities are frozen before candidate execution.
    pins <- c(
        "R/summarization.R"="1da0129a85ec519fa795be336a8a567a9d0fd7cb986bef2dd463773fb6f707d0",
        "R/util.R"="b827cb54b4206406976252c590e47f5dbdb7bc373c4c57df60a2bb74dedcaeca",
        "R/replaceZeros.R"="ca9a06f253165d82a01c2be50823fd5658b6320c4f45dc7ea3819638837a41fd",
        "R/summarizeControls.R"="9c2ff4a4c0b59d13558ffd4be0c29c0aa20b49bb9c3837c9395cb8d778e006d7",
        "R/summarizedData.R"="2d464228b877a18d832985f5687f394bdf3dbd0998a8cff1b9745000c481790a",
        "R/filterControlPlots.R"="8410f9809ba469c3afddc8d826ea645974377fd1207b8e6875debc8b12806df3")
    ordinary <- c("summarizeWholeBunch","detectionP","prepareData","replaceZero","summarizeControls",
        "summarizeMUvalues","rotateData")
    methods <- c("as.background","updateObject")
    verified <- character()
    old_timeout <- getOption("timeout")
    options(timeout=60)
    on.exit(options(timeout=old_timeout),add=TRUE)
    same_function <- function(expected,actual) {
        identical(deparse(formals(expected),width.cutoff=500L),
            deparse(formals(actual),width.cutoff=500L)) &&
        identical(deparse(body(expected),width.cutoff=500L),
            deparse(body(actual),width.cutoff=500L))
    }
    for (relative in names(pins)) {
        path <- file.path(scratch,paste0("source-",basename(relative)))
        url <- paste0("https://raw.githubusercontent.com/bioc/MethylAid/",
            "b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/",relative)
        status <- utils::download.file(url,path,method="libcurl",quiet=TRUE,mode="wb")
        stopifnot(status==0L,file.info(path)$size<65536)
        check("original_source",paste0(relative,"_sha256"),
            identical(atlas_qc_sha256(path),unname(pins[relative])))
        remember("pinned_original_source",path)
        expressions <- parse(path,keep.source=FALSE)
        for (expression in expressions) {
            if (!is.call(expression)) next
            head <- as.character(expression[[1L]])
            if (head=="<-" && length(expression)==3L &&
                is.symbol(expression[[2L]])) {
                name <- as.character(expression[[2L]])
                if (!name %in% ordinary) next
                # Evaluation only constructs the already parsed function; its
                # body is not executed. All numerical oracle calls still use
                # the original installed package namespace.
                reference <- eval(expression[[3L]],envir=baseenv())
                actual <- getFromNamespace(name,"MethylAid")
                check("installed_original_body",name,same_function(reference,actual))
                verified <- c(verified,name)
            } else if (head=="setMethod" && length(expression)>=4L &&
                is.character(expression[[2L]]) &&
                expression[[2L]] %in% methods &&
                identical(expression[[3L]],"summarizedData")) {
                name <- expression[[2L]]
                reference <- eval(expression[[4L]],envir=baseenv())
                actual <- methods::getMethod(name,"summarizedData",
                    where=asNamespace("MethylAid"))
                check("installed_original_body",name,same_function(reference,actual))
                verified <- c(verified,name)
            }
        }
    }
    check("installed_original_body","complete_original_function_family",
        identical(sort(unique(verified)),sort(c(ordinary,methods))))
}

main <- function() {
    capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
    versions <- vapply(names(expected_versions),
        function(package) tryCatch(as.character(packageVersion(package)),
            error=function(error) "not-installed"),character(1))
    bioconductor <- tryCatch(as.character(BiocManager::version()),
        error=function(error) "not-installed")
    atlas_qc_emit(data.frame(package=c("R","Bioconductor",names(versions)),
        version=c(as.character(getRversion()),bioconductor,unname(versions))),
        file.path(output,"runtime-versions.tsv"))
    stopifnot(identical(versions,expected_versions),
        identical(as.character(getRversion()),"4.5.2"),
        identical(bioconductor,"3.22"))
    suppressPackageStartupMessages(library(MethylAid))
    native_detection <<- getFromNamespace("detectionP","MethylAid")
    stopifnot(identical(formals(matrixStats::colMads)$constant,1.4826))
    capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
    scratch <- tempfile("meth-qc-array-v1-")
    dir.create(scratch)
    on.exit(unlink(scratch,recursive=TRUE),add=TRUE)
    verify_original_sources(scratch)
    # Hash installed original bodies independently of the candidate.
    functions <- c("detectionP","replaceZero","summarizeControls","summarizeMUvalues",
        "prepareData")
    for (name in functions) {
        path <- file.path(scratch,paste0(name,"-native-body.txt"))
        writeLines(deparse(getFromNamespace(name,"MethylAid"),width.cutoff=500L),path)
        remember("installed_original_function_body",path)
    }
    for (path in c(candidate,
        "tools/sesame-rs/crates/meth-qc/tests/native_array_oracle.R",
        "tools/sesame-rs/crates/meth-qc/tests/profile_screen.R",
        "tools/sesame-rs/crates/meth-qc/tests/test_profile_screen.R",
        "scripts/native_cohort_qc.R",
        "research/contracts/meth-qc-array-v1.json")) {
        remember("qualification_input",path)
    }
    # Keep the invented control namespace separate from the installed caller.
    source("tools/sesame-rs/crates/meth-qc/tests/test_profile_screen.R",local=new.env(parent=globalenv()))
    qualify_control_annotation_inventory()
    invented_oracle(scratch)
    real_oracle(scratch)
    if (!all(vapply(comparisons,function(row) isTRUE(row$pass),logical(1)))) {
        stop("one or more complete-family comparisons failed")
    }
}
failure <- NULL
tryCatch(main(),error=function(error) failure <<- conditionMessage(error))
if (length(comparisons)) atlas_qc_emit(do.call(rbind,comparisons),
    file.path(output,"array-comparison.tsv"))
if (length(hashes)) atlas_qc_emit(do.call(rbind,hashes),file.path(output,"array-hashes.tsv"))
if (length(executions)) atlas_qc_emit(do.call(rbind,executions),file.path(output,"array-executions.tsv"))
passed <- is.null(failure)
atlas_qc_emit(data.frame(key=c("status","scope","native_R","unique_original_technical_inputs",
    "technical_transport_positions","absolute_tolerance","exact_decisions_and_missingness",
    "source_normal_cdf_revision","source_normal_cdf_blob","elapsed_seconds",
    "scientific_admission","sample_admission","production_default_changed"),
    value=c(if (passed) "passed" else "failed",
        "invented_detection_and_one_original_HM450_input_plus_axis_permutations",
        "4.5.2",1,2,"1e-12","true",
        "de4b0ef2fe1c5e4ff2ef7e53c9d56550e7dfadb1",
        "8006fd6df425521cee5e95d8d88d68de789ba387",
        proc.time()[["elapsed"]]-started,"false","false","false")),
    file.path(output,"array-receipt.tsv"))
if (!passed) {
    atlas_qc_emit(data.frame(status="failed",reason=gsub("[\r\n\t]"," ",failure)),
        file.path(output,"array-failure.tsv"))
    stop(failure)
}
