#!/usr/bin/env Rscript
# Invented full-sized comparison only; no cohort records or measured genomic features.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==2L,args[2L] %in% c("18","22"))
root <- args[1L]
n <- as.integer(args[2L])
p <- 408966L
stopifnot(dir.exists(root),getRversion()>="4.5.0",getRversion()<"4.6.0",
    as.character(packageVersion("limma"))=="3.66.0")
suppressPackageStartupMessages(library(limma))
i <- seq_len(p)
j <- seq_len(n)
features <- sprintf("synthetic-f%06d",i)
samples <- sprintf("synthetic-s%02d",j)
case <- (j-1L)%%2L
sex <- (j%/%3L)%%2L
chips <- if (n==22L) 5L else 4L
chip <- ((j-1L)%/%2L)%%chips+1L
batch <- outer(chip,seq.int(2L,chips),"==")
colnames(batch) <- paste0("chip",seq.int(2L,chips))
design <- cbind(intercept=rep(1,n),case=case,sex=sex,batch)
rownames(design) <- samples
stopifnot(qr(design)$rank==ncol(design),n-ncol(design)>=5L)
M <- matrix(0,nrow=p,ncol=n,dimnames=list(features,samples))
for (k in j) {
    M[,k] <- ((i%%23L)-11L)/16 + ((i%%31L)-15L)/16*case[k] +
        sex[k]/8 + chip[k]/16 +
        ((i%%7L)+1L)*(((i%%97L+13L*k+(i%%17L)*k*k)%%29L)-14L)/128
}
# Retain one prespecified missingness pattern with enough residual df and both arms.
M[i%%101L==2L,1L] <- NA_real_
stopifnot(qr(design[-1L,,drop=FALSE])$rank==ncol(design))
contrast <- matrix(0,nrow=ncol(design),ncol=1L,
    dimnames=list(colnames(design),"case"))
contrast["case",1] <- 1
options(digits=17)
write.csv(data.frame(row=rownames(M),M,check.names=FALSE),file.path(root,"input_log2.csv"),row.names=FALSE,na="NA")
write.csv(data.frame(row=rownames(design),design,check.names=FALSE),file.path(root,"design.csv"),row.names=FALSE)
write.csv(data.frame(row=rownames(contrast),contrast,check.names=FALSE),file.path(root,"contrasts.csv"),row.names=FALSE)
fit <- eBayes(contrasts.fit(lmFit(M,design),contrast),trend=FALSE,robust=FALSE)
effect <- as.numeric(fit$coefficients[,1L])
unscaled <- as.numeric(fit$stdev.unscaled[,1L])
moderated <- sqrt(fit$s2.post)*unscaled
margin <- qt(.975,fit$df.total)*moderated
result <- data.frame(feature_id=features,estimate=effect,stdev_unscaled=unscaled,
    s2_post=fit$s2.post,ordinary_se=fit$sigma*unscaled,moderated_se=moderated,
    df_residual=fit$df.residual,df_total=fit$df.total,t=as.numeric(fit$t[,1L]),
    p_value=as.numeric(fit$p.value[,1L]),adj_p_value=p.adjust(fit$p.value[,1L],"BH"),
    ci_lower=effect-margin,ci_upper=effect+margin)
stopifnot(nrow(result)==p,all(is.finite(as.matrix(result[,-1L]))))
options(digits=17)
write.csv(result,file.path(root,"oracle.csv"),row.names=FALSE,na="NA")
capture.output(sessionInfo(),file=file.path(root,"session-info.txt"))
