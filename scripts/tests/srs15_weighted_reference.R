# Independent ordinary weighted coefficient reference, not a moderated fit.
# Canonical producer reference environment, not the older Atlas R image.
stopifnot(
    as.character(getRversion()) == "4.5.0",
    as.character(packageVersion("limma")) == "3.68.5",
    as.character(packageVersion("statmod")) == "1.5.2"
)
options(digits = 17)
design <- cbind(intercept = rep(1, 6), case = c(0, 0, 0, 1, 1, 1))
y <- c(1, 2, 5, 3, 4, 9)
w <- c(1, 2, 0, 3, 1, 2)
delta <- 2^-40
near <- function(sign) c(-1, 0, 1, -1 + sign * delta, sign * delta, 1 + sign * delta)
expr <- rbind(
    heterogeneous = y,
    equal = y,
    globally_scaled = y,
    negative_tiny = near(-1),
    exact_zero = near(0),
    positive_tiny = near(1)
)
weights <- rbind(w, rep(1, 6), 4 * w, rep(1, 6), rep(1, 6), rep(1, 6))
fit <- limma::lmFit(expr, design, weights = weights)
result <- data.frame(
    feature_id = rownames(expr),
    intercept = fit$coefficients[, 1],
    effect = fit$coefficients[, 2],
    df = fit$df.residual,
    sigma_squared = fit$sigma^2,
    unscaled_effect_variance = fit$stdev.unscaled[, 2]^2,
    ordinary_effect_variance = (fit$sigma * fit$stdev.unscaled[, 2])^2
)
write.table(result, sep = "\t", row.names = FALSE, quote = FALSE, na = "NA")
