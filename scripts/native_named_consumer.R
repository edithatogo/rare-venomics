# Candidate native named TSV exchange. Synthetic-only until scientific admission,
# actual-device evidence and the production-size memory contract are received.
# No new statistical backend, package dependency or clinical processing path.
atlas_sha256 <- function(path) {
    stopifnot(length(path)==1L,file.exists(path),!dir.exists(path))
    answer <- system2("sha256sum",c("--",shQuote(path)),stdout=TRUE,stderr=TRUE)
    stopifnot(length(answer)==1L,grepl("^[0-9a-f]{64} ",answer))
    substr(answer,1L,64L)
}

atlas_read_tsv <- function(path) {
    # ponytail: strict small synthetic-file reader; qualify actual-scale memory
    # before accepting cohort input. Retain literal empty and NA fields until
    # explicit validation instead of automatic coercion or name repair.
    lines <- withCallingHandlers(readLines(path,warn=TRUE,encoding="UTF-8"),
        warning=function(w) stop(conditionMessage(w),call.=FALSE))
    stopifnot(length(lines)>=2L,all(nzchar(lines)),all(validUTF8(lines)))
    parts <- strsplit(paste0(lines,"\t."),"\t",fixed=TRUE)
    widths <- lengths(parts)-1L
    stopifnot(length(unique(widths))==1L,widths[1L]>=2L)
    values <- do.call(rbind,lapply(parts,function(x) x[-length(x)]))
    header <- values[1L,]
    stopifnot(all(nzchar(header)),!anyDuplicated(header))
    values <- values[-1L,,drop=FALSE]
    colnames(values) <- header
    as.data.frame(values,optional=TRUE,stringsAsFactors=FALSE)
}

atlas_numeric <- function(x,allow_na=FALSE) {
    values <- as.character(x)
    missing <- values=="NA"
    stopifnot(!anyNA(values),allow_na||!any(missing))
    valid <- grepl("^[+-]?([0-9]+(\\.[0-9]*)?|\\.[0-9]+)([eE][+-]?[0-9]+)?$",values)
    stopifnot(all(missing|valid))
    result <- suppressWarnings(as.numeric(values))
    stopifnot(all(is.na(result[missing])),all(is.finite(result[!missing])))
    result
}

atlas_ids <- function(x) {
    stopifnot(length(x)>0L,!anyNA(x),!anyDuplicated(x),
        all(grepl("^synthetic-[A-Za-z0-9_-]+$",x)))
    x
}

atlas_axis <- function(expected,received) {
    atlas_ids(expected)
    atlas_ids(received)
    stopifnot(length(expected)==length(received),setequal(expected,received))
    match(expected,received)
}

atlas_read_study <- function(root,manifest_sha256) {
    files <- c("features.tsv","samples.tsv","design.tsv","M.tsv")
    manifest_path <- file.path(root,"manifest.tsv")
    stopifnot(length(manifest_sha256)==1L,grepl("^[0-9a-f]{64}$",manifest_sha256),
        atlas_sha256(manifest_path)==manifest_sha256)
    manifest <- atlas_read_tsv(manifest_path)
    stopifnot(identical(names(manifest),c("key","value")),
        identical(manifest$key,c("scope","scale",files)),
        identical(manifest$value[1:2],c("synthetic_only","M_log2_ratio")))
    pins <- setNames(manifest$value[-(1:2)],files)
    stopifnot(all(grepl("^[0-9a-f]{64}$",pins)))
    check_hashes <- function() {
        stopifnot(atlas_sha256(manifest_path)==manifest_sha256,
            identical(unname(vapply(file.path(root,files),atlas_sha256,character(1))),
                unname(pins)))
    }
    check_hashes()
    f <- atlas_read_tsv(file.path(root,files[1L]))
    s <- atlas_read_tsv(file.path(root,files[2L]))
    x <- atlas_read_tsv(file.path(root,files[3L]))
    m <- atlas_read_tsv(file.path(root,files[4L]))
    check_hashes()
    stopifnot(identical(names(f),c("probe","build","chr","start0","end0")),
        identical(names(s),c("sample","case")),
        all(f$build=="hg38"),all(f$chr %in% paste0("chr",c(1:22,"X","Y"))),
        names(m)[1L]=="probe",identical(names(x)[1:3],c("sample","intercept","case")),
        all(grepl("^[A-Za-z][A-Za-z0-9_]*$",names(x)[-1L])))
    atlas_ids(f$probe)
    atlas_ids(s$sample)
    f$start0 <- atlas_numeric(f$start0)
    f$end0 <- atlas_numeric(f$end0)
    stopifnot(all(f$start0>=0&f$start0==floor(f$start0)),all(f$end0==f$start0+2),
        all(f$end0<2^31),all(s$case %in% c("0","1")))
    s$case <- as.integer(s$case)
    stopifnot(all(tabulate(s$case+1L,nbins=2L)>=2L))
    i <- atlas_axis(f$probe,m$probe)
    j <- atlas_axis(s$sample,names(m)[-1L])
    k <- atlas_axis(s$sample,x$sample)
    raw_m <- as.matrix(m[i,j+1L,drop=FALSE])
    raw_x <- as.matrix(x[k,-1L,drop=FALSE])
    M <- matrix(atlas_numeric(raw_m,allow_na=TRUE),nrow=nrow(f),
        dimnames=list(f$probe,s$sample))
    X <- matrix(atlas_numeric(raw_x),nrow=nrow(s),
        dimnames=list(s$sample,names(x)[-1L]))
    stopifnot(all(X[,"intercept"]==1),all(X[,"case"]==s$case),
        qr(X)$rank==ncol(X),nrow(X)-ncol(X)>=5L)
    list(features=f,samples=s,M=M,design=X,manifest_sha256=manifest_sha256,
        input_sha256=pins,scope="synthetic_only")
}

atlas_feature_families <- function(study) {
    stopifnot(identical(study$scope,"synthetic_only"))
    M <- study$M
    X <- study$design
    # Recheck identities and declared roles at the consuming boundary: a
    # previously read list can be reordered or changed after file validation.
    stopifnot(is.matrix(M),is.numeric(M),is.matrix(X),is.numeric(X),
        identical(rownames(M),study$features$probe),
        identical(colnames(M),study$samples$sample),
        identical(colnames(M),rownames(X)),
        all(c("intercept","case") %in% colnames(X)),
        is.integer(study$samples$case),length(study$samples$case)==ncol(M),
        all(study$samples$case %in% c(0L,1L)),
        all(is.finite(X)),all(X[,"intercept"]==1),
        all(X[,"case"]==study$samples$case),
        all(is.finite(M)|is.na(M)),!any(is.nan(M)))
    atlas_ids(rownames(M))
    atlas_ids(colnames(M))
    valid <- is.finite(M)
    case <- study$samples$case==1L
    n0 <- rowSums(valid[,!case,drop=FALSE])
    n1 <- rowSums(valid[,case,drop=FALSE])
    rank <- vapply(seq_len(nrow(M)),function(i) {
        if (!any(valid[i,])) return(0L)
        qr(X[valid[i,],,drop=FALSE])$rank
    },integer(1))
    df <- rowSums(valid)-rank
    eligible <- study$features$chr %in% paste0("chr",1:22)
    estimable <- rank==ncol(X)&df>=5L
    primary <- eligible&estimable&rowSums(valid)==ncol(M)
    sensitivity <- eligible&estimable&n0>=ceiling(.8*sum(!case))&n1>=ceiling(.8*sum(case))
    list(primary=rownames(M)[primary],sensitivity=rownames(M)[sensitivity],
        audit=data.frame(probe=rownames(M),eligible=eligible,control_valid=n0,case_valid=n1,
            rank=rank,residual_df=df,primary=primary,sensitivity=sensitivity))
}

atlas_fit_family <- function(Y,X) {
    # Separate whole-family native fits; no chunk-wise moderation or BH.
    stopifnot(is.matrix(Y),is.matrix(X),nrow(Y)>0L,is.numeric(Y),is.numeric(X),
        !is.null(rownames(Y)),!anyDuplicated(rownames(Y)),
        !is.null(colnames(Y)),identical(colnames(Y),rownames(X)),
        !anyDuplicated(colnames(Y)),"case" %in% colnames(X),all(is.finite(X)),
        all(is.finite(Y)|is.na(Y)),!any(is.nan(Y)))
    for (i in seq_len(nrow(Y))) {
        keep <- is.finite(Y[i,])
        stopifnot(sum(keep)-ncol(X)>=5L,qr(X[keep,,drop=FALSE])$rank==ncol(X))
    }
    fit <- limma::lmFit(Y,X)
    mod <- limma::eBayes(fit,trend=FALSE,robust=FALSE)
    tt <- limma::topTable(mod,coef="case",number=Inf,sort.by="none",confint=TRUE)
    ordinary <- fit$stdev.unscaled[,"case"]*fit$sigma
    se <- mod$stdev.unscaled[,"case"]*sqrt(mod$s2.post)
    stopifnot(identical(rownames(tt),rownames(Y)),all(is.finite(ordinary)&ordinary>=0),
        all(is.finite(se)&se>0),all(is.finite(tt$logFC)),all(is.finite(tt$P.Value)),
        all(tt$P.Value>=0&tt$P.Value<=1),all(is.finite(tt$adj.P.Val)),
        all(is.finite(tt$CI.L)&is.finite(tt$CI.R)),
        max(abs(tt$adj.P.Val-p.adjust(tt$P.Value,"BH")))<=1e-12)
    data.frame(id=rownames(Y),effect=tt$logFC,ordinary_se=ordinary,moderated_se=se,
        residual_df=fit$df.residual,moderated_df=mod$df.total,p=tt$P.Value,bh=tt$adj.P.Val,
        ci_lower=tt$CI.L,ci_upper=tt$CI.R)
}

atlas_region_id <- function(features) {
    start <- (features$start0%/%1000)*1000
    sprintf("%s:%.0f:%.0f",features$chr,start,start+1000)
}

atlas_reference_has_duplicate_anchor <- function(features) {
    key <- sprintf("%s:%s:%.0f",features$build,features$chr,features$start0)
    duplicated(key)|duplicated(key,fromLast=TRUE)
}

atlas_common_regions <- function(discovery,replication,frozen_path,frozen_sha256) {
    stopifnot(identical(discovery$scope,"synthetic_only"),
        identical(replication$scope,"synthetic_only"),
        length(intersect(discovery$samples$sample,replication$samples$sample))==0L,
        atlas_sha256(frozen_path)==frozen_sha256)
    frozen <- atlas_read_tsv(frozen_path)
    stopifnot(atlas_sha256(frozen_path)==frozen_sha256,
        identical(names(frozen),c("region","probe")))
    atlas_ids(frozen$probe)
    d <- discovery$features
    r <- replication$features
    dprimary <- setdiff(atlas_feature_families(discovery)$primary,
        d$probe[atlas_reference_has_duplicate_anchor(d)])
    rprimary <- setdiff(atlas_feature_families(replication)$primary,
        r$probe[atlas_reference_has_duplicate_anchor(r)])
    di <- match(frozen$probe,d$probe)
    stopifnot(!anyNA(di),all(frozen$probe %in% dprimary),
        identical(frozen$region,atlas_region_id(d[di,,drop=FALSE])))
    ids_by_region <- split(frozen$probe,frozen$region)
    regions <- names(ids_by_region)
    d_region <- atlas_region_id(d)
    stopifnot(all(lengths(ids_by_region)>=3L))
    # A selected frozen region must retain its complete discovery membership.
    # Replication-only or outcome-selected substitutes are prohibited.
    for (region in regions) stopifnot(setequal(ids_by_region[[region]],
        intersect(d$probe[d_region==region],dprimary)))
    matches <- match(frozen$probe,r$probe)
    present <- !is.na(matches)
    compatible <- rep(FALSE,nrow(frozen))
    coord <- c("build","chr","start0","end0")
    compatible[present] <- Reduce(`&`,lapply(coord,function(k)
        d[[k]][di[present]]==r[[k]][matches[present]]))
    conflict <- present&!compatible
    common <- compatible&frozen$probe %in% rprimary
    audit <- lapply(regions,function(region) {
        at <- frozen$region==region
        n <- sum(common&at)
        status <- if (any(conflict&at)) "coordinate_conflict" else
            if (n<3L) "insufficient_common" else "tested"
        data.frame(region=region,discovery_count=sum(at),common_count=as.integer(n),
            absent_count=sum(!present&at),conflicting_count=sum(conflict&at),
            status=status)
    })
    audit <- do.call(rbind,audit)
    tested <- audit$region[audit$status=="tested"]
    members <- frozen[common&frozen$region %in% tested,,drop=FALSE]
    scores <- function(study) {
        Y <- matrix(numeric(length(tested)*ncol(study$M)),nrow=length(tested),ncol=ncol(study$M),
            dimnames=list(tested,colnames(study$M)))
        for (i in seq_along(tested)) {
            probes <- members$probe[members$region==tested[i]]
            stopifnot(length(probes)>=3L,all(is.finite(study$M[probes,,drop=FALSE])))
            Y[i,] <- colMeans(study$M[probes,,drop=FALSE])
        }
        Y
    }
    list(audit=audit,members=members,discovery=scores(discovery),replication=scores(replication),
        frozen_sha256=frozen_sha256,discovery_manifest_sha256=discovery$manifest_sha256,
        replication_manifest_sha256=replication$manifest_sha256)
}

# Full precision, explicit identity columns and no overwrite.  Used only on
# the generated synthetic results while the clinical route is held.
atlas_write_result <- function(x,path) {
    stopifnot(is.data.frame(x),length(path)==1L,!is.na(path),nzchar(path),
        dir.exists(dirname(path)),!anyDuplicated(names(x)),
        all(nzchar(names(x))),!any(grepl("[\t\r\n]",names(x))))
    values <- lapply(x,function(v) {
        if (is.numeric(v)) {
            stopifnot(!any(is.nan(v)),all(is.finite(v)|is.na(v)))
            ifelse(is.na(v),"NA",sprintf("%.17g",v))
        } else {
            v <- ifelse(is.na(v),"NA",as.character(v))
            stopifnot(!any(grepl("[\t\r\n]",v)))
            v
        }
    })
    # Base file.link publishes a complete file only if the destination is absent.
    # ponytail: selected native filesystem must support same-filesystem hard links;
    # refuse unsupported filesystems instead of falling back to an overwriting rename.
    staging <- tempfile(".atlas-result-",tmpdir=dirname(path))
    stopifnot(dir.create(staging,mode="0700"))
    on.exit(unlink(staging,recursive=TRUE),add=TRUE)
    temporary <- file.path(staging,"result.tsv")
    write.table(as.data.frame(values,optional=TRUE),temporary,sep="\t",quote=FALSE,
        row.names=FALSE,na="NA")
    hash <- atlas_sha256(temporary)
    stopifnot(file.link(temporary,path))
    hash
}
