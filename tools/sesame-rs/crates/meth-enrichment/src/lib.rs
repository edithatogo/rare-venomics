// SPDX-License-Identifier: GPL-2.0-only
//! Probe-aware enrichment with explicit native annotation and tail boundaries.
//!
//! The named mapping, equivalent-probe counts, fractional selected counts,
//! tricube probability weights, set construction and complete-family BH follow
//! the frozen missMethyl 1.44.0 contract. Native symbol/alias resolution and the
//! original BiasedUrn tail remain explicit inputs; no R code runs in this crate.
//!
//! The separate bounded weighted-urn recurrence is an independent diagnostic.
//! It does not silently replace missMethyl's default-precision raw tail.
//! Supported numerical scope must be received from an independent hosted oracle.

#![forbid(unsafe_code)]

mod mapping;
mod statistics;

pub use mapping::{
    AnnotationIdentity, AnnotationPair, Feature, Gene, Mapping, Platform, Probe, ProbeDisposition,
    ProbeResult, map_probes,
};
pub use statistics::{
    EnrichmentRow, Family, GeneSet, NativeTail, SetDisposition, SetSummary, TailRequest, adjust_bh,
    diagnostic_wallenius_tail, estimate_probability_weights, prepare_family, receive_native_tails,
};

use std::fmt;

/// Errors reject an entire incompatible exchange, rather than dropping its rows.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum EnrichmentError {
    /// An input collection is empty where the native contract requires data.
    EmptyInput,
    /// An ID is malformed, duplicated, or not in the declared input universe.
    InvalidIdentity,
    /// Platform, genome build, annotation presence, or feature scope conflicts.
    IncompatibleAnnotation,
    /// No selected gene remains after the declared feature restriction.
    NoSelectedGenes,
    /// A numeric input, probability, count, or derived odds is outside its domain.
    InvalidNumeric,
    /// A native exchange changes row order, parameters, decisions, or its BH family.
    ExchangeMismatch,
    /// The explicitly bounded independent recurrence would exceed its work budget.
    WorkLimit,
    /// A recurrence loses probability mass or underflows an interior positive tail.
    NumericalFailure,
}

impl fmt::Display for EnrichmentError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for EnrichmentError {}

/// Frozen numerical comparison rule; decisions and identities are checked exactly.
pub const NATIVE_TOLERANCE: f64 = 1e-12;

pub(crate) fn near(a: f64, b: f64) -> bool {
    a.is_finite()
        && b.is_finite()
        && ((a - b).abs() <= NATIVE_TOLERANCE
            || (a - b).abs() <= NATIVE_TOLERANCE * a.abs().max(b.abs()))
}

pub(crate) fn clean_id(id: &str) -> bool {
    !id.is_empty()
        && id.is_ascii()
        && !id
            .bytes()
            .any(|c| c.is_ascii_whitespace() || c.is_ascii_control())
}

// R sums use an extended accumulator where available. Compensation preserves
// small multimap contributions without requiring a platform-specific float type.
pub(crate) fn sum(values: impl IntoIterator<Item = f64>) -> f64 {
    let mut total: f64 = 0.0;
    let mut correction = 0.0;
    for value in values {
        let next = total + value;
        correction += if total.abs() >= value.abs() {
            (total - next) + value
        } else {
            (value - next) + total
        };
        total = next;
    }
    total + correction
}
