//! SRS-09 checked file exchange with the separate named-v1 limma process.
//!
//! Reuses the pinned producer's synthetic CSV interface, not a new inference
//! engine or a direct GPL link. See `examples/export_named.rs` and
//! `tests/common/matrix.rs` at limma-rust c08c53943a7acb9c6a1152df8d79e27cffe7199b.
//! Its actual numerical qualification remains the caller's independent gate.

use crate::{PrepStage, PreprocessedAssay};
use meth_types::{
    AxesRef, DenseRef, MethylationScale, ObservationError, ObservedValuesRef, ValueOrigin,
};
use std::io::{self, Write};

pub const NAMED_CONTRACT: &str = "limma-named-contrasts-v1";

impl PreprocessedAssay {
    /// Checked zero-copy M-value bridge from the existing QCDPB source planes.
    ///
    /// Borrow unmasked observations and unaltered status bits so a held finite
    /// value survives the status companion. Analysis values are masked only by
    /// `ObservedValuesRef::analysis_value`; no source buffer is overwritten.
    pub fn observed_m_value_view<'a>(
        &'a self,
        sample_ids: &'a [String; 1],
    ) -> Result<ObservedValuesRef<'a>, ObservationError> {
        let axes =
            AxesRef::try_new(self.probe_ids(), sample_ids).map_err(ObservationError::Contract)?;
        let values = DenseRef::try_new(self.unmasked_m_values(), axes)
            .map_err(ObservationError::Contract)?;
        let flags = DenseRef::try_new(self.flags(), axes).map_err(ObservationError::Contract)?;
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
        ObservedValuesRef::try_new(values, flags, MethylationScale::Log2MethylationOdds, origin)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExchangeError {
    WrongScale,
    SampleOrder,
    CoefficientOrder,
    NonfiniteDesign,
    NonfiniteContrast,
    WeightsUnsupported,
}

/// Checked unweighted named-v1 input. Rank and estimability belong to limma.
#[derive(Debug)]
pub struct NamedLimmaInput<'a> {
    observations: ObservedValuesRef<'a>,
    design: DenseRef<'a, f64>,
    contrasts: DenseRef<'a, f64>,
}

impl<'a> NamedLimmaInput<'a> {
    /// For design and contrasts, DenseRef's first axis is the CSV row axis.
    /// Require exact order; never align by position or silently ignore weights.
    pub fn try_new(
        observations: ObservedValuesRef<'a>,
        design: DenseRef<'a, f64>,
        contrasts: DenseRef<'a, f64>,
        weights: Option<DenseRef<'a, f64>>,
    ) -> Result<Self, ExchangeError> {
        if weights.is_some() {
            return Err(ExchangeError::WeightsUnsupported);
        }
        if observations.scale() != MethylationScale::Log2MethylationOdds {
            return Err(ExchangeError::WrongScale);
        }
        if observations.values().axes().assay_ids() != design.axes().feature_ids() {
            return Err(ExchangeError::SampleOrder);
        }
        if design.axes().assay_ids() != contrasts.axes().feature_ids() {
            return Err(ExchangeError::CoefficientOrder);
        }
        if design.as_slice().iter().any(|value| !value.is_finite()) {
            return Err(ExchangeError::NonfiniteDesign);
        }
        if contrasts.as_slice().iter().any(|value| !value.is_finite()) {
            return Err(ExchangeError::NonfiniteContrast);
        }
        Ok(Self {
            observations,
            design,
            contrasts,
        })
    }

    pub fn observations(&self) -> &ObservedValuesRef<'a> {
        &self.observations
    }

    /// Stream the complete feature universe in the producer's input_log2.csv
    /// format. Preserve f64 roundtrip text, row order, and explicit NA holds.
    pub fn write_values_csv(&self, writer: &mut impl Write) -> io::Result<()> {
        let axes = self.observations.values().axes();
        write_matrix(writer, axes.feature_ids(), axes.assay_ids(), |row, col| {
            self.observations.analysis_value(row, col).unwrap()
        })
    }

    pub fn write_design_csv(&self, writer: &mut impl Write) -> io::Result<()> {
        write_dense(writer, &self.design)
    }

    pub fn write_contrasts_csv(&self, writer: &mut impl Write) -> io::Result<()> {
        write_dense(writer, &self.contrasts)
    }

    /// This mandatory companion preserves reasons hidden by the CSV NA cell.
    /// The unchanged limma fixture reader ignores it; receiving must retain it.
    pub fn write_status_csv(&self, writer: &mut impl Write) -> io::Result<()> {
        let axes = self.observations.values().axes();
        let origin = match self.observations.origin() {
            ValueOrigin::ObservedRaw => "observed_raw",
            ValueOrigin::ObservedCorrected => "observed_corrected",
            ValueOrigin::Normalized => "normalized",
            ValueOrigin::LatentPosterior | ValueOrigin::Imputed => unreachable!(),
        };
        writeln!(
            writer,
            "feature_id,sample_id,source_value,flags,analysis_value,input_scale,origin"
        )?;
        for (col, sample) in axes.assay_ids().iter().enumerate() {
            for (row, feature) in axes.feature_ids().iter().enumerate() {
                write_id(writer, feature)?;
                writer.write_all(b",")?;
                write_id(writer, sample)?;
                writer.write_all(b",")?;
                write_number(writer, *self.observations.values().get(row, col).unwrap())?;
                write!(
                    writer,
                    ",{},",
                    self.observations.flags().get(row, col).unwrap().bits()
                )?;
                write_number(writer, self.observations.analysis_value(row, col).unwrap())?;
                writeln!(writer, ",log2_methylation_odds,{origin}")?;
            }
        }
        Ok(())
    }
}

fn write_id(writer: &mut impl Write, id: &str) -> io::Result<()> {
    writer.write_all(b"\"")?;
    for part in id.split_inclusive('"') {
        writer.write_all(part.as_bytes())?;
        if part.ends_with('"') {
            writer.write_all(b"\"")?;
        }
    }
    writer.write_all(b"\"")
}

fn write_number(writer: &mut impl Write, value: f64) -> io::Result<()> {
    if value.is_nan() {
        writer.write_all(b"NA")
    } else {
        write!(writer, "{value}")
    }
}

fn write_matrix(
    writer: &mut impl Write,
    rows: &[String],
    columns: &[String],
    value: impl Fn(usize, usize) -> f64,
) -> io::Result<()> {
    writer.write_all(b"row")?;
    for column in columns {
        writer.write_all(b",")?;
        write_id(writer, column)?;
    }
    writer.write_all(b"\n")?;
    for (row, id) in rows.iter().enumerate() {
        write_id(writer, id)?;
        for col in 0..columns.len() {
            writer.write_all(b",")?;
            write_number(writer, value(row, col))?;
        }
        writer.write_all(b"\n")?;
    }
    Ok(())
}

fn write_dense(writer: &mut impl Write, matrix: &DenseRef<'_, f64>) -> io::Result<()> {
    let axes = matrix.axes();
    write_matrix(writer, axes.feature_ids(), axes.assay_ids(), |row, col| {
        *matrix.get(row, col).unwrap()
    })
}
