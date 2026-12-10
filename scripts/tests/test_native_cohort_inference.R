#!/usr/bin/env Rscript
# Invented inputs only. A successful test does not admit any biological cohort.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args) %in% c(2L,3L),!file.exists(args[2L]))
source_dir <- normalizePath(args[1L],mustWork=TRUE)
source(file.path(source_dir,"native_named_consumer.R"))
source(file.path(source_dir,"native_cohort_inference.R"))
full_scale <- length(args)==3L && identical(args[3L],"full-scale")
stopifnot(length(args)==2L||full_scale)
# Explicit in-memory fixture size override only; the production CLI remains 408966.
if (!full_scale) atlas_inference_features <- 16L
root <- normalizePath(args[2L],mustWork=FALSE)
stopifnot(dir.create(root,mode="0700",recursive=TRUE))
write_kv <- function(x,path) atlas_write_result(data.frame(key=names(x),value=unname(x)),path)
write_tsv <- function(x,path) atlas_write_result(x,path)
rules <- atlas_contract_rules()
rejections <- 0L
rejected <- function(expr) {
    stopifnot(inherits(try(force(expr),silent=TRUE),"try-error"))
    rejections <<- rejections+1L
}
probes <- sprintf("cg%08d",seq_len(if (full_scale) 408966L else 16L))
make_bundle <- function(series,n,offset) {
    folder <- file.path(root,series)
    stopifnot(dir.create(folder))
    j <- seq_len(n)
    samples <- sprintf("qc-%04d",j+offset)
    X <- cbind(intercept=1,case=(j-1L)%%2L,sex=((j-1L)%/%2L)%%2L,
        chip=as.integer(j>floor(n/2)))
    rownames(X) <- samples
    M <- outer(seq_along(probes),j,function(i,k) ((i*13+k*k+3*k*i)%%19-9)/8)
    dimnames(M) <- list(probes,samples)
    M[2L,1L] <- NA_real_
    M[3L,1:4] <- NA_real_
    M[4L,seq_len(floor(n/2))] <- NA_real_
    M[5L,] <- NA_real_
    write_tsv(data.frame(probe=probes,build="hg38",chr="chr1",
        start0=2*(seq_along(probes)-1L),end0=2*seq_along(probes)),file.path(folder,"features.tsv"))
    write_tsv(data.frame(sample=samples,case=as.integer(X[,"case"])),file.path(folder,"samples.tsv"))
    write_tsv(data.frame(sample=samples,X,check.names=FALSE),file.path(folder,"design.tsv"))
    write_tsv(data.frame(probe=probes,M,check.names=FALSE),file.path(folder,"M.tsv"))
    files <- c("features.tsv","samples.tsv","design.tsv","M.tsv")
    pin <- write_kv(c(scope="private_hm450_candidate_no_inference",scale="M_log2_ratio",
        setNames(vapply(file.path(folder,files),atlas_sha256,character(1)),files)),
        file.path(folder,"manifest.tsv"))
    atlas_candidate_receive(folder,pin,file.path(folder,"native"))
    list(folder=folder,pin=pin,M=M,X=X)
}
discovery <- make_bundle("GSE97362",if (full_scale) 22L else 12L,0L)
replication <- make_bundle("GSE116300",if (full_scale) 18L else 12L,if (full_scale) 22L else 12L)
evidence <- file.path(root,"invented-evidence.txt")
writeLines("Invented qualification fixture. No real N1, admission or cohort evidence.",evidence)
candidate <- file.path(root,"receipt.local.json")
bundle_entry <- function(bundle,series) {
    bundle_files <- c("features.tsv","samples.tsv","design.tsv","M.tsv","manifest.tsv")
    native_files <- c("receipt.tsv","audit.tsv","session-info.txt")
    list(series=series,samples=ncol(bundle$M),features=length(probes),manifest_sha256=bundle$pin,
        status="candidate_input_validated_no_inference",R_version=as.character(getRversion()),
        bundle_sha256=as.list(setNames(vapply(file.path(bundle$folder,bundle_files),atlas_sha256,character(1)),bundle_files)),
        output_sha256=as.list(setNames(vapply(file.path(bundle$folder,"native",native_files),atlas_sha256,character(1)),native_files)))
}
candidate_value <- list(schema_version=1L,scope="private_hm450_candidate_no_inference",
    status="candidate_input_validated_no_inference",model="primary",family_readiness_report_only=TRUE,
    scientific_admission=FALSE,sample_admission=FALSE,n1_frozen=FALSE,disease_effects_fitted=FALSE,
    receiver_sha256=list(native="561225ad5da4b1c3ff72c39977fd69da1defcb4c747b3364cdad2af2e2f1c9de"),
    input_sha256=setNames(as.list(rep(atlas_sha256(evidence),length(rules$inputs))),rules$inputs),
    studies=list(bundle_entry(discovery,"GSE97362"),bundle_entry(replication,"GSE116300")))
jsonlite::write_json(candidate_value,candidate,auto_unbox=TRUE,pretty=TRUE)
add_evidence <- function(x,names,paths) {
    for (i in seq_along(names)) {
        x[[paste0(names[i],"_path")]] <- paths[i]
        x[[paste0(names[i],"_sha256")]] <- atlas_sha256(paths[i])
    }
    x
}
n1 <- c(rules$n1,analysis_id="invented-native-qualification",frozen_at_utc="2026-01-01T00:00:00Z",
    model="primary",rscript_sha256=atlas_sha256(normalizePath(Sys.which("Rscript"),mustWork=TRUE)),
    discovery_manifest_sha256=discovery$pin,replication_manifest_sha256=replication$pin)
n1 <- add_evidence(n1,rules$n1_evidence,c(evidence,evidence,evidence,candidate))
for (name in names(rules$sources)) n1[[paste0(name,"_sha256")]] <-
    atlas_sha256(file.path(source_dir,rules$sources[[name]]))
n1_path <- file.path(root,"n1.tsv")
n1_pin <- write_kv(n1,n1_path)
admission <- c(rules$admission,setNames(rep(atlas_sha256(evidence),length(rules$inputs)),
    paste0(rules$inputs,"_sha256")),candidate_sha256=atlas_sha256(candidate))
admission <- add_evidence(admission,rules$admission_evidence,c(n1_path,rep(evidence,4L)))
admission_path <- file.path(root,"admission.tsv")
write_kv(admission,admission_path)
selection <- file.path(root,"discovery-selection.tsv")
gate <- function(role="discovery",pin="none")
    atlas_inference_gate(admission_path,role,source_dir,selection,pin,
        admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path))
run_admitted <- function(...) atlas_inference_run(...,
    admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path))
stopifnot(identical(gate()$n1,n1))
fit_called <- FALSE
trace("lmFit",where=asNamespace("limma"),print=FALSE,
    tracer=function() {fit_called <<- TRUE;stop("unexpected fit on rejected gate")})
rejected(atlas_fit_family(discovery$M[1L,,drop=FALSE],discovery$X))
expected_admission <- atlas_sha256(admission_path)
expected_n1 <- atlas_sha256(n1_path)
rejected(atlas_inference_run(admission_path,"discovery",file.path(root,"rejected"),
    selection,"none",source_dir))
rejected(atlas_inference_gate(admission_path,"discovery",source_dir,selection,"none"))
for (bad in c("", "ABC",paste(rep("0",64L),collapse=""))) {
    rejected(atlas_inference_run(admission_path,"discovery",file.path(root,"rejected"),
        selection,"none",source_dir,admission_sha256=bad,n1_sha256=expected_n1))
    rejected(atlas_inference_run(admission_path,"discovery",file.path(root,"rejected"),
        selection,"none",source_dir,admission_sha256=expected_admission,n1_sha256=bad))
}
# Two internally well-formed replacement decisions cannot replace caller-held pins.
original_admission <- readLines(admission_path)
second_evidence <- file.path(root,"second-invented-review.txt")
writeLines("Another invented decision, not the expected one.",second_evidence)
changed_admission <- admission
changed_admission[["review_path"]] <- second_evidence
changed_admission[["review_sha256"]] <- atlas_sha256(second_evidence)
unlink(admission_path)
write_kv(changed_admission,admission_path)
rejected(atlas_inference_run(admission_path,"discovery",file.path(root,"rejected"),
    selection,"none",source_dir,admission_sha256=expected_admission,n1_sha256=expected_n1))
writeLines(original_admission,admission_path)
original_n1 <- readLines(n1_path)
changed_n1 <- n1
changed_n1[["analysis_id"]] <- "other-valid-invented-analysis"
unlink(n1_path)
changed_admission <- admission
changed_admission[["n1_sha256"]] <- write_kv(changed_n1,n1_path)
unlink(admission_path)
changed_admission_pin <- write_kv(changed_admission,admission_path)
rejected(atlas_inference_run(admission_path,"discovery",file.path(root,"rejected"),
    selection,"none",source_dir,admission_sha256=changed_admission_pin,n1_sha256=expected_n1))
writeLines(original_n1,n1_path)
writeLines(original_admission,admission_path)

rejected(gate("replication"))
mutate_gate <- function(object,path,key,value) {
    original <- readLines(path)
    changed <- object
    changed[[key]] <- value
    unlink(path)
    write_kv(changed,path)
    rejected(run_admitted(admission_path,"discovery",file.path(root,"rejected"),
        selection,"none",source_dir))
    unlink(path)
    writeLines(original,path)
}
for (key in c("status","required_gates","n1_sha256","candidate_sha256"))
    mutate_gate(admission,admission_path,key,"held")
for (key in c("status","scale","primary_rule","sensitivity_rule","fit","moderation",
        "multiplicity","model",paste0(names(rules$sources),"_sha256"))) {
    # Rebind admission to the changed N1 so the semantic/source guard is exercised.
    n1_original <- readLines(n1_path)
    admission_original <- readLines(admission_path)
    changed <- n1
    changed[[key]] <- "unqualified"
    unlink(n1_path)
    new_pin <- write_kv(changed,n1_path)
    new_admission <- admission
    new_admission[["n1_sha256"]] <- new_pin
    unlink(admission_path)
    write_kv(new_admission,admission_path)
    rejected(run_admitted(admission_path,"discovery",file.path(root,"rejected"),
        selection,"none",source_dir))
    unlink(c(n1_path,admission_path))
    writeLines(n1_original,n1_path)
    writeLines(admission_original,admission_path)
}
for (kind in c("minimal","model","status","scientific_admission","sample_admission","n1_frozen",
        "disease_effects_fitted","family_readiness_report_only","input","missing_input",
        "study_id","study_features","study_manifest","study_output","study_R_version")) {
    original <- lapply(c(candidate,n1_path,admission_path),readLines)
    changed <- candidate_value
    if (kind=="minimal") changed <- list(scope="invented_native_boundary_fixture")
    if (kind %in% c("model","status")) changed[[kind]] <- "held"
    if (kind %in% c("scientific_admission","sample_admission","n1_frozen","disease_effects_fitted")) changed[[kind]] <- TRUE
    if (kind=="family_readiness_report_only") changed[[kind]] <- FALSE
    if (kind=="input") changed$input_sha256$qc <- paste(rep("0",64L),collapse="")
    if (kind=="missing_input") changed$input_sha256$qc <- NULL
    if (kind=="study_id") changed$studies[[1L]]$series <- "GSE116300"
    if (kind=="study_features") changed$studies[[1L]]$features <- 1L
    if (kind=="study_manifest") changed$studies[[1L]]$manifest_sha256 <- paste(rep("0",64L),collapse="")
    if (kind=="study_output") changed$studies[[1L]]$output_sha256[["audit.tsv"]] <- paste(rep("0",64L),collapse="")
    if (kind=="study_R_version") changed$studies[[1L]]$R_version <- "4.5.0"
    jsonlite::write_json(changed,candidate,auto_unbox=TRUE,pretty=TRUE)
    changed_n1 <- n1
    changed_n1[["candidate_sha256"]] <- atlas_sha256(candidate)
    unlink(n1_path)
    changed_n1_pin <- write_kv(changed_n1,n1_path)
    changed_admission <- admission
    changed_admission[["candidate_sha256"]] <- atlas_sha256(candidate)
    changed_admission[["n1_sha256"]] <- changed_n1_pin
    unlink(admission_path)
    write_kv(changed_admission,admission_path)
    rejected(run_admitted(admission_path,"discovery",file.path(root,"rejected"),
        selection,"none",source_dir))
    for (i in seq_along(original)) writeLines(original[[i]],c(candidate,n1_path,admission_path)[i])
}
stopifnot(!fit_called,!file.exists(file.path(root,"rejected")))
gate_rejections <- rejections
untrace("lmFit",where=asNamespace("limma"))
discovery_output <- file.path(root,"discovery")
run_admitted(admission_path,"discovery",discovery_output,selection,"none",source_dir)
rejected(run_admitted(admission_path,"discovery",discovery_output,selection,"none",source_dir))
checked <- function(bundle,output) {
    study <- atlas_read_candidate_study(bundle$folder,bundle$pin)
    families <- atlas_checked_families(study,atlas_candidate_probes,atlas_candidate_samples)
    synthetic_X <- study$design
    rownames(synthetic_X) <- paste0("synthetic-",seq_len(nrow(synthetic_X)))
    for (family in c("primary","sensitivity")) {
        Y <- study$M[families[[family]],,drop=FALSE]
        colnames(Y) <- rownames(synthetic_X)
        # Only this invented fixture is relabelled for a controlled parity test.
        expected <- atlas_fit_family(Y,synthetic_X)
        received <- read.delim(file.path(output,paste0(family,".tsv")),check.names=FALSE)
        stopifnot(identical(expected$id,received$id),
            identical(names(expected),names(received)))
        for (field in names(expected)[-1L]) stopifnot(max(abs(expected[[field]]-received[[field]]))<=1e-12)
    }
    study
}
d <- checked(discovery,discovery_output)
selection_values <- c(contract_id=rules$n1[["contract_id"]],n1_sha256=n1_pin,
    discovery_receipt_sha256=atlas_sha256(file.path(discovery_output,"receipt.tsv")))
for (family in c("primary","sensitivity")) {
    result <- read.delim(file.path(discovery_output,paste0(family,".tsv")))
    selected_path <- file.path(root,paste0("discovery-",family,"-selected.tsv"))
    chosen <- result$id[result$bh<=0.05]
    write_tsv(data.frame(probe=chosen,selected=rep("TRUE",length(chosen))),selected_path)
    selection_values <- add_evidence(selection_values,family,selected_path)
}
selection_pin <- write_kv(selection_values,selection)
rejected(gate("replication",paste(rep("0",64L),collapse="")))
rejected(gate("replication",selection_pin))
receiving_path <- file.path(root,"invented-independent-receiving.tsv")
receiving <- c(contract_id=rules$n1[["contract_id"]],status="independent_discovery_export_accepted",
    n1_sha256=n1_pin,admission_sha256=atlas_sha256(admission_path),
    discovery_receipt_sha256=selection_values[["discovery_receipt_sha256"]],
    selection_sha256=selection_pin,review_path=evidence,review_sha256=atlas_sha256(evidence))
receiving_pin <- write_kv(receiving,receiving_path)
for (key in c("status","n1_sha256","admission_sha256","selection_sha256","discovery_receipt_sha256")) {
    original <- readLines(receiving_path)
    changed <- receiving
    changed[[key]] <- "held"
    unlink(receiving_path)
    changed_pin <- write_kv(changed,receiving_path)
    rejected(atlas_inference_gate(admission_path,"replication",source_dir,selection,selection_pin,
        receiving_path,changed_pin,admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path)))
    unlink(receiving_path)
    writeLines(original,receiving_path)
}
primary_path <- file.path(discovery_output,"primary.tsv")
original_size <- file.info(primary_path)$size
cat("altered\n",file=primary_path,append=TRUE)
rejected(atlas_inference_gate(admission_path,"replication",source_dir,selection,selection_pin,
    receiving_path,receiving_pin,admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path)))
connection <- file(primary_path,"r+b")
seek(connection,where=original_size,origin="start",rw="write")
truncate(connection)
close(connection)
held_path <- file.path(root,"held-primary.tsv")
stopifnot(file.rename(primary_path,held_path))
rejected(atlas_inference_gate(admission_path,"replication",source_dir,selection,selection_pin,
    receiving_path,receiving_pin,admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path)))
stopifnot(file.rename(held_path,primary_path))
extra_path <- file.path(discovery_output,"unexpected.tsv")
writeLines("invented extra file",extra_path)
rejected(atlas_inference_gate(admission_path,"replication",source_dir,selection,selection_pin,
    receiving_path,receiving_pin,admission_sha256=atlas_sha256(admission_path),n1_sha256=atlas_sha256(n1_path)))
unlink(extra_path)
replication_output <- file.path(root,"replication")
run_admitted(admission_path,"replication",replication_output,selection,selection_pin,source_dir,
    receiving_path,receiving_pin)
r <- checked(replication,replication_output)
# Regional/private bare entry points are absent; the existing synthetic harness
# separately qualifies the unchanged common-region arithmetic.
stopifnot(!exists("atlas_fit_family_core",inherits=FALSE),
    !exists("atlas_common_regions_core",inherits=FALSE))
rejected(atlas_common_regions(d,r,file.path(root,"not-admitted-membership.tsv"),"none"))
receipt <- c(scope="invented_inputs_native_qualification",status="passed",
    features_per_study=length(probes),discovery_samples=ncol(d$M),replication_samples=ncol(r$M),
    test_harness_denominator_override=if (full_scale) "false" else "true",
    rejected_before_fit=gate_rejections,total_rejections=rejections,private_region_entry="rejected",
    R_version=as.character(getRversion()),limma_version=as.character(packageVersion("limma")),
    jsonlite_version=as.character(packageVersion("jsonlite")),
    n1[names(n1) %in% paste0(names(rules$sources),"_sha256")],
    scientific_admission="false",actual_cohort_effects_fitted="false")
write_kv(receipt,file.path(root,"qualification.tsv"))
cat("Invented native inference and common-region qualification passed\n")
