// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 Rare-Venomics contributors.
// MethylAid-derived HM450 array boundary; see NOTICE.md.

//! Optional bounded IDAT-to-native-QC adapter, with exact named axes.
//!
//! The caller supplies the authenticated complete minfi manifest and controls.
//! Shape or control cardinality alone cannot establish platform, channel,
//! specimen identity, independent samples, or scientific admission.

use crate::detection::{
    DetectionDesign, DetectionError, DetectionSignal, MAX_DETECTION_LOCI, MAX_NEGATIVE_CONTROLS,
    NativeDetection, detect_native,
};
use crate::{Hm450SummaryInput, QcError, QcSummary, summarize_hm450};
use meth_io::{Idat, ProbeChannel, ProbeManifest, SignalError, extract_raw_signals};
use meth_types::{AxesRef, ContractError, DenseRef};
use std::collections::HashMap;
use std::error::Error;
use std::fmt::{Display, Formatter};

pub const MAX_BATCH_ASSAYS: usize = 16;
pub const MAX_BATCH_CELLS: usize = 8_000_000;

/// Channel role selected by MethylAid's native Type/ExtendedType rules.
///
/// This is not the control annotation's `Color` field. The native numerical
/// method does not use that field to choose red or green intensities.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlChannel {
    Green,
    Red,
    Both,
    Unspecified,
}

/// Native control identity with an explicitly declared method channel role.
///
/// Preserve original annotation colours in source provenance; do not copy them
/// into `channel`. Selected roles are checked against native subtype rules.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ControlSpec {
    pub address: u32,
    pub kind: String,
    pub extended_type: String,
    pub channel: ControlChannel,
}

/// Selected raw control values in the summary-v1 named order.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hm450Controls {
    pub np_green_c_g: [f64; 2],
    pub np_red_a_t: [f64; 2],
    pub bisulfite_green_c1_c2_c3: [f64; 3],
    pub bisulfite_red_c4_c5_c6: [f64; 3],
    pub hybridization_green_high_low: [f64; 2],
}

/// Structural or missing required-input errors never become a quality pass.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArrayError {
    ResourceLimit,
    ControlIdentity,
    ControlSelection,
    ControlChannel,
    MissingNegativeControls,
    IncompleteProbeMapping { index: usize },
    MissingProbeAddress { index: usize },
    MissingControlAddress { index: usize },
    MissingSelectedControl { index: usize },
    MissingMuMedian,
    PairBarcodeMismatch,
    PairShape,
    Axes(ContractError),
    Signals(SignalError),
    Detection(DetectionError),
    Summary(QcError),
}

impl Display for ArrayError {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ResourceLimit => f.write_str("HM450 array resource limit exceeded"),
            Self::ControlIdentity => f.write_str("blank, zero or duplicate control identity"),
            Self::ControlSelection => f.write_str("native control selection is not one-to-one"),
            Self::ControlChannel => f.write_str("selected method control channel disagrees"),
            Self::MissingNegativeControls => f.write_str("native negative controls are absent"),
            Self::IncompleteProbeMapping { index } => {
                write!(f, "probe {index} has an incomplete native address mapping")
            }
            Self::MissingProbeAddress { index } => {
                write!(f, "probe {index} has an address absent from the IDAT pair")
            }
            Self::MissingControlAddress { index } => {
                write!(
                    f,
                    "control {index} has an address absent from the IDAT pair"
                )
            }
            Self::MissingSelectedControl { index } => {
                write!(f, "selected control {index} has zero intensity")
            }
            Self::MissingMuMedian => f.write_str("native M/U median is missing"),
            Self::PairBarcodeMismatch => f.write_str("paired IDAT barcode metadata disagrees"),
            Self::PairShape => f.write_str("assay and IDAT-pair counts differ"),
            Self::Axes(error) => write!(f, "invalid named array axes: {error:?}"),
            Self::Signals(error) => write!(f, "invalid native signal join: {error:?}"),
            Self::Detection(error) => Display::fmt(error, f),
            Self::Summary(error) => Display::fmt(error, f),
        }
    }
}

impl Error for ArrayError {}

/// A complete ordered probe axis and validated native control selection.
///
/// This is a transport contract, not a substitute for the external manifest
/// content hash and HM450 provenance qualification.
#[derive(Clone, Debug)]
pub struct Hm450ArrayLayout {
    manifest: ProbeManifest,
    controls: Vec<ControlSpec>,
    control_index: HashMap<u32, usize>,
    selected: [usize; 12],
    negative: Vec<usize>,
}

impl Hm450ArrayLayout {
    pub fn try_new(
        manifest: ProbeManifest,
        controls: Vec<ControlSpec>,
    ) -> Result<Self, ArrayError> {
        if manifest.len() > MAX_DETECTION_LOCI || controls.len() > MAX_NEGATIVE_CONTROLS {
            return Err(ArrayError::ResourceLimit);
        }
        for (index, probe) in manifest.probes().iter().enumerate() {
            if probe.u_address.is_none()
                || (probe.channel != ProbeChannel::TypeII && probe.m_address.is_none())
            {
                return Err(ArrayError::IncompleteProbeMapping { index });
            }
        }
        let mut control_index = HashMap::with_capacity(controls.len());
        let mut selected = [None; 12];
        let mut negative = Vec::new();
        for (index, control) in controls.iter().enumerate() {
            if control.address == 0
                || control.kind.trim().is_empty()
                || control_index.insert(control.address, index).is_some()
            {
                return Err(ArrayError::ControlIdentity);
            }
            if control.kind == "NEGATIVE" {
                negative.push(index);
            }
            let mut slots = Vec::new();
            match control.kind.as_str() {
                "NON-POLYMORPHIC" => {
                    let slot = match control.extended_type.as_str() {
                        "NP (C)" => Some(0),
                        "NP (G)" => Some(1),
                        "NP (A)" => Some(2),
                        "NP (T)" => Some(3),
                        _ => None,
                    };
                    slots.extend(slot);
                }
                "BISULFITE CONVERSION I" => {
                    for (offset, token) in ["C1", "C2", "C3", "C4", "C5", "C6"].iter().enumerate() {
                        if control.extended_type.contains(token) {
                            slots.push(offset + 4);
                        }
                    }
                }
                "HYBRIDIZATION" => {
                    if control.extended_type.contains("High") {
                        slots.push(10);
                    }
                    if control.extended_type.contains("Low") {
                        slots.push(11);
                    }
                }
                _ => {}
            }
            if slots.len() > 1 {
                return Err(ArrayError::ControlSelection);
            }
            if let Some(&slot) = slots.first() {
                if selected[slot].replace(index).is_some() {
                    return Err(ArrayError::ControlSelection);
                }
                let expected = if matches!(slot, 2..=3 | 7..=9) {
                    ControlChannel::Red
                } else {
                    ControlChannel::Green
                };
                if control.channel != expected {
                    return Err(ArrayError::ControlChannel);
                }
            }
        }
        if selected.iter().any(Option::is_none) {
            return Err(ArrayError::ControlSelection);
        }
        if negative.is_empty() {
            return Err(ArrayError::MissingNegativeControls);
        }
        Ok(Self {
            manifest,
            controls,
            control_index,
            selected: selected.map(|value| value.expect("validated complete selection")),
            negative,
        })
    }

    pub fn manifest(&self) -> &ProbeManifest {
        &self.manifest
    }

    pub fn controls(&self) -> &[ControlSpec] {
        &self.controls
    }
}

/// Full observed signal family and native summaries for one ordered assay.
#[derive(Clone, Debug)]
pub struct Hm450ArrayResult {
    signals: Vec<DetectionSignal>,
    detection: NativeDetection,
    mu_medians: [f64; 2],
    controls: Hm450Controls,
    summary: QcSummary,
}

impl Hm450ArrayResult {
    pub fn signals(&self) -> &[DetectionSignal] {
        &self.signals
    }

    pub fn detection(&self) -> &NativeDetection {
        &self.detection
    }

    pub fn mu_medians(&self) -> [f64; 2] {
        self.mu_medians
    }

    pub fn controls(&self) -> Hm450Controls {
        self.controls
    }

    pub fn summary(&self) -> QcSummary {
        self.summary
    }
}

fn positive_median(values: impl Iterator<Item = Option<u16>>) -> Result<f64, ArrayError> {
    let mut values: Vec<u16> = values.flatten().filter(|&value| value != 0).collect();
    if values.is_empty() {
        return Err(ArrayError::MissingMuMedian);
    }
    values.sort_unstable();
    let middle = values.len() / 2;
    Ok(if values.len().is_multiple_of(2) {
        f64::from(u32::from(values[middle - 1]) + u32::from(values[middle])) / 2.0
    } else {
        f64::from(values[middle])
    })
}

fn control_intensities(idat: &Idat<'_>, layout: &Hm450ArrayLayout) -> Vec<Option<u16>> {
    let mut values = vec![None; layout.controls.len()];
    for row in idat.rows() {
        if let Some(&index) = layout.control_index.get(&row.address) {
            values[index] = Some(row.mean);
        }
    }
    values
}

/// Apply native zero replacement, detection, M/U medians and scalar summaries.
///
/// IDAT addresses and optional barcode metadata must agree across channels.
/// Required manifest/control addresses must exist; recorded zero means missing,
/// while an absent required address is a malformed-input error. Bead counts do
/// not mask this native method. No cross-assay normalization is introduced.
pub fn receive_hm450(
    green: &Idat<'_>,
    red: &Idat<'_>,
    layout: &Hm450ArrayLayout,
) -> Result<Hm450ArrayResult, ArrayError> {
    if green.barcode() != red.barcode() {
        return Err(ArrayError::PairBarcodeMismatch);
    }
    let raw = extract_raw_signals(green, red, &layout.manifest, 0).map_err(ArrayError::Signals)?;
    let signals: Vec<DetectionSignal> = raw
        .rows()
        .iter()
        .enumerate()
        .map(|(index, row)| {
            if row.m_signal.is_none() || row.u_signal.is_none() {
                return Err(ArrayError::MissingProbeAddress { index });
            }
            Ok(DetectionSignal {
                design: match row.channel {
                    ProbeChannel::Red => DetectionDesign::TypeIRed,
                    ProbeChannel::Green => DetectionDesign::TypeIGreen,
                    ProbeChannel::TypeII => DetectionDesign::TypeII,
                },
                methylated: row.m_signal,
                unmethylated: row.u_signal,
            })
        })
        .collect::<Result<_, _>>()?;
    drop(raw);
    let green_controls = control_intensities(green, layout);
    let red_controls = control_intensities(red, layout);
    // Native summarizeControls intersects unused annotation with observations.
    // Detection negatives and the selected 12 summary controls are required.
    for &index in layout.negative.iter().chain(layout.selected.iter()) {
        if green_controls[index].is_none() || red_controls[index].is_none() {
            return Err(ArrayError::MissingControlAddress { index });
        }
    }
    let negative_green: Vec<_> = layout
        .negative
        .iter()
        .map(|&index| green_controls[index])
        .collect();
    let negative_red: Vec<_> = layout
        .negative
        .iter()
        .map(|&index| red_controls[index])
        .collect();
    let detection =
        detect_native(&signals, &negative_green, &negative_red).map_err(ArrayError::Detection)?;
    let mu_medians = [
        positive_median(signals.iter().map(|row| row.methylated))?,
        positive_median(signals.iter().map(|row| row.unmethylated))?,
    ];
    let mut selected = [0.0; 12];
    for (slot, &index) in layout.selected.iter().enumerate() {
        let value = if matches!(slot, 2..=3 | 7..=9) {
            red_controls[index]
        } else {
            green_controls[index]
        }
        .ok_or(ArrayError::MissingControlAddress { index })?;
        if value == 0 {
            return Err(ArrayError::MissingSelectedControl { index });
        }
        selected[slot] = f64::from(value);
    }
    let controls = Hm450Controls {
        np_green_c_g: [selected[0], selected[1]],
        np_red_a_t: [selected[2], selected[3]],
        bisulfite_green_c1_c2_c3: [selected[4], selected[5], selected[6]],
        bisulfite_red_c4_c5_c6: [selected[7], selected[8], selected[9]],
        hybridization_green_high_low: [selected[10], selected[11]],
    };
    let input = Hm450SummaryInput {
        methylated_unmethylated_medians: mu_medians,
        np_green_c_g: controls.np_green_c_g,
        np_red_a_t: controls.np_red_a_t,
        bisulfite_green_c1_c2_c3: controls.bisulfite_green_c1_c2_c3,
        bisulfite_red_c4_c5_c6: controls.bisulfite_red_c4_c5_c6,
        hybridization_green_high_low: controls.hybridization_green_high_low,
        detection_probabilities: detection.probabilities(),
    };
    let summary = summarize_hm450(&input).map_err(ArrayError::Summary)?;
    Ok(Hm450ArrayResult {
        signals,
        detection,
        mu_medians,
        controls,
        summary,
    })
}

/// Ordered batch with exact feature and assay axes and complete per-assay output.
#[derive(Clone, Debug)]
pub struct Hm450Batch {
    probe_ids: Vec<String>,
    assay_ids: Vec<String>,
    assays: Vec<Hm450ArrayResult>,
}

impl Hm450Batch {
    pub fn probe_ids(&self) -> &[String] {
        &self.probe_ids
    }

    pub fn assay_ids(&self) -> &[String] {
        &self.assay_ids
    }

    pub fn assays(&self) -> &[Hm450ArrayResult] {
        &self.assays
    }

    pub fn probabilities_column_major(&self) -> Result<Vec<Option<f64>>, ArrayError> {
        let values: Vec<_> = self
            .assays
            .iter()
            .flat_map(|assay| assay.detection.probabilities().iter().copied())
            .collect();
        let axes = AxesRef::try_new(&self.probe_ids, &self.assay_ids).map_err(ArrayError::Axes)?;
        DenseRef::try_new(&values, axes).map_err(ArrayError::Axes)?;
        Ok(values)
    }
}

/// Receive an atomic bounded batch, preserving both supplied axis orders.
///
/// Duplicate/blank assay identifiers, unequal pair counts, mismatched paired
/// addresses/barcodes, missing required input and bounds failures reject the
/// batch. No partial scientific result is returned. Identical technical input
/// under distinct names remains technical replication, not independent people.
pub fn receive_hm450_batch(
    layout: &Hm450ArrayLayout,
    assay_ids: &[String],
    pairs: &[(&Idat<'_>, &Idat<'_>)],
) -> Result<Hm450Batch, ArrayError> {
    if assay_ids.len() != pairs.len() {
        return Err(ArrayError::PairShape);
    }
    if pairs.len() > MAX_BATCH_ASSAYS
        || layout
            .manifest
            .len()
            .checked_mul(pairs.len())
            .is_none_or(|cells| cells > MAX_BATCH_CELLS)
    {
        return Err(ArrayError::ResourceLimit);
    }
    AxesRef::try_new(layout.manifest.probe_ids(), assay_ids).map_err(ArrayError::Axes)?;
    let assays = pairs
        .iter()
        .map(|(green, red)| receive_hm450(green, red, layout))
        .collect::<Result<Vec<_>, _>>()?;
    Ok(Hm450Batch {
        probe_ids: layout.manifest.probe_ids().to_vec(),
        assay_ids: assay_ids.to_vec(),
        assays,
    })
}
