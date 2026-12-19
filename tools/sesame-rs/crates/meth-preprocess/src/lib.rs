//! Bounded CPU-only SeSAMe.rs preprocessing stages: `Q` (`qualityMask`) and `C`
//! (`inferInfiniumIChannel`).
//!
//! Preserves raw four-channel observations (`MG`, `MR`, `UG`, `UR`), original
//! manifest channel identity and per-cell status flags without overwriting raw
//! inputs or inferring scientific admission.

#![forbid(unsafe_code)]

use meth_io::{ProbeChannel, RawAssaySignals, raw_beta};
use meth_types::{AxesRef, CellFlags, ContractError, DenseRef, ValueOrigin};
use std::collections::HashMap;

pub mod dpb;
pub mod exchange;
pub mod export;
pub mod mapping;
pub mod platform;
pub mod qc;
pub use dpb::{
    DpbReport, DyeBiasMethod, DyeBiasSummary, NoobSummary, PoobahSummary, QcdpbOptions,
    beta_to_m_value, corrected_beta,
};
pub use export::{
    LimmaMValueExchange, deserialize_cg_f32_le, deserialize_cg_f64_le, deserialize_flags_le,
    serialize_cg_f32_le, serialize_cg_f64_le, serialize_flags_le,
};
pub use platform::{
    ArrayPlatform, CollapseAuditSummary, ReplicateCollapseRule, collapse_replicates,
    parse_epicv2_prefix,
};
pub use qc::{
    SampleQcStats, bis_conversion_control, compute_sample_qc, compute_sample_qc_with_pre_mask,
    format_pval_f32, format_qc_sig10,
};

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum PreprocessError {
    MaskLengthMismatch { expected: usize, actual: usize },
    EmptyMaskTracks,
    BlankProbeId,
    ReplicateSumOverflow,
    InvalidPvalThreshold(f64),
    InvalidOffset(f64),
    EmptyOobPool,
    EmptyNormControls,
    DegenerateDyeSupport,
    DegenerateNoobScale,
    NoobFitDidNotConverge,
    BackgroundAxisMismatch,
    BackgroundAlreadyApplied,
    InvalidExportBytes { expected: usize, actual: usize },
    Contract(ContractError),
}

/// Combined audit report emitted by [`PreprocessedAssay::run_qcdpb`].
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct QcdpbPipelineReport {
    pub quality_mask: Option<QualityMaskSummary>,
    pub channel_inference: ChannelInferenceSummary,
    pub dye_bias: DyeBiasSummary,
    pub poobah: PoobahSummary,
    pub sample_qc: SampleQcStats,
    pub noob: NoobSummary,
}

/// Ordered preprocessing stage recorded in assay lineage.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PrepStage {
    QualityMask,
    InferInfiniumIChannel,
    DyeBiasCorrection,
    DetectionPoobah,
    BackgroundNoob,
}

/// Options matching published SeSAMe `inferInfiniumIChannel` defaults
/// (`switch_failed = false`, `mask_failed = false`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct ChannelInferenceOptions {
    pub switch_failed: bool,
    pub mask_failed: bool,
}

/// Audit summary emitted by Stage Q (`qualityMask`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct QualityMaskSummary {
    pub total_probes: usize,
    pub newly_masked: usize,
    pub total_masked: usize,
    pub unmatched_mask_ids: usize,
}

/// Audit summary emitted by Stage C (`inferInfiniumIChannel`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ChannelInferenceSummary {
    pub r_to_r: usize,
    pub g_to_g: usize,
    pub r_to_g: usize,
    pub g_to_r: usize,
    pub unresolved: usize,
    pub failed: usize,
    pub newly_masked: usize,
    pub oob_pool_len: usize,
    pub bg_max: Option<f64>,
}

/// Per-probe state retaining raw four-channel intensities alongside Q/C state.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PreprocessedProbe {
    pub manifest_channel: ProbeChannel,
    pub active_channel: Option<ProbeChannel>,
    pub mg: Option<u16>,
    pub mr: Option<u16>,
    pub ug: Option<u16>,
    pub ur: Option<u16>,
    pub quality_masked: bool,
    pub channel_failed: bool,
    pub channel_failed_masked: bool,
    pub masked: bool,
    pub flags: CellFlags,
}

impl PreprocessedProbe {
    /// Active in-band `(M, U)` intensities under `active_channel`.
    pub const fn in_band_signals(&self) -> (Option<u16>, Option<u16>) {
        match self.active_channel {
            Some(ProbeChannel::Green) => (self.mg, self.ug),
            Some(ProbeChannel::Red) => (self.mr, self.ur),
            Some(ProbeChannel::TypeII) => (self.ug, self.ur),
            None => (None, None),
        }
    }

    /// Active out-of-band `(M, U)` intensities under `active_channel`.
    pub const fn oob_signals(&self) -> (Option<u16>, Option<u16>) {
        match self.active_channel {
            Some(ProbeChannel::Green) => (self.mr, self.ur),
            Some(ProbeChannel::Red) => (self.mg, self.ug),
            Some(ProbeChannel::TypeII) | None => (None, None),
        }
    }

    /// Returns `true` when Stage C reassigned a Type-I probe to the opposite colour.
    pub const fn channel_switched(&self) -> bool {
        matches!(
            (self.manifest_channel, self.active_channel),
            (ProbeChannel::Green, Some(ProbeChannel::Red))
                | (ProbeChannel::Red, Some(ProbeChannel::Green))
        )
    }
}

/// Hyndman & Fan Type-7 quantile matching R's default `quantile(x, prob, na.rm = TRUE)`.
///
/// Non-finite values are ignored; returns `None` if `prob` is outside `[0.0, 1.0]`
/// or no finite values are present.
pub fn quantile_type7(values: &[f64], prob: f64) -> Option<f64> {
    if !prob.is_finite() || !(0.0..=1.0).contains(&prob) {
        return None;
    }
    let mut finite: Vec<f64> = values.iter().copied().filter(|v| v.is_finite()).collect();
    if finite.is_empty() {
        return None;
    }
    finite.sort_by(f64::total_cmp);
    let n = finite.len();
    let h = prob * ((n - 1) as f64);
    let lo = h.floor() as usize;
    let hi = h.ceil() as usize;
    let frac = h - (lo as f64);
    Some((1.0 - frac) * finite[lo] + frac * finite[hi])
}

/// Combine multiple positional boolean mask tracks by elementwise logical OR
/// (for example, the five recommended SeSAMe Q tracks).
pub fn union_mask_tracks(tracks: &[&[bool]]) -> Result<Vec<bool>, PreprocessError> {
    let Some(first) = tracks.first() else {
        return Err(PreprocessError::EmptyMaskTracks);
    };
    let expected = first.len();
    let mut combined = first.to_vec();
    for track in &tracks[1..] {
        if track.len() != expected {
            return Err(PreprocessError::MaskLengthMismatch {
                expected,
                actual: track.len(),
            });
        }
        for (dst, src) in combined.iter_mut().zip(track.iter()) {
            *dst |= *src;
        }
    }
    Ok(combined)
}

/// Owned preprocessing state derived from an immutable [`RawAssaySignals`].
///
/// Masked betas (`betas`) and unmasked betas (`unmasked_betas`) are maintained
/// separately alongside per-cell [`CellFlags`] so raw readings and audit states
/// remain inspectable after Q and C.
#[derive(Debug, Clone)]
pub struct PreprocessedAssay {
    probe_ids: Vec<String>,
    probes: Vec<PreprocessedProbe>,
    corr_mg: Vec<Option<f64>>,
    corr_mr: Vec<Option<f64>>,
    corr_ug: Vec<Option<f64>>,
    corr_ur: Vec<Option<f64>>,
    detection_pvals: Vec<f64>,
    poobah_masked: Vec<bool>,
    dye_bias_masked: Vec<bool>,
    background_excluded: Vec<bool>,
    negative_controls: Vec<bool>,
    background_selection_explicit: bool,
    betas: Vec<f64>,
    unmasked_betas: Vec<f64>,
    m_values: Vec<f64>,
    unmasked_m_values: Vec<f64>,
    flags: Vec<CellFlags>,
    stages_applied: Vec<PrepStage>,
}

impl PreprocessedAssay {
    /// Construct a preprocessing state from observed raw signals without
    /// modifying or overwriting the source [`RawAssaySignals`].
    pub fn from_raw(raw: &RawAssaySignals) -> Self {
        let count = raw.len();
        let mut probes = Vec::with_capacity(count);
        let mut unmasked_betas = Vec::with_capacity(count);
        let mut corr_mg = Vec::with_capacity(count);
        let mut corr_mr = Vec::with_capacity(count);
        let mut corr_ug = Vec::with_capacity(count);
        let mut corr_ur = Vec::with_capacity(count);
        let mut betas = Vec::with_capacity(count);
        let mut m_values = Vec::with_capacity(count);
        let mut unmasked_m_values = Vec::with_capacity(count);
        let mut flags = Vec::with_capacity(count);

        for row in raw.rows() {
            let (mg, mr, ug, ur) = match row.channel {
                ProbeChannel::Green => (row.m_signal, row.oob_m, row.u_signal, row.oob_u),
                ProbeChannel::Red => (row.oob_m, row.m_signal, row.oob_u, row.u_signal),
                ProbeChannel::TypeII => (None, None, row.m_signal, row.u_signal),
            };
            let probe = PreprocessedProbe {
                manifest_channel: row.channel,
                active_channel: Some(row.channel),
                mg,
                mr,
                ug,
                ur,
                quality_masked: false,
                channel_failed: false,
                channel_failed_masked: false,
                masked: false,
                flags: row.flags,
            };
            corr_mg.push(mg.map(f64::from));
            corr_mr.push(mr.map(f64::from));
            corr_ug.push(ug.map(f64::from));
            corr_ur.push(ur.map(f64::from));
            let (m_sig, u_sig) = probe.in_band_signals();
            let b = raw_beta(m_sig, u_sig);
            let mv = beta_to_m_value(m_sig.map(f64::from), u_sig.map(f64::from), 1.0);
            unmasked_betas.push(b);
            betas.push(b);
            unmasked_m_values.push(mv);
            m_values.push(mv);
            flags.push(row.flags);
            probes.push(probe);
        }

        Self {
            probe_ids: raw.probe_ids().to_vec(),
            probes,
            corr_mg,
            corr_mr,
            corr_ug,
            corr_ur,
            detection_pvals: vec![f64::NAN; count],
            poobah_masked: vec![false; count],
            dye_bias_masked: vec![false; count],
            background_excluded: vec![false; count],
            negative_controls: raw
                .probe_ids()
                .iter()
                .map(|id| id.to_ascii_lowercase().contains("negative"))
                .collect(),
            background_selection_explicit: false,
            betas,
            unmasked_betas,
            m_values,
            unmasked_m_values,
            flags,
            stages_applied: Vec::new(),
        }
    }

    pub const fn origin(&self) -> ValueOrigin {
        ValueOrigin::ObservedCorrected
    }

    pub fn len(&self) -> usize {
        self.probes.len()
    }

    pub fn is_empty(&self) -> bool {
        self.probes.is_empty()
    }

    pub fn probe_ids(&self) -> &[String] {
        &self.probe_ids
    }

    pub fn probes(&self) -> &[PreprocessedProbe] {
        &self.probes
    }

    pub fn betas(&self) -> &[f64] {
        &self.betas
    }

    pub fn unmasked_betas(&self) -> &[f64] {
        &self.unmasked_betas
    }

    pub fn flags(&self) -> &[CellFlags] {
        &self.flags
    }

    pub fn stages_applied(&self) -> &[PrepStage] {
        &self.stages_applied
    }

    pub fn axes<'a>(&'a self, assay_ids: &'a [String; 1]) -> Result<AxesRef<'a>, PreprocessError> {
        AxesRef::try_new(&self.probe_ids, assay_ids).map_err(PreprocessError::Contract)
    }

    /// Borrow masked betas (`NaN` for masked or missing-signal probes) as a
    /// zero-copy [`DenseRef`].
    pub fn beta_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.betas, axes).map_err(PreprocessError::Contract)
    }

    /// Borrow unmasked betas under the active channel as a zero-copy [`DenseRef`].
    pub fn unmasked_beta_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.unmasked_betas, axes).map_err(PreprocessError::Contract)
    }

    /// Borrow per-cell status flags as a zero-copy [`DenseRef`].
    pub fn flag_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, CellFlags>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.flags, axes).map_err(PreprocessError::Contract)
    }

    /// Stage Q (`qualityMask`): monotonically apply a positional boolean mask
    /// aligned to the complete probe universe.
    pub fn apply_quality_mask(
        &mut self,
        qmask: &[bool],
    ) -> Result<QualityMaskSummary, PreprocessError> {
        if qmask.len() != self.probes.len() {
            return Err(PreprocessError::MaskLengthMismatch {
                expected: self.probes.len(),
                actual: qmask.len(),
            });
        }
        let mut newly_masked = 0usize;
        let mut total_masked = 0usize;
        for (idx, &mask_probe) in qmask.iter().enumerate() {
            let probe = &mut self.probes[idx];
            if mask_probe {
                probe.quality_masked = true;
                if !probe.masked {
                    probe.masked = true;
                    newly_masked += 1;
                }
                probe.flags = probe.flags.union(CellFlags::QC_HELD);
                self.flags[idx] = probe.flags;
                self.betas[idx] = f64::NAN;
                self.m_values[idx] = f64::NAN;
            }
            if probe.masked {
                total_masked += 1;
            }
        }
        self.stages_applied.push(PrepStage::QualityMask);
        Ok(QualityMaskSummary {
            total_probes: self.probes.len(),
            newly_masked,
            total_masked,
            unmatched_mask_ids: 0,
        })
    }

    /// Stage Q (`qualityMask`): monotonically mask probes named by `Probe_ID`.
    ///
    /// Rejects blank identifiers and reports any mask IDs absent from the assay.
    pub fn apply_quality_mask_by_ids<S: AsRef<str>>(
        &mut self,
        masked_probe_ids: &[S],
    ) -> Result<QualityMaskSummary, PreprocessError> {
        for id in masked_probe_ids {
            if id.as_ref().trim().is_empty() {
                return Err(PreprocessError::BlankProbeId);
            }
        }
        let index: HashMap<&str, usize> = self
            .probe_ids
            .iter()
            .enumerate()
            .map(|(i, id)| (id.as_str(), i))
            .collect();
        let mut qmask = vec![false; self.probes.len()];
        let mut unmatched_mask_ids = 0usize;
        for id in masked_probe_ids {
            if let Some(&pos) = index.get(id.as_ref()) {
                qmask[pos] = true;
            } else {
                unmatched_mask_ids += 1;
            }
        }
        let mut summary = self.apply_quality_mask(&qmask)?;
        summary.unmatched_mask_ids = unmatched_mask_ids;
        Ok(summary)
    }

    /// Stage C (`inferInfiniumIChannel`): infer Type-I colour channel from
    /// paired Green/Red intensities against the 95th percentile of pooled
    /// out-of-band signal under the provisional assignment.
    ///
    /// Exact ties (`max(MR, UR) == max(MG, UG)`) resolve to `Green`, matching
    /// published SeSAMe `ifelse(red_max > grn_max, "R", "G")`.
    pub fn infer_infinium_i_channel(
        &mut self,
        options: ChannelInferenceOptions,
    ) -> ChannelInferenceSummary {
        let inf1_indices: Vec<usize> = self
            .probes
            .iter()
            .enumerate()
            .filter_map(|(idx, probe)| {
                matches!(
                    probe.active_channel,
                    Some(ProbeChannel::Green | ProbeChannel::Red)
                )
                .then_some(idx)
            })
            .collect();

        let mut provisional: Vec<Option<ProbeChannel>> = Vec::with_capacity(inf1_indices.len());
        let mut sig_maxes: Vec<Option<u16>> = Vec::with_capacity(inf1_indices.len());
        let mut oob_pool: Vec<f64> = Vec::with_capacity(inf1_indices.len() * 2);

        for &idx in &inf1_indices {
            let probe = self.probes[idx];
            let (sig_max, prov) = match (probe.mg, probe.ug, probe.mr, probe.ur) {
                (Some(mg), Some(ug), Some(mr), Some(ur)) => {
                    let red_max = mr.max(ur);
                    let grn_max = mg.max(ug);
                    if red_max > grn_max {
                        oob_pool.push(f64::from(mg));
                        oob_pool.push(f64::from(ug));
                        (Some(red_max), Some(ProbeChannel::Red))
                    } else {
                        oob_pool.push(f64::from(mr));
                        oob_pool.push(f64::from(ur));
                        (Some(grn_max), Some(ProbeChannel::Green))
                    }
                }
                _ => (None, None),
            };
            sig_maxes.push(sig_max);
            provisional.push(prov);
        }

        let bg_max = quantile_type7(&oob_pool, 0.95);
        let mut r_to_r = 0usize;
        let mut g_to_g = 0usize;
        let mut r_to_g = 0usize;
        let mut g_to_r = 0usize;
        let mut unresolved = 0usize;
        let mut failed = 0usize;
        let mut newly_masked = 0usize;

        for (pos, &idx) in inf1_indices.iter().enumerate() {
            let probe = &mut self.probes[idx];
            let old_channel = probe.active_channel;
            let is_failed = match (sig_maxes[pos], bg_max) {
                (Some(sig), Some(bg)) => f64::from(sig) < bg,
                _ => true,
            };
            probe.channel_failed = is_failed;
            if is_failed {
                failed += 1;
                probe.flags = probe.flags.union(CellFlags::FAILED_MEASUREMENT);
            }
            let next_channel = if is_failed && !options.switch_failed {
                old_channel
            } else {
                provisional[pos]
            };
            if is_failed && options.mask_failed {
                probe.channel_failed_masked = true;
                if !probe.masked {
                    probe.masked = true;
                    newly_masked += 1;
                }
                probe.flags = probe.flags.union(CellFlags::QC_HELD);
            }
            probe.active_channel = next_channel;
            self.flags[idx] = probe.flags;

            let (m_sig, u_sig) = probe.in_band_signals();
            let unmasked = raw_beta(m_sig, u_sig);
            let unmasked_m = beta_to_m_value(m_sig.map(f64::from), u_sig.map(f64::from), 1.0);
            self.unmasked_betas[idx] = unmasked;
            self.betas[idx] = if probe.masked { f64::NAN } else { unmasked };
            self.unmasked_m_values[idx] = unmasked_m;
            self.m_values[idx] = if probe.masked { f64::NAN } else { unmasked_m };

            match (old_channel, next_channel) {
                (Some(ProbeChannel::Red), Some(ProbeChannel::Red)) => r_to_r += 1,
                (Some(ProbeChannel::Green), Some(ProbeChannel::Green)) => g_to_g += 1,
                (Some(ProbeChannel::Red), Some(ProbeChannel::Green)) => r_to_g += 1,
                (Some(ProbeChannel::Green), Some(ProbeChannel::Red)) => g_to_r += 1,
                _ => unresolved += 1,
            }
        }

        self.stages_applied.push(PrepStage::InferInfiniumIChannel);
        ChannelInferenceSummary {
            r_to_r,
            g_to_g,
            r_to_g,
            g_to_r,
            unresolved,
            failed,
            newly_masked,
            oob_pool_len: oob_pool.len(),
            bg_max,
        }
    }

    pub(crate) fn clone_for_dbp(&self, pre_detection_masked: &[bool]) -> Self {
        let mut copy = self.clone();
        for (idx, probe) in copy.probes.iter_mut().enumerate() {
            probe.masked = pre_detection_masked[idx];
            copy.corr_mg[idx] = probe.mg.map(f64::from);
            copy.corr_mr[idx] = probe.mr.map(f64::from);
            copy.corr_ug[idx] = probe.ug.map(f64::from);
            copy.corr_ur[idx] = probe.ur.map(f64::from);
            copy.poobah_masked[idx] = false;
            copy.detection_pvals[idx] = f64::NAN;
        }
        copy.refresh_derived_views();
        copy
    }

    /// Execute the complete bounded `Q (optional) -> C -> D -> P -> QC -> B`
    /// preprocessing pipeline. An error leaves the assay unchanged for retry.
    /// One working copy is held alongside the original and, during QC, the
    /// independent `D -> B -> P` copy used for beta metrics.
    pub fn run_qcdpb(
        &mut self,
        mask_tracks: &[&[&str]],
        channel_opts: ChannelInferenceOptions,
        dpb_opts: QcdpbOptions,
    ) -> Result<QcdpbPipelineReport, PreprocessError> {
        let mut candidate = self.clone();
        let report = candidate.apply_qcdpb(mask_tracks, channel_opts, dpb_opts)?;
        *self = candidate;
        Ok(report)
    }

    fn apply_qcdpb(
        &mut self,
        mask_tracks: &[&[&str]],
        channel_opts: ChannelInferenceOptions,
        dpb_opts: QcdpbOptions,
    ) -> Result<QcdpbPipelineReport, PreprocessError> {
        let quality_mask = if mask_tracks.is_empty() {
            None
        } else {
            let combined_ids: Vec<&str> =
                mask_tracks.iter().flat_map(|t| t.iter().copied()).collect();
            Some(self.apply_quality_mask_by_ids(&combined_ids)?)
        };
        let channel_inference = self.infer_infinium_i_channel(channel_opts);
        let dye_bias = match dpb_opts.dye_bias {
            DyeBiasMethod::Linear => self.dye_bias_corr_linear()?,
            DyeBiasMethod::Nonlinear => self.dye_bias_corr_nonlinear()?,
        };
        let pre_p_masked: Vec<bool> = self.probes.iter().map(|p| p.masked).collect();
        let poobah = self.detection_poobah(dpb_opts.pval_threshold)?;
        let sample_qc =
            compute_sample_qc_with_pre_mask(self, dpb_opts.pval_threshold, Some(&pre_p_masked))?;
        let noob = self.background_noob(dpb_opts.noob_offset)?;
        Ok(QcdpbPipelineReport {
            quality_mask,
            channel_inference,
            dye_bias,
            poobah,
            sample_qc,
            noob,
        })
    }
}
