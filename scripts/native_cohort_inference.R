# The production entry requires explicit source-bound admission and frozen N1.
# Candidate bundles retain their original no-inference scope and immutable bytes.
if (sys.nframe()==0L) {
    args <- commandArgs(trailingOnly=TRUE)
    source_path <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE))
    stopifnot(length(args)==9L,length(source_path)==1L)
    if (Sys.getenv("GITHUB_ACTIONS")=="true") stopifnot(Sys.getenv("GITHUB_REF")=="refs/heads/main",
        Sys.getenv("RUNNER_ENVIRONMENT")=="self-hosted",
        Sys.getenv("GITHUB_EVENT_NAME") %in% c("workflow_dispatch","push"))
    source_dir <- dirname(normalizePath(source_path,mustWork=TRUE))
    source(file.path(source_dir,"native_named_consumer.R"))
}
atlas_inference_features <- 408966L
atlas_contract_rules <- function() list(
    n1=c(schema_version="1",contract_id="kabuki-native-cpg-v1",status="frozen_before_effects",
        R_version="4.5.2",limma_version="3.66.0",jsonlite_version="2.0.0",scale="M_log2_ratio",
        families="primary,sensitivity",primary_rule="complete_case_full_rank_df_ge_5",
        sensitivity_rule="per_arm_valid_ge_0.8_full_rank_df_ge_5",fit="unweighted_lmFit",
        moderation="eBayes_trend_false_robust_false",multiplicity="BH_complete_family_separately",
        discovery_selection="BH_le_0.05",discovery_series="GSE97362",replication_series="GSE116300",
        region_inference="held_pending_membership_and_discovery_freeze",pathway_inference="not_admitted"),
    admission=c(schema_version="1",contract_id="kabuki-native-cpg-v1",
        scope="selected_hm450_kabuki_research",status="admitted_for_research_inference",
        required_gates="none_unresolved"),
    inputs=c("manifest","source","integrity","qc","adjudication","design_receipt","coordinates"),
    n1_evidence=c("protocol","review","qualification","candidate"),
    admission_evidence=c("n1","review","independence","institution","environment"),
    sources=c(native_consumer="native_named_consumer.R",native_inference="native_cohort_inference.R",
        orchestrator="cohort_inference.py",candidate_receiver="cohort_m_receive.py",
        qc_receiver="cohort_native_qc.py",design_receiver="post_qc_design.py",
        archive_preflight="cohort_archive_preflight.py"))

atlas_evidence_keys <- function(names) as.vector(outer(names,c("path","sha256"),paste,sep="_"))

atlas_contract_read <- function(path,keys=NULL) {
    stopifnot(length(path)==1L,identical(normalizePath(path,mustWork=TRUE),path))
    x <- atlas_read_tsv(path)
    stopifnot(identical(names(x),c("key","value")),!anyDuplicated(x$key),all(nzchar(x$value)))
    if (!is.null(keys)) stopifnot(setequal(x$key,keys))
    setNames(x$value,x$key)
}

atlas_contract_evidence <- function(values,names) {
    pins <- character()
    for (name in names) {
        path <- values[[paste0(name,"_path")]]
        pin <- values[[paste0(name,"_sha256")]]
        stopifnot(startsWith(path,"/"),identical(normalizePath(path,mustWork=TRUE),path),
            file.info(path)$size>0,grepl("^[0-9a-f]{64}$",pin),atlas_sha256(path)==pin)
        pins[[path]] <- pin
    }
    pins
}

atlas_candidate_bindings <- function(n1,admission) {
    path <- n1[["candidate_path"]]
    candidate <- jsonlite::fromJSON(path,simplifyVector=FALSE)
    object <- function(x,keys=NULL) {
        stopifnot(is.list(x),!is.null(names(x)),!anyDuplicated(names(x)))
        if (!is.null(keys)) stopifnot(setequal(names(x),keys))
    }
    object(candidate)
    stopifnot(identical(candidate$scope,"private_hm450_candidate_no_inference"),
        identical(candidate$status,"candidate_input_validated_no_inference"),
        identical(candidate$model,n1[["model"]]),isTRUE(candidate$family_readiness_report_only))
    for (name in c("scientific_admission","sample_admission","n1_frozen","disease_effects_fitted"))
        stopifnot(identical(candidate[[name]],FALSE))
    inputs <- atlas_contract_rules()$inputs
    object(candidate$input_sha256,inputs)
    for (name in inputs) stopifnot(identical(candidate$input_sha256[[name]],
        admission[[paste0(name,"_sha256")]]))
    studies <- candidate$studies
    stopifnot(is.list(studies),length(studies)==2L)
    for (study in studies) object(study)
    ids <- vapply(studies,function(study) study$series,character(1))
    stopifnot(setequal(ids,c(n1[["discovery_series"]],n1[["replication_series"]])),!anyDuplicated(ids))
    pins <- character()
    bundle_files <- c("features.tsv","samples.tsv","design.tsv","M.tsv","manifest.tsv")
    native_files <- c("receipt.tsv","audit.tsv","session-info.txt")
    for (role in c("discovery","replication")) {
        study <- studies[[match(n1[[paste0(role,"_series")]],ids)]]
        root <- file.path(dirname(path),study$series)
        manifest_pin <- n1[[paste0(role,"_manifest_sha256")]]
        stopifnot(identical(study$status,"candidate_input_validated_no_inference"),
            identical(study$manifest_sha256,manifest_pin),is.numeric(study$features),
            length(study$features)==1L,study$features==atlas_inference_features,
            is.numeric(study$samples),length(study$samples)==1L,is.finite(study$samples),
            study$samples==as.integer(study$samples),study$samples>=4L,study$samples<=40L)
        object(study$bundle_sha256,bundle_files)
        object(study$output_sha256,native_files)
        stopifnot(setequal(list.files(file.path(root,"native"),all.files=TRUE,no..=TRUE),native_files))
        for (name in bundle_files) {
            filename <- file.path(root,name)
            pin <- study$bundle_sha256[[name]]
            stopifnot(is.character(pin),length(pin)==1L,grepl("^[0-9a-f]{64}$",pin),atlas_sha256(filename)==pin)
            pins[[filename]] <- pin
        }
        stopifnot(pins[[file.path(root,"manifest.tsv")]]==manifest_pin)
        for (name in native_files) {
            filename <- file.path(root,"native",name)
            pin <- study$output_sha256[[name]]
            stopifnot(is.character(pin),length(pin)==1L,grepl("^[0-9a-f]{64}$",pin),atlas_sha256(filename)==pin)
            pins[[filename]] <- pin
        }
        native <- atlas_contract_read(file.path(root,"native","receipt.tsv"))
        expected <- c(scope="private_hm450_candidate_no_inference",
            status="candidate_input_validated_no_inference",manifest_sha256=manifest_pin,
            audit_sha256=study$output_sha256[["audit.tsv"]],session_sha256=study$output_sha256[["session-info.txt"]],
            features=as.character(study$features),samples=as.character(study$samples),
            family_readiness_report_only="true",scientific_admission="false",sample_admission="false",
            n1_frozen="false",disease_effects_fitted="false")
        stopifnot(setequal(names(native),c(names(expected),"R_version")),
            identical(unname(native[names(expected)]),unname(expected)),
            grepl("^4\\.5\\.[0-9]+$",native[["R_version"]]),
            identical(study$R_version,native[["R_version"]]),
            file.info(file.path(root,"native","session-info.txt"))$size>0)
    }
    stopifnot(atlas_sha256(path)==n1[["candidate_sha256"]])
    pins
}

atlas_discovery_output_bindings <- function(root,receipt) {
    files <- c("primary.tsv","sensitivity.tsv","audit.tsv","session-info.txt","resources.tsv")
    stopifnot(setequal(list.files(root,all.files=TRUE,no..=TRUE),c(files,"receipt.tsv")),
        receipt[["contract_id"]]=="kabuki-native-cpg-v1",receipt[["disease_effects_fitted"]]=="true")
    pins <- character()
    for (name in files) {
        path <- file.path(root,name)
        pin <- receipt[[paste0(name,"_sha256")]]
        stopifnot(grepl("^[0-9a-f]{64}$",pin),atlas_sha256(path)==pin)
        pins[[path]] <- pin
    }
    pins
}

atlas_inference_gate <- function(admission_path,role,source_dir,selection_path,selection_sha256,
        receiving_path="none",receiving_sha256="none",admission_sha256,n1_sha256) {
    rules <- atlas_contract_rules()
    stopifnot(role %in% c("discovery","replication"),
        is.character(admission_sha256),length(admission_sha256)==1L,
        is.character(n1_sha256),length(n1_sha256)==1L,
        grepl("^[0-9a-f]{64}$",admission_sha256),grepl("^[0-9a-f]{64}$",n1_sha256),
        atlas_sha256(admission_path)==admission_sha256)
    admission <- atlas_contract_read(admission_path,c(names(rules$admission),
        atlas_evidence_keys(rules$admission_evidence),paste0(rules$inputs,"_sha256"),"candidate_sha256"))
    stopifnot(identical(unname(admission[names(rules$admission)]),unname(rules$admission)),
        admission[["n1_sha256"]]==n1_sha256)
    pins <- atlas_contract_evidence(admission,rules$admission_evidence)
    n1 <- atlas_contract_read(admission[["n1_path"]],c(names(rules$n1),
        atlas_evidence_keys(rules$n1_evidence),paste0(names(rules$sources),"_sha256"),
        "analysis_id","frozen_at_utc","model","discovery_manifest_sha256","replication_manifest_sha256",
        "rscript_sha256"))
    stopifnot(identical(unname(n1[names(rules$n1)]),unname(rules$n1)),
        n1[["candidate_sha256"]]==admission[["candidate_sha256"]],
        grepl("^[a-z0-9][a-z0-9-]{2,79}$",n1[["analysis_id"]]),
        n1[["model"]] %in% c("primary","array_row","array_row_column"),
        grepl("^[0-9a-f]{64}$",n1[["rscript_sha256"]]),
        grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",n1[["frozen_at_utc"]]))
    frozen <- as.POSIXct(n1[["frozen_at_utc"]],format="%Y-%m-%dT%H:%M:%SZ",tz="UTC")
    stopifnot(!is.na(frozen),frozen<=Sys.time(),as.character(getRversion())==n1[["R_version"]],
        as.character(packageVersion("limma"))==n1[["limma_version"]],
        as.character(packageVersion("jsonlite"))==n1[["jsonlite_version"]])
    pins <- c(pins,atlas_contract_evidence(n1,rules$n1_evidence))
    for (name in names(rules$sources)) {
        path <- normalizePath(file.path(source_dir,rules$sources[[name]]),mustWork=TRUE)
        stopifnot(atlas_sha256(path)==n1[[paste0(name,"_sha256")]])
        pins[[path]] <- n1[[paste0(name,"_sha256")]]
    }
    pins <- c(pins,atlas_candidate_bindings(n1,admission))
    pins[[admission_path]] <- admission_sha256
    if (role=="replication") {
        stopifnot(grepl("^[0-9a-f]{64}$",selection_sha256),
            atlas_sha256(selection_path)==selection_sha256,
            grepl("^[0-9a-f]{64}$",receiving_sha256),atlas_sha256(receiving_path)==receiving_sha256)
        reviewed <- atlas_contract_read(receiving_path,c("contract_id","status","n1_sha256",
            "admission_sha256","discovery_receipt_sha256","selection_sha256","review_path","review_sha256"))
        stopifnot(reviewed[["contract_id"]]==rules$n1[["contract_id"]],
            reviewed[["status"]]=="independent_discovery_export_accepted",
            reviewed[["n1_sha256"]]==admission[["n1_sha256"]],
            reviewed[["admission_sha256"]]==pins[[admission_path]],
            reviewed[["selection_sha256"]]==selection_sha256)
        selection <- atlas_contract_read(selection_path,c("contract_id","n1_sha256",
            "discovery_receipt_sha256","primary_path","primary_sha256","sensitivity_path","sensitivity_sha256"))
        stopifnot(selection[["contract_id"]]==rules$n1[["contract_id"]],
            selection[["n1_sha256"]]==admission[["n1_sha256"]],
            selection[["discovery_receipt_sha256"]]==reviewed[["discovery_receipt_sha256"]])
        discovery_receipt <- file.path(dirname(selection_path),"discovery","receipt.tsv")
        stopifnot(atlas_sha256(discovery_receipt)==selection[["discovery_receipt_sha256"]])
        received <- atlas_contract_read(discovery_receipt)
        stopifnot(received[["status"]]=="completed",received[["role"]]=="discovery",
            received[["n1_sha256"]]==admission[["n1_sha256"]],
            received[["admission_sha256"]]==pins[[admission_path]],
            received[["manifest_sha256"]]==n1[["discovery_manifest_sha256"]])
        pins <- c(pins,atlas_contract_evidence(selection,c("primary","sensitivity")),
            atlas_contract_evidence(reviewed,"review"),
            atlas_discovery_output_bindings(dirname(discovery_receipt),received))
        pins[[selection_path]] <- selection_sha256
        pins[[receiving_path]] <- receiving_sha256
        pins[[discovery_receipt]] <- selection[["discovery_receipt_sha256"]]
    } else stopifnot(identical(selection_sha256,"none"),!file.exists(selection_path),
        identical(receiving_path,"none"),identical(receiving_sha256,"none"))
    list(n1=n1,admission=admission,pins=pins)
}

atlas_inference_run <- local({
    # Capture the unchanged numerical body without exporting a bare fit entry.
    .fit_family <- get(".fit_family",envir=environment(atlas_fit_family),inherits=FALSE)
    function(admission_path,role,output,selection_path,selection_sha256,source_dir,
            receiving_path="none",receiving_sha256="none",admission_sha256,n1_sha256) {
        started <- proc.time()[["elapsed"]]
        old_umask <- Sys.umask("0077")
        on.exit(Sys.umask(old_umask))
        stopifnot(!file.exists(output),dir.exists(dirname(output)))
        gate <- atlas_inference_gate(admission_path,role,source_dir,selection_path,selection_sha256,
            receiving_path,receiving_sha256,admission_sha256,n1_sha256)
        n1 <- gate$n1
        root <- file.path(dirname(n1[["candidate_path"]]),n1[[paste0(role,"_series")]])
        manifest_pin <- n1[[paste0(role,"_manifest_sha256")]]
        study <- atlas_read_candidate_study(root,manifest_pin)
        families <- atlas_checked_families(study,atlas_candidate_probes,atlas_candidate_samples)
        native <- atlas_contract_read(file.path(root,"native","receipt.tsv"))
        stopifnot(native[["scope"]]=="private_hm450_candidate_no_inference",
            native[["status"]]=="candidate_input_validated_no_inference",
            native[["manifest_sha256"]]==manifest_pin,native[["family_readiness_report_only"]]=="true",
            all(native[c("scientific_admission","sample_admission","n1_frozen","disease_effects_fitted")]=="false"),
            as.integer(native[["features"]])==nrow(study$M),as.integer(native[["samples"]])==ncol(study$M),
            atlas_sha256(file.path(root,"native","audit.tsv"))==native[["audit_sha256"]],
            atlas_sha256(file.path(root,"native","session-info.txt"))==native[["session_sha256"]])
        before <- atlas_read_tsv(file.path(root,"native","audit.tsv"))
        stopifnot(identical(names(before),names(families$audit)))
        for (key in names(before)) stopifnot(identical(before[[key]],as.character(families$audit[[key]])))
        rm(before)
        stopifnot(length(families$primary)>0L,length(families$sensitivity)>0L)
        pins <- c(gate$pins,setNames(study$input_sha256,file.path(root,names(study$input_sha256))))
        pins[[file.path(root,"manifest.tsv")]] <- manifest_pin
        for (name in c("receipt.tsv","audit.tsv","session-info.txt")) {
            path <- file.path(root,"native",name)
            pins[[path]] <- atlas_sha256(path)
        }
        stopifnot(all(vapply(names(pins),atlas_sha256,character(1))==pins))
        stopifnot(dir.create(output,mode="0700"))
        hashes <- character()
        invisible(gc())
        for (family in c("primary","sensitivity")) {
            probes <- families[[family]]
            result <- .fit_family(study$M[probes,,drop=FALSE],study$design)
            hashes[[paste0(family,".tsv_sha256")]] <- atlas_write_result(result,
                file.path(output,paste0(family,".tsv")))
            rm(result)
            invisible(gc())
        }
        hashes[["audit.tsv_sha256"]] <- atlas_write_result(families$audit,file.path(output,"audit.tsv"))
        capture.output(sessionInfo(),file=file.path(output,"session-info.txt"))
        hashes[["session-info.txt_sha256"]] <- atlas_sha256(file.path(output,"session-info.txt"))
        peak <- "unknown"
        if (file.exists("/proc/self/status")) {
            line <- grep("^VmHWM:",readLines("/proc/self/status",warn=FALSE),value=TRUE)
            if (length(line)==1L && grepl("^VmHWM:[[:space:]]+[0-9]+[[:space:]]+kB$",line))
                peak <- sub("^VmHWM:[[:space:]]+([0-9]+)[[:space:]]+kB$","\\1",line)
        }
        resources <- c(scope="native_R_process",peak_rss_kib=peak,
            source="Linux_proc_self_status_VmHWM",entry_elapsed_seconds=sprintf("%.17g",proc.time()[["elapsed"]]-started))
        hashes[["resources.tsv_sha256"]] <- atlas_write_result(
            data.frame(key=names(resources),value=unname(resources)),file.path(output,"resources.tsv"))
        stopifnot(all(vapply(names(pins),atlas_sha256,character(1))==pins))
        receipt <- c(contract_id=n1[["contract_id"]],status="completed",role=role,
            n1_sha256=gate$admission[["n1_sha256"]],admission_sha256=gate$pins[[admission_path]],
            candidate_sha256=n1[["candidate_sha256"]],manifest_sha256=manifest_pin,
            R_version=as.character(getRversion()),limma_version=as.character(packageVersion("limma")),
            primary_features=length(families$primary),sensitivity_features=length(families$sensitivity),
            disease_effects_fitted="true",hashes)
        invisible(atlas_write_result(data.frame(key=names(receipt),value=unname(receipt)),
            file.path(output,"receipt.tsv")))
    }
})

if (sys.nframe()==0L) {
    atlas_inference_run(args[1L],args[2L],args[3L],args[4L],args[5L],source_dir,
        args[6L],args[7L],admission_sha256=args[8L],n1_sha256=args[9L])
}
