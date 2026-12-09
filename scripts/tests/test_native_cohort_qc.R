#!/usr/bin/env Rscript
# Existing unrelated fixture only; never selected cohort inputs.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==5L)
module <- args[1L]
input <- args[2L]
original <- args[3L]
output <- args[4L]
methylaid_test <- args[5L]
stopifnot(!dir.exists(output),file.exists(module),file.exists(methylaid_test))
dir.create(output)
env <- new.env(parent=globalenv())
sys.source(module,envir=env)
stopifnot(all(env$atlas_qc_flags(env$atlas_qc_thresholds)),
    !any(env$atlas_qc_flags(env$atlas_qc_thresholds+0.001)),
    all(env$atlas_qc_flags(env$atlas_qc_thresholds-0.001)))
for (bad in list(replace(env$atlas_qc_thresholds,1L,NA_real_),
    replace(env$atlas_qc_thresholds,5L,1.01),env$atlas_qc_thresholds[5:1])) {
    stopifnot(inherits(try(env$atlas_qc_flags(bad),silent=TRUE),"try-error"))
}
stopifnot(identical(env$atlas_qc_valid(
    c(.5,.5,.5,NA_real_,0,1,.5,.5,.5,.5,.5,.5,.5),
    c(.05,.050001,NA_real_,.01,.01,.01,.01,.01,-.01,Inf,.01,1,.01),
    c(FALSE,FALSE,FALSE,FALSE,FALSE,FALSE,TRUE,NA,FALSE,FALSE,FALSE,FALSE,FALSE),
    c(rep(FALSE,10),TRUE,FALSE,NA)),c(TRUE,rep(FALSE,12))))
stopifnot(inherits(try(env$atlas_qc_valid(0.5,c(0.01,0.02),FALSE,FALSE),
    silent=TRUE),"try-error"))

# The original MethylAid executable receives only its original pair names.
# The production-shaped new invocation receives identical bytes under an opaque prefix.
temporary <- tempfile("atlas-qc-fixture-")
dir.create(temporary)
source_names <- paste0("3999492009_R01C01",c("_Grn.idat","_Red.idat"))
stopifnot(all(file.copy(file.path(input,source_names),temporary)))
opaque <- file.path(temporary,"opaque")
dir.create(opaque)
opaque_paths <- file.path(opaque,paste0("sample",c("_Grn.idat","_Red.idat")))
stopifnot(all(file.copy(file.path(input,source_names),opaque_paths)),
    identical(unname(vapply(file.path(input,source_names),env$atlas_qc_sha256,character(1))),
        unname(vapply(opaque_paths,env$atlas_qc_sha256,character(1)))))
baseline <- file.path(output,"methylaid-original")
dir.create(baseline)
# Exclude the opaque subdirectory from the original strict two-file fixture input.
original_input <- file.path(temporary,"original")
dir.create(original_input)
stopifnot(all(file.copy(file.path(input,source_names),original_input)))
command <- file.path(R.home("bin"),"Rscript")
status <- system2(command,c("--vanilla",shQuote(methylaid_test),
    shQuote(original_input),shQuote(baseline)),stdout=file.path(output,"methylaid-original.log"),
    stderr=file.path(output,"methylaid-original.log"))
stopifnot(status==0L)
actual <- file.path(output,"native")
dir.create(actual)
env$atlas_qc_run(file.path(opaque,"sample"),actual)
stopifnot(inherits(try(env$atlas_qc_run(file.path(opaque,"sample"),actual),
    silent=TRUE),"try-error"))

read_table <- function(path) read.delim(path,check.names=FALSE,stringsAsFactors=FALSE)
screen <- read_table(file.path(actual,"sample-screen.tsv"))
old_screen <- read_table(file.path(baseline,"diagnostic.tsv"))
stopifnot(identical(screen$metric,old_screen$metric),
    identical(screen$flagged,old_screen$flagged),
    identical(screen$reference_threshold,old_screen$reference_threshold))
# The original metric file used write.table's shorter numeric serialization.
# Reuse that serializer, not a new numerical tolerance, for the same five values.
comparison <- file.path(output,"methylaid-reserialized.tsv")
write.table(screen,comparison,sep="\t",quote=FALSE,row.names=FALSE)
stopifnot(identical(readLines(comparison),readLines(file.path(baseline,"diagnostic.tsv"))))
expected_ids <- readLines(file.path(original,"technical-cohort-qc-denominator.txt"))
stopifnot(identical(readLines(file.path(actual,"denominator.txt")),expected_ids))
old <- read_table(gzfile(file.path(original,"technical-control-correction-probes.tsv.gz")))
probes <- read_table(gzfile(file.path(actual,"probe-qc.tsv.gz")))
stopifnot(length(expected_ids)==408966L,!anyDuplicated(old$Probe_ID),
    identical(probes$Probe_ID,expected_ids),!anyDuplicated(probes$Probe_ID))
at <- match(expected_ids,old$Probe_ID)
stopifnot(!anyNA(at))
old <- old[at,,drop=FALSE]
equal_numeric <- function(a,b) {
    stopifnot(identical(is.na(a),is.na(b)))
    ok <- is.finite(a)&is.finite(b)
    stopifnot(all(is.na(a)|ok),all(is.na(b)|ok),max(abs(a[ok]-b[ok]))<=1e-12)
}
equal_numeric(probes$pOOBAH,old$corrected_p)
equal_numeric(probes$beta,old$corrected_beta)
stopifnot(identical(probes$processing_mask,old$corrected_mask))
raw <- sesame::readIDATpair(file.path(opaque,"sample"),platform="HM450",min_beads=3L)
attr(raw,"controls") <- NULL
direct <- sesame::prepSesame(raw,"QCDPB")
direct_unmasked <- sesame::getBetas(direct,mask=FALSE)
direct_at <- match(expected_ids,raw$Probe_ID)
stopifnot(!anyNA(direct_at),identical(names(direct_unmasked),raw$Probe_ID),
    identical(probes$bead_or_missing_address,unname(raw$mask[direct_at])))
equal_numeric(probes$unmasked_beta,unname(direct_unmasked[direct_at]))
rm(raw,direct,direct_unmasked)
expected_valid <- is.finite(old$corrected_p)&old$corrected_p>=0&old$corrected_p<=.05&
    is.finite(old$corrected_beta)&old$corrected_beta>0&old$corrected_beta<1&!old$corrected_mask
stopifnot(identical(probes$valid,expected_valid),sum(probes$valid)==366397L,
    identical(is.finite(probes$M),probes$valid),all(is.na(probes$M[!probes$valid])))
expected_M <- rep(NA_real_,length(expected_ids))
expected_M[expected_valid] <- log2(old$corrected_beta[expected_valid]/
    (1-old$corrected_beta[expected_valid]))
equal_numeric(probes$M,expected_M)
exclusions <- read_table(file.path(actual,"probe-exclusions.tsv"))
old_exclusions <- read_table(file.path(original,"technical-cohort-qc-exclusions.tsv"))
stopifnot(identical(exclusions,old_exclusions),sum(exclusions$exclusive)==408966L)
receipt <- read_table(file.path(actual,"receipt.tsv"))
values <- setNames(receipt$value,receipt$key)
stopifnot(values[["scientific_admission"]]=="false",values[["sample_admission"]]=="false",
    values[["n1_frozen"]]=="false",values[["disease_effects_fitted"]]=="false")
writeLines(c("scope=existing_unrelated_technical_fixture_only","status=passed",
    "opaque_prefix_received=true","all_408966_named_outputs_compared=true",
    "native_MethylAid_metrics_and_flags_compared=true","scientific_admission=false",
    paste0("native_module_sha256=",env$atlas_qc_sha256(module)),
    paste0("original_methylaid_test_sha256=",env$atlas_qc_sha256(methylaid_test))),
    file.path(output,"qualification.txt"))
unlink(temporary,recursive=TRUE)
