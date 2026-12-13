//! Unit-explicit observed methylation views for SRS-09 and SRS-10.
//!
//! These are checked declarations, not proof of measurement provenance or
//! scientific admission. Original values and reason bits remain borrowed.

use crate::{CellFlags, ContractError, DenseRef, ValueOrigin};

/// The numeric scale of a methylation plane; no implicit conversion is made.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MethylationScale {
    Beta,
    Log2MethylationOdds,
}

impl MethylationScale {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Beta => "beta",
            Self::Log2MethylationOdds => "log2_methylation_odds",
        }
    }
}

/// Rejection at the observed-value boundary, before any numerical consumer.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ObservationError {
    Contract(ContractError),
    NonObservedOrigin,
    NonObservedCell,
    InfiniteValue,
    MissingReason,
    UnmeasuredValue,
    ContradictoryMissingness,
    BetaOutsideUnitInterval,
}

/// Flags which hold a cell for analysis without erasing its observed value.
pub const ANALYSIS_HOLD_FLAGS: CellFlags = CellFlags::QC_HELD
    .union(CellFlags::SIGNAL_MISSING)
    .union(CellFlags::PROBE_ABSENT)
    .union(CellFlags::MAPPING_AMBIGUOUS)
    .union(CellFlags::SUSPECTED_STRUCTURAL_LOSS)
    .union(CellFlags::FAILED_MEASUREMENT);

/// An observed-only plane with exact named axes, units, and status alignment.
///
/// Declared correction/normalization may derive values from observations;
/// latent and imputed origins or cells are rejected. Finite held measurements
/// remain inspectable through `values`; `analysis_value` emits NaN for them.
#[derive(Debug)]
pub struct ObservedValuesRef<'a> {
    values: DenseRef<'a, f64>,
    flags: DenseRef<'a, CellFlags>,
    scale: MethylationScale,
    origin: ValueOrigin,
}

impl<'a> ObservedValuesRef<'a> {
    pub fn try_new(
        values: DenseRef<'a, f64>,
        flags: DenseRef<'a, CellFlags>,
        scale: MethylationScale,
        origin: ValueOrigin,
    ) -> Result<Self, ObservationError> {
        values
            .require_same_axes(&flags)
            .map_err(ObservationError::Contract)?;
        if matches!(origin, ValueOrigin::LatentPosterior | ValueOrigin::Imputed) {
            return Err(ObservationError::NonObservedOrigin);
        }
        let predicted = CellFlags::LATENT_POSTERIOR.union(CellFlags::IMPUTED_PREDICTION);
        // A failed channel/QC assessment can retain a finite source observation.
        // It is held for analysis, unlike a contradictory absent-signal claim.
        let missing = CellFlags::SIGNAL_MISSING.union(CellFlags::PROBE_ABSENT);
        for (&value, &flag) in values.as_slice().iter().zip(flags.as_slice()) {
            if flag.intersects(predicted) {
                return Err(ObservationError::NonObservedCell);
            }
            if value.is_infinite() {
                return Err(ObservationError::InfiniteValue);
            }
            if value.is_nan() {
                if !flag.intersects(ANALYSIS_HOLD_FLAGS) {
                    return Err(ObservationError::MissingReason);
                }
            } else {
                if !flag.contains(CellFlags::MEASURED) {
                    return Err(ObservationError::UnmeasuredValue);
                }
                if flag.intersects(missing) {
                    return Err(ObservationError::ContradictoryMissingness);
                }
                if scale == MethylationScale::Beta && !(0.0..=1.0).contains(&value) {
                    return Err(ObservationError::BetaOutsideUnitInterval);
                }
            }
        }
        Ok(Self {
            values,
            flags,
            scale,
            origin,
        })
    }

    pub fn values(&self) -> &DenseRef<'a, f64> {
        &self.values
    }

    pub fn flags(&self) -> &DenseRef<'a, CellFlags> {
        &self.flags
    }

    pub const fn scale(&self) -> MethylationScale {
        self.scale
    }

    pub const fn origin(&self) -> ValueOrigin {
        self.origin
    }

    /// A separate masked analysis view: no change to the original buffer.
    /// Out-of-bounds returns None; a held or missing cell returns Some(NaN).
    pub fn analysis_value(&self, row: usize, col: usize) -> Option<f64> {
        let value = *self.values.get(row, col)?;
        let flag = *self.flags.get(row, col)?;
        Some(if flag.intersects(ANALYSIS_HOLD_FLAGS) {
            f64::NAN
        } else {
            value
        })
    }
}
