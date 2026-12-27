# SPDX-License-Identifier: GPL-2.0-only
# Fixed EN07 falsification experiment. Monolithic and fixed disjoint batches
# use the same native functions, global plan and layout/replicate RNG streams.
run_enrichment_known_truth <- function(output, generator, launcher, batch_index=NULL) {
    if(!is.null(batch_index))
        stopifnot(is.integer(batch_index),length(batch_index)==1L,
            !is.na(batch_index),batch_index>=0L,batch_index<8L)
    started <- proc.time()[["elapsed"]]
    if(dir.exists(output) && length(list.files(output,all.files=TRUE,no..=TRUE)))
        stop("Known-truth output must be empty")
    dir.create(output,recursive=TRUE,showWarnings=FALSE)
    output <- normalizePath(output,mustWork=TRUE)
    options(warn=1,digits=17)
    sha256 <- function(path) {
        x <- system2("sha256sum",shQuote(path),stdout=TRUE,stderr=TRUE,timeout=60)
        stopifnot(is.null(attr(x,"status")),length(x)==1L,
            grepl("^[0-9a-f]{64} ",x))
        substr(x,1L,64L)
    }
    emit <- function(x,name,append=FALSE) {
        write.table(x,file.path(output,name),sep="\t",quote=FALSE,
            row.names=FALSE,col.names=!append,append=append,na="NA",eol="\n")
    }
    fmt <- function(x) sprintf("%.17g",x)
    clean <- function(x) substr(gsub("[\t\r\n]"," ",x),1L,512L)
    pins <- c(missMethyl="1.44.0",BiasedUrn="2.0.12",limma="3.66.0",
        org.Hs.eg.db="3.22.0")
    stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0")
    for(package in names(pins))
        stopifnot(requireNamespace(package,quietly=TRUE),
            identical(as.character(packageVersion(package)),unname(pins[[package]])))
    emit(data.frame(package=names(pins),version=unname(pins)),"packages.tsv")
    functions <- list(
        flat=getFromNamespace(".getFlatAnnotation","missMethyl"),
        mapped=missMethyl::getMappedEntrezIDs,
        pwf=getFromNamespace(".estimatePWF","missMethyl"),
        gsameth=missMethyl::gsameth)
    hashes <- vapply(names(functions),function(name) {
        path <- file.path(output,paste0("native-function-",name,".R"))
        writeLines(deparse(functions[[name]],control="all"),path,useBytes=TRUE)
        sha256(path)
    },character(1))
    emit(data.frame(name=names(hashes),sha256=unname(hashes)),"native-functions.tsv")

    # Freeze the entire planned denominator before annotation or candidate work.
    scenarios <- data.frame(
        scenario=c("balanced-null-threshold","density-null-threshold",
            "shared-null-threshold","combined-null-threshold","combined-null-top",
            "combined-weak-threshold","combined-strong-threshold",
            "combined-weak-top","combined-strong-top"),
        layout=c(1L,2L,3L,4L,4L,4L,4L,4L,4L),
        effect=c(1L,1L,1L,1L,1L,2L,5L,2L,5L),
        selection=c("threshold","threshold","threshold","threshold","top",
            "threshold","threshold","top","top"),
        replicates=c(rep(512L,5L),rep(128L,4L)))
    planned <- do.call(rbind,lapply(seq_len(nrow(scenarios)),function(i) {
        s <- scenarios[i,]
        data.frame(case_id=paste0(s$scenario,"--",sprintf("%04d",seq_len(s$replicates))),
            scenario=s$scenario,layout=s$layout,effect=s$effect,
            selection=s$selection,replicate=seq_len(s$replicates))
    }))
    # Interleave scenarios prospectively so a time cap cannot starve later cells.
    planned <- planned[order(planned$replicate,
        match(planned$scenario,scenarios$scenario)),,drop=FALSE]
    rownames(planned) <- NULL
    stopifnot(nrow(planned)==3072L,!anyDuplicated(planned$case_id))
    emit(scenarios,"scenarios.tsv")
    emit(planned,"planned.tsv")
    planned_sets <- c(sprintf("block-%02d",1:8),"overlap","high","low")
    emit(data.frame(case_id=rep(planned$case_id,each=11L),
        set_id=rep(planned_sets,times=nrow(planned))),"planned-results.tsv")
    active_indices <- seq_len(nrow(planned))
    if(!is.null(batch_index)) {
        active_indices <- which((planned$replicate-1L) %% 8L==batch_index)
        assigned <- planned[active_indices,,drop=FALSE]
        stopifnot(nrow(assigned)==384L,
            identical(as.integer(table(factor(assigned$scenario,
                levels=scenarios$scenario))),c(rep(64L,5L),rep(16L,4L))))
        emit(assigned,"assigned-cases.tsv")
        emit(data.frame(case_id=rep(assigned$case_id,each=11L),
            set_id=rep(planned_sets,times=nrow(assigned))),"assigned-results.tsv")
    }

    # Actual unambiguous identifiers label invented relationships. This is not
    # a biological annotation or a claim that invented CpGs occur in hg19.
    eg <- suppressMessages(AnnotationDbi::select(org.Hs.eg.db::org.Hs.eg.db,
        keys=AnnotationDbi::keys(org.Hs.eg.db::org.Hs.eg.db),
        columns=c("ENTREZID","SYMBOL"),keytype="ENTREZID"))
    names(eg) <- c("gene","symbol")
    eg <- unique(eg[!is.na(eg$gene) & !is.na(eg$symbol),,drop=FALSE])
    ambiguous_symbol <- duplicated(eg$symbol) | duplicated(eg$symbol,fromLast=TRUE)
    ambiguous_gene <- duplicated(eg$gene) | duplicated(eg$gene,fromLast=TRUE)
    eg <- eg[!ambiguous_symbol & !ambiguous_gene,,drop=FALSE]
    alias <- suppressWarnings(limma::alias2SymbolTable(eg$symbol))
    eg <- eg[!is.na(alias) & alias==eg$symbol,,drop=FALSE]
    eg <- eg[order(eg$gene,method="radix"),,drop=FALSE]
    stopifnot(nrow(eg)>=128L)
    identities <- data.frame(ordinal=seq_len(128L),eg[seq_len(128L),],
        row.names=NULL)
    stopifnot(!anyDuplicated(identities$gene),!anyDuplicated(identities$symbol),
        all(grepl("^[0-9]+$",identities$gene)))
    emit(identities,"identities.tsv")

    set_indices <- c(setNames(lapply(0:7,function(i) seq.int(16L*i+1L,16L*i+16L)),
        sprintf("block-%02d",1:8)),
        list(overlap=9:24,high=seq.int(2L,128L,by=2L),
            low=seq.int(1L,127L,by=2L)))
    sets <- lapply(set_indices,function(i) identities$gene[i])
    memberships <- do.call(rbind,lapply(seq_along(sets),function(i)
        data.frame(ordinal=i,set_id=names(sets)[i],gene=sets[[i]])))
    stopifnot(length(sets)==11L,nrow(memberships)==272L)
    emit(memberships,"sets.tsv")
    emit(data.frame(set_id=names(sets),genes=lengths(sets),
        effect_cell_causal_genes=vapply(set_indices,function(i) sum(i<=16L),integer(1))),
        "set-truth.tsv")

    layouts <- vector("list",4L)
    for(layout in seq_len(4L)) {
        density <- if(layout %in% c(2L,4L)) rep(c(2L,14L),64L) else rep(8L,128L)
        shared <- layout %in% c(3L,4L)
        memberships_by_probe <- list()
        for(gene in seq_len(128L))
            for(j in seq_len(density[gene]-as.integer(shared)))
                memberships_by_probe[[length(memberships_by_probe)+1L]] <- gene
        if(shared) for(first in seq.int(1L,128L,by=4L))
            memberships_by_probe[[length(memberships_by_probe)+1L]] <- first:(first+3L)
        probes <- sprintf("cg%08d",80000000L+seq_along(memberships_by_probe))
        stopifnot(length(probes)==if(shared) 928L else 1024L,
            sum(lengths(memberships_by_probe))==1024L,
            all(nchar(probes)==10L),!anyDuplicated(probes))
        intended <- data.frame(
            probe=rep(probes,lengths(memberships_by_probe)),
            gene=identities$gene[unlist(memberships_by_probe,use.names=FALSE)],
            group="Body")
        anno <- data.frame(Name=probes,
            UCSC_RefGene_Name=vapply(memberships_by_probe,function(i)
                paste(identities$symbol[i],collapse=";"),character(1)),
            UCSC_RefGene_Group=vapply(memberships_by_probe,function(i)
                paste(rep("Body",length(i)),collapse=";"),character(1)),
            row.names=probes)
        emit(data.frame(layout=layout,ordinal=seq_along(probes),probe=probes),
            "probes.tsv",append=layout>1L)
        emit(data.frame(layout=layout,intended),"pairs.tsv",append=layout>1L)
        native_flat <- functions$flat("450K",anno)
        native_flat[] <- lapply(native_flat,as.character)
        emit(data.frame(layout=layout,ordinal=seq_len(nrow(native_flat)),
            probe=native_flat$cpg,gene=native_flat$entrezid,
            group=native_flat$group,symbol=native_flat$symbol,alias=native_flat$alias),
            "native-flat.tsv",append=layout>1L)
        # Retain an alias mismatch and fail; never replace original mapping.
        stopifnot(identical(native_flat$cpg,intended$probe),
            identical(native_flat$entrezid,intended$gene),
            identical(native_flat$group,intended$group))
        pair_probe <- rep(seq_along(probes),lengths(memberships_by_probe))
        pair_gene <- unlist(memberships_by_probe,use.names=FALSE)
        pair_weight <- rep(1/lengths(memberships_by_probe),lengths(memberships_by_probe))
        frequency <- tabulate(pair_gene,nbins=128L)
        equivalent <- vapply(seq_len(128L),function(i)
            sum(pair_weight[pair_gene==i]),numeric(1))
        stopifnot(sum(equivalent)==length(probes),
            identical(equivalent,as.numeric(density)-if(shared) 0.75 else 0),
            identical(frequency,density))
        layouts[[layout]] <- list(probes=probes,anno=anno,
            pair_probe=pair_probe,pair_gene=pair_gene,pair_weight=pair_weight,
            frequency=frequency,equivalent=equivalent,
            causal=vapply(memberships_by_probe,function(i) any(i<=16L),logical(1)))
    }

    RNGkind("L'Ecuyer-CMRG","Inversion","Rejection")
    set.seed(20261227L)
    stream <- .Random.seed
    streams <- vector("list",4L*512L)
    stream_rows <- vector("list",length(streams))
    for(layout in seq_len(4L)) for(replicate in seq_len(512L)) {
        i <- (layout-1L)*512L+replicate
        streams[[i]] <- stream
        stream_rows[[i]] <- data.frame(layout=layout,replicate=replicate,
            stream=paste(stream,collapse=":"))
        stream <- parallel::nextRNGStream(stream)
    }
    emit(do.call(rbind,stream_rows),"streams.tsv")

    # Exact-binomial limits from established R stats precede all outcomes.
    # Seven simultaneous primary endpoints belong to ORIGINAL GSAMETH only.
    intervals <- list()
    for(n in c(128L,512L)) for(kind in c("primary","pointwise","paired")) {
        tail <- switch(kind,primary=0.05/14,pointwise=0.025,paired=0.0125)
        k <- 0:n
        lower <- upper <- numeric(n+1L)
        lower[1L] <- 0
        lower[-1L] <- stats::qbeta(tail,k[-1L],n-k[-1L]+1L)
        upper[n+1L] <- 1
        upper[-(n+1L)] <- stats::qbeta(1-tail,k[-(n+1L)]+1L,n-k[-(n+1L)])
        intervals[[length(intervals)+1L]] <- data.frame(kind=kind,n=n,k=k,
            tail=fmt(tail),lower=fmt(lower),upper=fmt(upper))
    }
    emit(do.call(rbind,intervals),"intervals.tsv")
    emit(data.frame(case_id=character(),probe=character()),"selected.tsv")
    emit(data.frame(case_id=character(),gene=character(),selected=logical(),
        frequency=integer(),equivalent=character(),fractional=character(),
        pwf=character()),"truth-genes.tsv")
    emit(data.frame(case_id=character(),set_id=character(),N=integer(),
        fractional_DE=character(),DE=character(),draws=character(),
        odds=character(),raw_p=character(),raw_fdr=character(),status=character()),
        "native-results.tsv")
    emit(data.frame(case_id=character(),selected_probes=integer(),
        status=character(),reason=character()),"case-status.tsv")

    native_calls <- 0L
    completed <- 0L
    for(i in active_indices) {
        case <- planned[i,]
        fixture <- layouts[[case$layout]]
        status <- "budget_not_run"
        reason <- "prespecified_540_second_soft_budget"
        selected <- character()
        raw <- NULL
        fractional <- odds <- rep(NA_real_,length(sets))
        draws <- NA_integer_
        if(proc.time()[["elapsed"]]-started<540) {
            assign(".Random.seed",streams[[(case$layout-1L)*512L+case$replicate]],
                envir=.GlobalEnv)
            u <- stats::runif(length(fixture$probes))
            p <- u
            p[fixture$causal] <- u[fixture$causal]^case$effect
            selected_index <- if(case$selection=="threshold") which(p<=0.05) else
                sort(order(p,seq_along(p),method="radix")[
                    seq_len(floor(0.05*length(p)))])
            selected <- fixture$probes[selected_index]
            emit(data.frame(case_id=rep(case$case_id,length(selected)),probe=selected),
                "selected.tsv",append=TRUE)
            selected_pair <- fixture$pair_probe %in% selected_index
            d <- tabulate(fixture$pair_gene[selected_pair],nbins=128L)>0L
            fraction <- vapply(seq_len(128L),function(gene)
                min(1,sum(fixture$pair_weight[selected_pair &
                    fixture$pair_gene==gene])),numeric(1))
            pwf <- functions$pwf(as.integer(d),fixture$equivalent)
            draws <- sum(d)
            fractional <- vapply(set_indices,function(index) sum(fraction[index]),numeric(1))
            odds <- vapply(set_indices,function(index)
                mean(pwf[index])/mean(pwf[-index]),numeric(1))
            emit(data.frame(case_id=case$case_id,gene=identities$gene,selected=d,
                frequency=fixture$frequency,equivalent=fmt(fixture$equivalent),
                fractional=fmt(fraction),pwf=fmt(pwf)),"truth-genes.tsv",append=TRUE)
            native_calls <- native_calls+1L
            value <- tryCatch(list(value=functions$gsameth(
                sig.cpg=selected,all.cpg=fixture$probes,collection=sets,
                array.type="450K",anno=fixture$anno,plot.bias=FALSE,
                prior.prob=TRUE,equiv.cpg=TRUE,fract.counts=TRUE,
                genomic.features="ALL",sig.genes=FALSE)),
                error=function(error) list(error=clean(conditionMessage(error))))
            if(!is.null(value$error)) {
                status <- "native_error"
                reason <- value$error
            } else {
                raw <- value$value
                if(!identical(rownames(raw),names(sets)) ||
                    !identical(as.integer(raw$N),as.integer(lengths(sets))) ||
                    !identical(as.integer(raw$DE),as.integer(floor(fractional)))) {
                    emit(data.frame(case_id=case$case_id,set_id=rownames(raw),raw),
                        paste0("axis-failure-",i,".tsv"))
                    stop("Original native family differs from intended complete axes/counts")
                }
                if(any(!is.finite(raw$P.DE)) || any(!is.finite(raw$FDR)) ||
                    any(raw$FDR<0 | raw$FDR>1) || any(raw$P.DE<0) ||
                    any(raw$P.DE[raw$DE>0]>1) ||
                    any(abs(raw$P.DE[raw$DE==0]-1)>1e-12) ||
                    any(!is.finite(odds)) || any(odds<=0)) {
                    status <- "undefined_native"
                    reason <- "nonfinite_or_invalid_native_result_or_odds"
                } else {
                    status <- "computed"
                    reason <- "none"
                    completed <- completed+1L
                }
            }
        }
        emit(data.frame(case_id=case$case_id,set_id=names(sets),N=lengths(sets),
            fractional_DE=fmt(fractional),
            DE=if(is.null(raw)) rep("NA",length(sets)) else fmt(raw$DE),
            draws=as.character(draws),odds=fmt(odds),
            raw_p=if(is.null(raw)) rep("NA",length(sets)) else fmt(raw$P.DE),
            raw_fdr=if(is.null(raw)) rep("NA",length(sets)) else fmt(raw$FDR),
            status=status),"native-results.tsv",append=TRUE)
        emit(data.frame(case_id=case$case_id,selected_probes=length(selected),
            status=status,reason=reason),"case-status.tsv",append=TRUE)
    }
    metadata <- c(schema="meth-enrichment-known-truth-v1",
        primary_method="original_gsameth_1.44.0",
        secondary_method="rust_weighted_sequential_urn_diagnostic_unqualified",
        scope="invented_probe_selection_bias_falsification",
        annotation_role="actual_unambiguous_identifiers_in_invented_relationships",
        planned_cases="3072",family_sets="11",planned_set_results="33792",
        genes="128",null_replicates="512",effect_replicates="128",
        seed="20261227",rng="L'Ecuyer-CMRG;Inversion;Rejection",
        soft_budget_seconds="540",outer_budget_seconds="600",
        primary_endpoints="7",primary_interval_tail=fmt(0.05/14),
        bh_threshold="0.05",practical_null_risk_ceiling="0.075",
        strong_target_power_floor="0.80",missing_policy="worst_case_and_completion_veto",
        primary_family_coverage="simultaneous_95_percent_original_native_only",
        pointwise_intervals="descriptive_95_percent",
        paired_intervals="pointwise_95_percent_bonferroni_discordance_bounds",
        native_calls=as.character(native_calls),native_computed=as.character(completed),
        generator_sha256=sha256(generator),launcher_sha256=sha256(launcher),
        org_Hs_eg_db_sqlite_sha256=sha256(AnnotationDbi::dbfile(org.Hs.eg.db::org.Hs.eg.db)),
        R_version=as.character(getRversion()),
        standalone_qualification="false",replacement="false",scientific_admission="false",
        sample_admission="false",performance_acceptance="false",production_default_changed="false")
    if(!is.null(batch_index))
        metadata <- c(metadata,execution_mode="disjoint_batch",
            batch_index=as.character(batch_index),batch_count="8",
            partition_rule="replicate_minus_one_modulo_8",
            assigned_cases="384",assigned_set_results="4224",
            budget_scope="per_native_R_invocation")
    emit(data.frame(key=names(metadata),value=unname(metadata)),"metadata.tsv")
    files <- sort(list.files(output,full.names=TRUE))
    hashes <- vapply(files,sha256,character(1))
    writeLines(paste(hashes,basename(files),sep="  "),file.path(output,"sha256sums.txt"))
    cat("Known-truth native experiment: ",native_calls," calls; ",completed,
        " computed of 3072 planned cases; no qualification or promotion.\n",sep="")
    if(!is.null(batch_index))
        cat("Disjoint batch ",batch_index," of 8 owns 384 cases and 4224 set outcomes.\n",sep="")
}

args <- commandArgs(trailingOnly=TRUE)
batch_index <- NULL
if(length(args)==2L && identical(args[1L],"--known-truth")) {
    output <- args[2L]
} else if(length(args)==3L && identical(args[1L],"--known-truth-batch") &&
    grepl("^[0-7]$",args[2L])) {
    batch_index <- as.integer(args[2L])
    output <- args[3L]
} else {
    stop(paste("usage: meth_enrichment_known_truth.R --known-truth OUTPUT_DIR",
        "or --known-truth-batch INDEX_0_TO_7 OUTPUT_DIR"))
}
launcher <- normalizePath(sub("^--file=","",
    commandArgs()[grepl("^--file=",commandArgs())][1L]),mustWork=TRUE)
run_enrichment_known_truth(output,launcher,launcher,batch_index)
