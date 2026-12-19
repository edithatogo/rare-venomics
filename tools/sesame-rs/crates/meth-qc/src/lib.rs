// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 Rare-Venomics contributors.
// MethylAid-derived summary semantics, adapted 19 December 2026; see NOTICE.md.

//! Checked native MethylAid detection and HM450 summary boundaries.
//!
//! The default numerical core contains the preserved summary-v1 input API and
//! native negative-control median/MAD detection over complete integer signal
//! vectors. The optional `idat` feature reuses meth-io and meth-types for bounded,
//! named input joins. See README.md for the separately qualified array-v1 scope.
//!
//! Missing loci remain in detection denominators. Native zero replacement,
//! literal `1 - pnorm`, control selection, exact flags and full ordered output
//! families are explicit; pOOBAH is a different method. No platform or clinical
//! admission follows from passing these technical contracts.

#![forbid(unsafe_code)]

pub mod detection;
mod normal;

#[cfg(feature = "idat")]
pub mod array;

use std::error::Error;
use std::fmt::{Display, Formatter};

/// Stable export order of the five HM450 diagnostics.
pub const METRIC_NAMES: [&str; 5] = ["MU", "OP", "BS", "HC", "DP"];

/// Pinned native HM450 reference thresholds, in [`METRIC_NAMES`] order.
pub const HM450_THRESHOLDS: [f64; 5] = [10.5, 11.75, 12.75, 13.25, 0.95];

/// A native detection probability passes only when strictly below this value.
pub const DETECTION_THRESHOLD: f64 = 0.01;

/// Fixed, named HM450 inputs for one assay; all intensities are before log2.
///
/// Array positions are the named controls in each field's order. Fixed lengths
/// prevent truncation, but do not authenticate a manifest or a channel join.
#[derive(Clone, Copy, Debug)]
pub struct Hm450SummaryInput<'a> {
    pub methylated_unmethylated_medians: [f64; 2],
    pub np_green_c_g: [f64; 2],
    pub np_red_a_t: [f64; 2],
    pub bisulfite_green_c1_c2_c3: [f64; 3],
    pub bisulfite_red_c4_c5_c6: [f64; 3],
    pub hybridization_green_high_low: [f64; 2],
    /// Complete native locus vector. R NA/NaN is represented as None.
    /// Some(NaN), infinities, and probabilities outside [0, 1] are rejected.
    pub detection_probabilities: &'a [Option<f64>],
}

/// Complete detection accounting, including missing loci.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DetectionCounts {
    pub total: usize,
    pub passing: usize,
    pub missing: usize,
}

/// Five checked diagnostics plus exact threshold decisions.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct QcSummary {
    values: [f64; 5],
    flagged: [bool; 5],
    detection: DetectionCounts,
}

impl QcSummary {
    pub fn values(&self) -> [f64; 5] {
        self.values
    }

    pub fn flagged(&self) -> [bool; 5] {
        self.flagged
    }

    pub fn detection(&self) -> DetectionCounts {
        self.detection
    }
}

/// Invalid values are errors, never an inferred quality pass.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum QcError {
    InvalidIntensity { field: &'static str, index: usize },
    EmptyDetectionUniverse,
    InvalidDetectionProbability { index: usize },
    InvalidMetric { index: usize },
}

impl Display for QcError {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidIntensity { field, index } => {
                write!(
                    f,
                    "{field}[{index}] must be a positive finite raw intensity"
                )
            }
            Self::EmptyDetectionUniverse => write!(f, "detection universe is empty"),
            Self::InvalidDetectionProbability { index } => {
                write!(f, "detection probability {index} is outside finite [0, 1]")
            }
            Self::InvalidMetric { index } => {
                write!(f, "invalid HM450 metric at index {index}")
            }
        }
    }
}

impl Error for QcError {}

// Error-free addition for the bounded finite log2 values and residuals below.
// Keep both components: forming a residual in f64 alone can lose the same
// small term that the correction pass is meant to recover.
fn sum_with_roundoff(left: f64, right: f64) -> (f64, f64) {
    let sum = left + right;
    let virtual_right = sum - left;
    let roundoff = (left - (sum - virtual_right)) + (right - virtual_right);
    (sum, roundoff)
}

// Used only for two/three control logs or their at most six residual components.
// No allocation, unbounded reduction or replacement math dependency is needed.
fn compensated_sum(values: impl Iterator<Item = f64>) -> f64 {
    let mut sum = 0.0;
    let mut correction = 0.0;
    for value in values {
        let (next, roundoff) = sum_with_roundoff(sum, value);
        sum = next;
        correction += roundoff;
    }
    sum + correction
}

fn mean_log2<const N: usize>(values: &[f64; N], field: &'static str) -> Result<f64, QcError> {
    let mut logs = [0.0; N];
    for (index, &value) in values.iter().enumerate() {
        if !value.is_finite() || value <= 0.0 {
            return Err(QcError::InvalidIntensity { field, index });
        }
        logs[index] = value.log2();
    }
    if N == 2 {
        // Preserve the native two-value MU/HC arithmetic (also the NP mean).
        return Ok(0.5 * (logs[0] + logs[1]));
    }
    // The only other caller is a fixed three-control BS channel. Native R mean
    // accumulates in extended precision and corrects the residual about its
    // initial mean. Compensate both passes here and retain subtraction roundoff;
    // a naive f64 residual pass can itself perturb an exact threshold decision.
    let divisor = N as f64;
    let mean = compensated_sum(logs.iter().copied()) / divisor;
    let residual = compensated_sum(logs.iter().flat_map(|&value| {
        let (difference, roundoff) = sum_with_roundoff(value, -mean);
        [difference, roundoff]
    }));
    Ok(mean + residual / divisor)
}

/// Apply the pinned receiver's exact `value <= threshold` rule.
///
/// Values are in [`METRIC_NAMES`] order. All must be finite, and DP must be in
/// [0, 1]. These are technical reference flags, not scientific admission.
pub fn flag_hm450(values: [f64; 5]) -> Result<[bool; 5], QcError> {
    for (index, &value) in values.iter().enumerate() {
        if !value.is_finite() || (index == 4 && !(0.0..=1.0).contains(&value)) {
            return Err(QcError::InvalidMetric { index });
        }
    }
    Ok(std::array::from_fn(|i| values[i] <= HM450_THRESHOLDS[i]))
}

/// Calculate MU, OP, BS, HC and DP without changing the native method boundary.
///
/// OP/BS average the two channel means of log2 controls. HC averages log2 high
/// and low green controls. MU averages log2 native M/U medians. DP counts all
/// finite probabilities < 0.01 over every supplied locus, including missing
/// loci. Zero intensity is rejected after the native zero-to-NA step; it is
/// never changed to a pseudocount.
pub fn summarize_hm450(input: &Hm450SummaryInput<'_>) -> Result<QcSummary, QcError> {
    let mu = mean_log2(&input.methylated_unmethylated_medians, "MU medians")?;
    let op = 0.5
        * (mean_log2(&input.np_green_c_g, "NP green C/G")?
            + mean_log2(&input.np_red_a_t, "NP red A/T")?);
    let bs = 0.5
        * (mean_log2(&input.bisulfite_green_c1_c2_c3, "BS green C1/C2/C3")?
            + mean_log2(&input.bisulfite_red_c4_c5_c6, "BS red C4/C5/C6")?);
    let hc = mean_log2(&input.hybridization_green_high_low, "HYB green high/low")?;
    let mut detection = DetectionCounts {
        total: input.detection_probabilities.len(),
        passing: 0,
        missing: 0,
    };
    if detection.total == 0 {
        return Err(QcError::EmptyDetectionUniverse);
    }
    for (index, probability) in input.detection_probabilities.iter().enumerate() {
        match probability {
            None => detection.missing += 1,
            Some(p) if p.is_finite() && (0.0..=1.0).contains(p) => {
                detection.passing += usize::from(*p < DETECTION_THRESHOLD);
            }
            Some(_) => return Err(QcError::InvalidDetectionProbability { index }),
        }
    }
    let dp = detection.passing as f64 / detection.total as f64;
    let values = [mu, op, bs, hc, dp];
    Ok(QcSummary {
        values,
        flagged: flag_hm450(values)?,
        detection,
    })
}
