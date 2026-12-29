# SPDX-License-Identifier: GPL-2.0-only
# Base R controls on invented sets only. Never supply these as reference data.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==1L)
options(warn=2)
source(args[[1L]])
reject <- function(expr) {
    stopifnot(inherits(try(force(expr), silent=TRUE), "try-error"))
}
clock <- new_clock()
seen <- 0L
value <- clock$measure("once", 2L, {
    seen <- seen+1L
    c(3L, 5L)
})
stopifnot(identical(value,c(3L,5L)), seen==1L, nrow(clock$rows())==1L)
reject(clock$measure("once", 2L, 1L))
reject(clock$measure("empty", 0L, NULL))
reject(clock$measure("failed", 1L, stop("interruption")))
stopifnot(nrow(clock$rows())==1L)
reject(check_values(c(1,2),c("1")))
reject(check_values(NA_real_, NA_real_))
reject(check_values(1, "0.999"))
reject(check_values(0.05, "0.05000000000001", decisions=TRUE))

# Correcting a raw value above one must not shrink the adjustment family.
terms <- data.frame(collection="GO", set_id=c("X","Y","Z"),
    disposition=c("tested","no_gene_in_tested_universe","tested"),
    N=c("1","0","2"), fractional_DE=c("0.75","NA","1"),
    native_integer_DE=c("0","NA","1"), draws="1", odds=c("1.2","NA","1"),
    raw_p=c("1.1","NA","0.02"), received_p=c("1","NA","0.02"),
    raw_fdr=c("1","NA","0.04"), received_fdr=c("1","NA","0.04"))
audit <- data.frame(collection="GO", set_id=c("X","Z"),
    original_tail_sum=c("1.1","0.02"), native_zero_fallback="FALSE")
tail_sum <- function(x, red, white, draws, odds) {
    stopifnot(red+white==4L, draws==1L)
    if (red==1L) {
        stopifnot(x==0.75, odds==1.2)
        1.1
    } else {
        stopifnot(x==1, red==2L, odds==1)
        0.02
    }
}
trial <- function(x=terms,y=audit,fn=tail_sum) {
    timer <- new_clock()
    measure_family(timer,"GO",x,y,4L,fn)
    timer$rows()
}
result <- trial()
stopifnot(identical(result$stage,c("GO_tail","GO_raw_BH","GO_received_BH")),
    identical(result$items,rep(2L,3L)), all(is.finite(as.matrix(result[3:5]))),
    all(as.matrix(result[3:5])>=0))
reject(trial(y=audit[2:1,]))
reject(trial(y=transform(audit,native_zero_fallback="TRUE")))
reject(trial(y=transform(audit,collection="other")))
reject(trial(x=terms[-1L,]))
reject(trial(x=transform(terms,disposition="tested")))
reject(trial(x=transform(terms,raw_p=c("1","NA","0.02"))))
reject(trial(x=transform(terms,received_p=raw_p)))
reject(trial(x=transform(terms,raw_fdr=raw_p)))
reject(trial(x=transform(terms,received_fdr=received_p)))
reject(trial(x=transform(terms,set_id="X")))
reject(trial(fn=function(...) 0.5))
reject(trial(fn=function(...) NaN))

# Exercise distinct adjustments and the exact native-zero boundary.
small <- transform(terms,raw_p=c("2e-13","NA","0.02"),
    raw_fdr=c("4e-13","NA","0.02"))
small_audit <- transform(audit,original_tail_sum=c("2e-13","0.02"))
positive <- function(x,...) if (x<1) 2e-13 else 0.02
stopifnot(nrow(trial(small,small_audit,positive))==3L)
reject(trial(transform(small,received_fdr=raw_fdr),small_audit,positive))
reject(trial(transform(small,raw_fdr=received_fdr),small_audit,positive))
reject(trial(small,small_audit,function(x,...) if (x<1) 0 else 0.02))
cat("Stage timer, family membership, unrounded inputs, tails and both BH controls passed\n")
