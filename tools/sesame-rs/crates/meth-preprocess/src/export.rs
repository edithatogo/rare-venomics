//! Binary `.cg` / flag serialization and zero-copy `limma-rust` M-value
//! exchange views.
//!
//! Enforces little-endian IEEE 754 `.cg` layout, fail-closed `CellFlags` bit
//! validation, and named `AxesRef` alignment without altering assay data.

use crate::{PrepStage, PreprocessError, PreprocessedAssay};
use meth_types::{AxesRef, CellFlags, DenseRef, ValueOrigin};

/// Zero-copy M-value matrix and per-cell status view for `limma-rust` exchange.
#[derive(Debug)]
pub struct LimmaMValueExchange<'a> {
    pub matrix: DenseRef<'a, f64>,
    pub axes: AxesRef<'a>,
    pub flags: &'a [CellFlags],
    pub origin: ValueOrigin,
}

fn checked_expected_bytes(
    expected_len: usize,
    elem_bytes: usize,
    actual: usize,
) -> Result<(), PreprocessError> {
    match expected_len.checked_mul(elem_bytes) {
        Some(expected) if expected == actual => Ok(()),
        Some(expected) => Err(PreprocessError::InvalidExportBytes { expected, actual }),
        None => Err(PreprocessError::InvalidExportBytes {
            expected: usize::MAX,
            actual,
        }),
    }
}

/// Serialize `f64` values as contiguous little-endian IEEE 754 `f32` bytes (`.cg` f32).
pub fn serialize_cg_f32_le(values: &[f64]) -> Vec<u8> {
    let mut out = Vec::with_capacity(values.len() * 4);
    for &v in values {
        out.extend_from_slice(&(v as f32).to_le_bytes());
    }
    out
}

/// Deserialize little-endian IEEE 754 `f32` bytes into `Vec<f32>`, failing closed
/// on any byte-length mismatch.
pub fn deserialize_cg_f32_le(
    bytes: &[u8],
    expected_len: usize,
) -> Result<Vec<f32>, PreprocessError> {
    checked_expected_bytes(expected_len, 4, bytes.len())?;
    Ok(bytes
        .as_chunks::<4>()
        .0
        .iter()
        .map(|chunk| f32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]))
        .collect())
}

/// Serialize `f64` values as contiguous little-endian IEEE 754 `f64` bytes (`.cg` f64).
pub fn serialize_cg_f64_le(values: &[f64]) -> Vec<u8> {
    let mut out = Vec::with_capacity(values.len() * 8);
    for &v in values {
        out.extend_from_slice(&v.to_le_bytes());
    }
    out
}

/// Serialize [`CellFlags`] values as contiguous little-endian `u32` words.
pub fn serialize_flags_le(flags: &[CellFlags]) -> Vec<u8> {
    let mut out = Vec::with_capacity(flags.len() * 4);
    for &flag in flags {
        out.extend_from_slice(&flag.bits().to_le_bytes());
    }
    out
}

/// Deserialize little-endian IEEE 754 `f64` bytes into `Vec<f64>`, failing closed
/// on any byte-length mismatch.
pub fn deserialize_cg_f64_le(
    bytes: &[u8],
    expected_len: usize,
) -> Result<Vec<f64>, PreprocessError> {
    checked_expected_bytes(expected_len, 8, bytes.len())?;
    Ok(bytes
        .as_chunks::<8>()
        .0
        .iter()
        .map(|chunk| {
            f64::from_le_bytes([
                chunk[0], chunk[1], chunk[2], chunk[3], chunk[4], chunk[5], chunk[6], chunk[7],
            ])
        })
        .collect())
}

/// Deserialize little-endian `u32` status words into [`CellFlags`], failing
/// closed on byte-length mismatch or undefined flag bits.
pub fn deserialize_flags_le(
    bytes: &[u8],
    expected_len: usize,
) -> Result<Vec<CellFlags>, PreprocessError> {
    checked_expected_bytes(expected_len, 4, bytes.len())?;
    let mut out = Vec::with_capacity(expected_len);
    for chunk in bytes.as_chunks::<4>().0 {
        let bits = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
        let flag = CellFlags::try_from_bits(bits).map_err(PreprocessError::Contract)?;
        out.push(flag);
    }
    Ok(out)
}

impl PreprocessedAssay {
    /// Construct a zero-copy [`LimmaMValueExchange`] view over masked M-values
    /// (`self.m_values()`) and per-cell flags aligned to `sample_ids`.
    pub fn limma_m_value_exchange<'a>(
        &'a self,
        sample_ids: &'a [String],
    ) -> Result<LimmaMValueExchange<'a>, PreprocessError> {
        let axes =
            AxesRef::try_new(self.probe_ids(), sample_ids).map_err(PreprocessError::Contract)?;
        let matrix = DenseRef::try_new(self.m_values(), axes).map_err(PreprocessError::Contract)?;
        let origin = if self.stages_applied().iter().any(|stage| {
            matches!(
                stage,
                PrepStage::DyeBiasCorrection | PrepStage::BackgroundNoob
            )
        }) {
            ValueOrigin::Normalized
        } else {
            self.origin()
        };
        Ok(LimmaMValueExchange {
            matrix,
            axes,
            flags: self.flags(),
            origin,
        })
    }
}
