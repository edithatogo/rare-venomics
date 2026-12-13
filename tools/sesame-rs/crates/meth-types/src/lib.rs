//! First SeSAMe.rs shared boundary: immutable, named column-major buffers.
//!
//! This module does not preprocess, transform, admit, or fit measurements.
//! Values are borrowed without numeric conversion; status and provenance
//! semantics belong to the receiving assay contract.

#![forbid(unsafe_code)]

use std::collections::HashSet;

pub mod observed;
pub use observed::{MethylationScale, ObservationError, ObservedValuesRef};

/// A structural or ordered-identity error, not a scientific disposition.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ContractError {
    EmptyAxis,
    BlankId,
    DuplicateId,
    Shape,
    AxisMismatch,
    InvalidFlags,
}

/// Explicit provenance stage for a numeric plane.
///
/// Raw measurements, corrected values, normalized views, posteriors and
/// imputed predictions remain separate; never silently overwrite observations.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ValueOrigin {
    ObservedRaw,
    ObservedCorrected,
    Normalized,
    LatentPosterior,
    Imputed,
}

/// Versioned per-cell status/reason bitflags.
///
/// Independent flags may coexist (for example, `MEASURED | QC_HELD`). Unknown
/// higher bits are rejected rather than silently discarded.
#[repr(transparent)]
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct CellFlags(u32);

impl CellFlags {
    pub const MEASURED: Self = Self(1 << 0);
    pub const QC_HELD: Self = Self(1 << 1);
    pub const SIGNAL_MISSING: Self = Self(1 << 2);
    pub const PROBE_ABSENT: Self = Self(1 << 3);
    pub const MAPPING_AMBIGUOUS: Self = Self(1 << 4);
    pub const SUSPECTED_STRUCTURAL_LOSS: Self = Self(1 << 5);
    pub const FAILED_MEASUREMENT: Self = Self(1 << 6);
    pub const DERIVED_NORMALIZATION: Self = Self(1 << 7);
    pub const LATENT_POSTERIOR: Self = Self(1 << 8);
    pub const IMPUTED_PREDICTION: Self = Self(1 << 9);
    pub const ALL_DEFINED: u32 = (1 << 10) - 1;

    pub const fn empty() -> Self {
        Self(0)
    }

    pub const fn bits(self) -> u32 {
        self.0
    }

    pub const fn try_from_bits(bits: u32) -> Result<Self, ContractError> {
        if bits & !Self::ALL_DEFINED != 0 {
            return Err(ContractError::InvalidFlags);
        }
        Ok(Self(bits))
    }

    pub const fn is_empty(self) -> bool {
        self.0 == 0
    }

    pub const fn contains(self, other: Self) -> bool {
        (self.0 & other.0) == other.0
    }

    pub const fn intersects(self, other: Self) -> bool {
        (self.0 & other.0) != 0
    }

    pub const fn union(self, other: Self) -> Self {
        Self(self.0 | other.0)
    }
}

/// Validated, ordered feature and assay identifiers.
///
/// Identifiers are compared exactly, not normalised, sorted, or relabelled.
/// Constructing axes does not establish sample independence or provenance.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct AxesRef<'a> {
    feature_ids: &'a [String],
    assay_ids: &'a [String],
}

fn validate_axis(ids: &[String]) -> Result<(), ContractError> {
    if ids.is_empty() {
        return Err(ContractError::EmptyAxis);
    }
    let mut seen = HashSet::with_capacity(ids.len());
    for id in ids {
        if id.trim().is_empty() {
            return Err(ContractError::BlankId);
        }
        if !seen.insert(id.as_str()) {
            return Err(ContractError::DuplicateId);
        }
    }
    Ok(())
}

impl<'a> AxesRef<'a> {
    pub fn try_new(
        feature_ids: &'a [String],
        assay_ids: &'a [String],
    ) -> Result<Self, ContractError> {
        validate_axis(feature_ids)?;
        validate_axis(assay_ids)?;
        Ok(Self {
            feature_ids,
            assay_ids,
        })
    }

    pub fn feature_ids(&self) -> &'a [String] {
        self.feature_ids
    }

    pub fn assay_ids(&self) -> &'a [String] {
        self.assay_ids
    }

    pub fn shape(&self) -> (usize, usize) {
        (self.feature_ids.len(), self.assay_ids.len())
    }
}

/// Contiguous feature-by-assay, column-major view.
///
/// No allocation or copy of the matrix values is performed by this view.
/// Exact integer counts remain integers, and numeric NaN remains untouched.
/// Construct status, weight and other views separately and validate alignment.
#[derive(Debug)]
pub struct DenseRef<'a, T> {
    data: &'a [T],
    axes: AxesRef<'a>,
}

impl<'a, T> DenseRef<'a, T> {
    pub fn try_new(data: &'a [T], axes: AxesRef<'a>) -> Result<Self, ContractError> {
        let (rows, cols) = axes.shape();
        if rows.checked_mul(cols) != Some(data.len()) {
            return Err(ContractError::Shape);
        }
        Ok(Self { data, axes })
    }

    pub fn as_slice(&self) -> &'a [T] {
        self.data
    }

    pub fn axes(&self) -> AxesRef<'a> {
        self.axes
    }

    /// Return one value, without changing the original layout.
    pub fn get(&self, row: usize, col: usize) -> Option<&'a T> {
        let (rows, cols) = self.axes.shape();
        if row >= rows || col >= cols {
            return None;
        }
        // Shape validation ensures the bounded index cannot overflow.
        self.data.get(col * rows + row)
    }

    /// Require exact ordered feature and assay IDs, including for different
    /// numeric/status element types; shape alone is insufficient.
    pub fn require_same_axes<U>(&self, other: &DenseRef<'_, U>) -> Result<(), ContractError> {
        if self.axes != other.axes {
            return Err(ContractError::AxisMismatch);
        }
        Ok(())
    }
}
