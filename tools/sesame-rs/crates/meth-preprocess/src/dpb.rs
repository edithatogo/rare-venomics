//! Bounded CPU-only SeSAMe.rs `D`, `P`, and `B` preprocessing stages plus
//! derived beta and M-value views.
//!
//! Preserves raw four-channel observations (`mg`, `mr`, `ug`, `ur`) and
//! per-stage masks without overwriting source measurements.
//!
//! Reference method adaptations: SeSAMe 1.31.12, MIT, Wanding Zhou (2024).
//! See NOTICE and tests/fixtures/dpb-reference-contract.json for provenance.

use crate::{PreprocessError, PreprocessedAssay};
use meth_io::ProbeChannel;
use meth_types::{CellFlags, DenseRef};
use std::f64::consts::FRAC_2_SQRT_PI;
use std::f64::consts::SQRT_2;

/// Dye-bias correction mode for Stage D.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum DyeBiasMethod {
    Linear,
    #[default]
    Nonlinear,
}

/// Audit summary emitted by Stage D (`dyeBiasL` / `dyeBiasNL`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct DyeBiasSummary {
    pub method: DyeBiasMethod,
    pub green_count: usize,
    pub red_count: usize,
    pub green_median: f64,
    pub red_median: f64,
    pub scale_factor: f64,
    pub probes_scaled: usize,
    /// Green Type-I probes held by the nonlinear RG-distortion guard.
    pub green_failed_masked: usize,
}

/// Audit summary emitted by Stage P (`pOOBAH` empirical OOB detection).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PoobahSummary {
    pub pval_threshold: f64,
    pub green_oob_len: usize,
    pub red_oob_len: usize,
    /// Pool sizes before the per-channel sparse empirical prior.
    pub green_background_len: usize,
    pub red_background_len: usize,
    pub green_used_prior: bool,
    pub red_used_prior: bool,
    pub newly_masked: usize,
    pub total_masked: usize,
    pub missing_signal_masked: usize,
}

/// Audit summary emitted by Stage B (`noob` OOB background subtraction).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct NoobSummary {
    pub offset: f64,
    /// No fitted parameters exist when sparse background skips correction.
    pub green_mu: Option<f64>,
    pub green_sigma: Option<f64>,
    pub green_alpha: Option<f64>,
    pub red_mu: Option<f64>,
    pub red_sigma: Option<f64>,
    pub red_alpha: Option<f64>,
    pub skipped_sparse_background: bool,
    pub probes_corrected: usize,
}

/// Combined options for running `D -> P -> B` in sequence.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct QcdpbOptions {
    pub dye_bias: DyeBiasMethod,
    pub pval_threshold: f64,
    pub noob_offset: f64,
}

impl Default for QcdpbOptions {
    fn default() -> Self {
        Self {
            dye_bias: DyeBiasMethod::Nonlinear,
            pval_threshold: 0.05,
            noob_offset: 15.0,
        }
    }
}

/// Combined audit report emitted by [`PreprocessedAssay::run_dpb`].
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct DpbReport {
    pub dye_bias: DyeBiasSummary,
    pub poobah: PoobahSummary,
    pub noob: NoobSummary,
}

/// Compute derived beta from corrected `(M, U)` intensities with optional offset.
///
/// Returns `f64::NAN` if either channel is absent, non-finite, negative, or if the
/// shifted denominator is non-positive.
pub fn corrected_beta(m_sig: Option<f64>, u_sig: Option<f64>, offset: f64) -> f64 {
    let (Some(m), Some(u)) = (m_sig, u_sig) else {
        return f64::NAN;
    };
    if !m.is_finite() || !u.is_finite() || !offset.is_finite() || m < 0.0 || u < 0.0 || offset < 0.0
    {
        return f64::NAN;
    }
    let denom = m + u + offset;
    if denom <= 0.0 {
        return f64::NAN;
    }
    m / denom
}

/// Compute derived log2 methylation M-value from corrected `(M, U)` intensities.
///
/// Uses `log2((M + offset) / (U + offset))` with strictly positive `offset` (or
/// positive `M` and `U` when `offset == 0.0`). Returns `f64::NAN` otherwise.
pub fn beta_to_m_value(m_sig: Option<f64>, u_sig: Option<f64>, offset: f64) -> f64 {
    let (Some(m), Some(u)) = (m_sig, u_sig) else {
        return f64::NAN;
    };
    if !m.is_finite() || !u.is_finite() || !offset.is_finite() || m < 0.0 || u < 0.0 || offset < 0.0
    {
        return f64::NAN;
    }
    let num = m + offset;
    let den = u + offset;
    if num <= 0.0 || den <= 0.0 {
        return f64::NAN;
    }
    (num / den).log2()
}

fn erf_series(x: f64) -> f64 {
    // Convergent same-sign series for |x| <= 3/sqrt(2):
    // erf(x) = (2 / sqrt(pi)) * exp(-x^2) * sum_{k>=0} (2^k * x^(2k+1)) / (2k+1)!!
    let mut term = x;
    let mut total = x;
    let x2 = 2.0 * x * x;
    for k in 1..64 {
        term *= x2 / ((2 * k + 1) as f64);
        total += term;
        if term.abs() <= total.abs() * f64::EPSILON {
            break;
        }
    }
    FRAC_2_SQRT_PI * (-x * x).exp() * total
}

fn laplace_mills_excess(u: f64) -> f64 {
    // For u = -z > 0, computes phi(z)/Phi(z) + z = 1 / (u + 2 / (u + 3 / ...))
    // without subtraction or catastrophic cancellation.
    let mut val = 0.0;
    for k in (2..=64).rev() {
        val = (k as f64) / (u + val);
    }
    1.0 / (u + val)
}

fn z_plus_mills(z: f64) -> f64 {
    if z < -3.0 {
        laplace_mills_excess(-z)
    } else if z > 3.0 {
        let phi = (-0.5 * z * z).exp() * (0.5 * FRAC_2_SQRT_PI / SQRT_2);
        let big_phi = 1.0 - phi / (z + laplace_mills_excess(z));
        z + phi / big_phi
    } else {
        let phi = (-0.5 * z * z).exp() * (0.5 * FRAC_2_SQRT_PI / SQRT_2);
        let big_phi = 0.5 * (1.0 + erf_series(z / SQRT_2));
        z + phi / big_phi
    }
}

fn normexp_correct(x: f64, mu: f64, sigma: f64, alpha: f64, offset: f64) -> f64 {
    let sf = x - mu - (sigma * sigma) / alpha;
    let est = sigma * z_plus_mills(sf / sigma);
    est.max(0.0) + offset
}

fn ecdf_upper_pval(sorted_pool: &[f64], value: f64) -> f64 {
    let count_le = sorted_pool.partition_point(|&v| v <= value);
    let ecdf = (count_le as f64) / (sorted_pool.len() as f64);
    (1.0 - ecdf).clamp(0.0, 1.0)
}

fn channel_max_finite(m_sig: Option<f64>, u_sig: Option<f64>) -> Option<f64> {
    let m = m_sig.filter(|v| v.is_finite());
    let u = u_sig.filter(|v| v.is_finite());
    match (m, u) {
        (Some(a), Some(b)) => Some(a.max(b)),
        (Some(a), None) | (None, Some(a)) => Some(a),
        (None, None) => None,
    }
}

// Stage D/B use a sorted quantile with R's one-based interpolation position.
// Keep the already-qualified Stage C quantile and its operation order intact.
fn sorted_quantile(values: &[f64], probability: f64) -> f64 {
    if values.is_empty() {
        return f64::NAN;
    }
    let position = 1.0 + ((values.len() - 1) as f64) * probability;
    let lower = (position.floor() as usize).saturating_sub(1);
    let upper = ((position.ceil() as usize).saturating_sub(1)).min(values.len() - 1);
    let fraction = position - position.floor();
    if lower == upper || values[lower] == values[upper] {
        values[lower]
    } else {
        (1.0 - fraction) * values[lower] + fraction * values[upper]
    }
}

fn finite_mean(values: impl Iterator<Item = f64>) -> f64 {
    // Compensated summation avoids a temporary buffer on each Huber step.
    let mut sum = 0.0_f64;
    let mut compensation = 0.0;
    let mut count = 0usize;
    for value in values {
        let updated = sum + value;
        compensation += if sum.abs() >= value.abs() {
            (sum - updated) + value
        } else {
            (value - updated) + sum
        };
        sum = updated;
        count += 1;
    }
    if count == 0 {
        f64::NAN
    } else {
        (sum + compensation) / count as f64
    }
}

/// The SeSAMe getBetas contract differs from a generic offset beta.
fn sesame_beta(m_sig: Option<f64>, u_sig: Option<f64>) -> f64 {
    match (m_sig, u_sig) {
        (Some(m), Some(u)) if m.is_finite() && u.is_finite() && m >= 0.0 && u >= 0.0 => {
            m.max(1.0) / (m + u).max(2.0)
        }
        _ => f64::NAN,
    }
}

struct MidpointMap {
    knots: Vec<(f64, f64)>,
}

impl MidpointMap {
    fn new(source: &[f64], target: &[f64]) -> Result<Self, PreprocessError> {
        if source.len() < 2 || target.is_empty() {
            return Err(PreprocessError::EmptyNormControls);
        }
        let mut knots = Vec::new();
        let mut first = 0;
        while first < source.len() {
            let mut end = first + 1;
            while end < source.len() && source[end] == source[first] {
                end += 1;
            }
            // Quantile normalization uses the average rank of a tied run.
            let rank = (first as f64 + (end - 1) as f64) / 2.0;
            let probability = rank / (source.len() - 1) as f64;
            let matched = sorted_quantile(target, probability);
            let midpoint = (source[first] + matched) / 2.0;
            knots.push((source[first], midpoint));
            first = end;
        }
        // R approx(ties=mean) requires two distinct source coordinates.
        if knots.len() < 2 {
            return Err(PreprocessError::DegenerateDyeSupport);
        }
        Ok(Self { knots })
    }

    fn apply(&self, value: f64) -> f64 {
        let (minimum, minimum_midpoint) = self.knots[0];
        let (maximum, maximum_midpoint) = self.knots[self.knots.len() - 1];
        if value < minimum {
            return minimum_midpoint / minimum * value;
        }
        if value > maximum {
            return value - maximum + maximum_midpoint;
        }
        let upper = self.knots.partition_point(|&(x, _)| x < value);
        if self.knots[upper].0 == value {
            return self.knots[upper].1;
        }
        let (left, left_y) = self.knots[upper - 1];
        let (right, right_y) = self.knots[upper];
        left_y + (right_y - left_y) * ((value - left) / (right - left))
    }
}

fn huber_location_scale(values: &[f64]) -> Result<(f64, f64), PreprocessError> {
    if values.is_empty() {
        return Err(PreprocessError::EmptyOobPool);
    }
    let mut sorted = values.to_vec();
    sorted.sort_by(f64::total_cmp);
    let mut location = sorted_quantile(&sorted, 0.5);
    let mut deviations: Vec<f64> = sorted.iter().map(|v| (v - location).abs()).collect();
    deviations.sort_by(f64::total_cmp);
    let scale = sorted_quantile(&deviations, 0.5) * 1.4826;
    if !scale.is_finite() || scale <= 0.0 {
        return Err(PreprocessError::DegenerateNoobScale);
    }
    let radius = 1.5 * scale;
    for _ in 0..1000 {
        let next = finite_mean(
            values
                .iter()
                .map(|v| v.clamp(location - radius, location + radius)),
        );
        if !next.is_finite() {
            return Err(PreprocessError::NoobFitDidNotConverge);
        }
        // MASS::huber returns the current estimate at this stopping test.
        if (location - next).abs() < 1e-6 * scale {
            return Ok((location, scale));
        }
        location = next;
    }
    Err(PreprocessError::NoobFitDidNotConverge)
}

fn estimate_noob_params(
    oob_pool: &[f64],
    in_band_pool: &[f64],
) -> Result<(f64, f64, f64), PreprocessError> {
    let mut background: Vec<f64> = oob_pool
        .iter()
        .map(|&v| if v == 0.0 { 1.0 } else { v })
        .collect();
    background.sort_by(f64::total_cmp);
    let cutoff = sorted_quantile(&background, 0.5)
        + 10.0 * (sorted_quantile(&background, 0.75) - sorted_quantile(&background, 0.25));
    background.retain(|&v| v < cutoff);
    let foreground: Vec<f64> = in_band_pool
        .iter()
        .map(|&v| if v == 0.0 { 1.0 } else { v })
        .collect();
    let (mu, sigma) = huber_location_scale(&background)?;
    let (foreground_mu, _) = huber_location_scale(&foreground)?;
    Ok((mu, sigma, (foreground_mu - mu).max(10.0)))
}

impl PreprocessedAssay {
    pub fn detection_pvals(&self) -> &[f64] {
        &self.detection_pvals
    }

    pub fn poobah_masked(&self) -> &[bool] {
        &self.poobah_masked
    }

    pub fn m_values(&self) -> &[f64] {
        &self.m_values
    }

    pub fn unmasked_m_values(&self) -> &[f64] {
        &self.unmasked_m_values
    }

    pub fn detection_pval_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.detection_pvals, axes).map_err(PreprocessError::Contract)
    }

    pub fn m_value_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.m_values, axes).map_err(PreprocessError::Contract)
    }

    pub fn unmasked_m_value_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, PreprocessError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.unmasked_m_values, axes).map_err(PreprocessError::Contract)
    }

    /// Corrected in-band `(M, U)` intensities under `active_channel`.
    pub fn corrected_in_band(&self, idx: usize) -> Option<(Option<f64>, Option<f64>)> {
        let probe = self.probes.get(idx)?;
        Some(match probe.active_channel {
            Some(ProbeChannel::Green) => (self.corr_mg[idx], self.corr_ug[idx]),
            Some(ProbeChannel::Red) => (self.corr_mr[idx], self.corr_ur[idx]),
            Some(ProbeChannel::TypeII) => (self.corr_ug[idx], self.corr_ur[idx]),
            None => (None, None),
        })
    }

    pub(crate) fn refresh_derived_views(&mut self) {
        for idx in 0..self.probes.len() {
            let probe = self.probes[idx];
            let (m_sig, u_sig) = match probe.active_channel {
                Some(ProbeChannel::Green) => (self.corr_mg[idx], self.corr_ug[idx]),
                Some(ProbeChannel::Red) => (self.corr_mr[idx], self.corr_ur[idx]),
                Some(ProbeChannel::TypeII) => (self.corr_ug[idx], self.corr_ur[idx]),
                None => (None, None),
            };
            let b = sesame_beta(m_sig, u_sig);
            let mval = beta_to_m_value(m_sig, u_sig, 1.0);
            self.unmasked_betas[idx] = b;
            self.unmasked_m_values[idx] = mval;
            self.betas[idx] = if probe.masked { f64::NAN } else { b };
            self.m_values[idx] = if probe.masked { f64::NAN } else { mval };
            self.flags[idx] = probe.flags;
        }
    }

    /// Bind platform background exclusions and negative-control membership to
    /// the complete, ordered probe axis. Neither track is a quality mask.
    ///
    /// Configure before P/B. Empty negative membership explicitly requests
    /// no negative controls; the default only recognizes "negative" in IDs.
    /// Annotated control types require an explicit caller-provided selection.
    pub fn configure_background<S: AsRef<str>>(
        &mut self,
        probe_ids: &[S],
        excluded: &[bool],
        negative_controls: &[bool],
    ) -> Result<(), PreprocessError> {
        for actual in [probe_ids.len(), excluded.len(), negative_controls.len()] {
            if actual != self.len() {
                return Err(PreprocessError::MaskLengthMismatch {
                    expected: self.len(),
                    actual,
                });
            }
        }
        if !probe_ids
            .iter()
            .zip(&self.probe_ids)
            .all(|(a, b)| a.as_ref() == b.as_str())
        {
            return Err(PreprocessError::BackgroundAxisMismatch);
        }
        if self.stages_applied.iter().any(|stage| {
            matches!(
                stage,
                crate::PrepStage::DetectionPoobah | crate::PrepStage::BackgroundNoob
            )
        }) {
            return Err(PreprocessError::BackgroundAlreadyApplied);
        }
        self.background_excluded.copy_from_slice(excluded);
        self.negative_controls.copy_from_slice(negative_controls);
        self.background_selection_explicit = true;
        Ok(())
    }

    pub fn background_selection_is_explicit(&self) -> bool {
        self.background_selection_explicit
    }

    pub fn dye_bias_masked(&self) -> &[bool] {
        &self.dye_bias_masked
    }

    fn in_band_pools(
        &self,
        type_i_only: bool,
        unmasked_only: bool,
        exclude_background: bool,
    ) -> (Vec<f64>, Vec<f64>) {
        let mut green = Vec::new();
        let mut red = Vec::new();
        for (idx, probe) in self.probes.iter().enumerate() {
            if (unmasked_only && probe.masked)
                || (exclude_background && self.background_excluded[idx])
            {
                continue;
            }
            let (g, r) = match probe.active_channel {
                Some(ProbeChannel::Green) => ([self.corr_mg[idx], self.corr_ug[idx]], [None, None]),
                Some(ProbeChannel::Red) => ([None, None], [self.corr_mr[idx], self.corr_ur[idx]]),
                Some(ProbeChannel::TypeII) if !type_i_only => {
                    ([self.corr_ug[idx], None], [self.corr_ur[idx], None])
                }
                _ => continue,
            };
            green.extend(g.into_iter().flatten().filter(|v| v.is_finite()));
            red.extend(r.into_iter().flatten().filter(|v| v.is_finite()));
        }
        green.sort_by(f64::total_cmp);
        red.sort_by(f64::total_cmp);
        (green, red)
    }

    fn background_pools(&self) -> (Vec<f64>, Vec<f64>) {
        let mut green = Vec::new();
        let mut red = Vec::new();
        for (idx, probe) in self.probes.iter().enumerate() {
            if !self.background_excluded[idx] {
                match probe.active_channel {
                    Some(ProbeChannel::Red) => {
                        green.extend(
                            [self.corr_mg[idx], self.corr_ug[idx]]
                                .into_iter()
                                .flatten()
                                .filter(|v| v.is_finite()),
                        );
                    }
                    Some(ProbeChannel::Green) => {
                        red.extend(
                            [self.corr_mr[idx], self.corr_ur[idx]]
                                .into_iter()
                                .flatten()
                                .filter(|v| v.is_finite()),
                        );
                    }
                    _ => {}
                }
            }
            // Native negControls uses the live UG/UR values, including rows
            // excluded from OOB estimation. A Q mask never selects this pool.
            if self.negative_controls[idx] {
                green.extend(self.corr_ug[idx].filter(|v| v.is_finite()));
                red.extend(self.corr_ur[idx].filter(|v| v.is_finite()));
            }
        }
        green.sort_by(f64::total_cmp);
        red.sort_by(f64::total_cmp);
        (green, red)
    }

    fn rg_distortion(&self) -> f64 {
        let mut green = Vec::new();
        let mut red = Vec::new();
        for idx in 0..self.len() {
            let Some((Some(m), Some(u))) = self.corrected_in_band(idx) else {
                continue;
            };
            if !(m + u).is_finite() {
                continue;
            }
            match self.probes[idx].active_channel {
                Some(ProbeChannel::Green) => green.push(m + u),
                Some(ProbeChannel::Red) => red.push(m + u),
                _ => {}
            }
        }
        green.sort_by(f64::total_cmp);
        red.sort_by(f64::total_cmp);
        let median_ratio = sorted_quantile(&red, 0.5) / sorted_quantile(&green, 0.5);
        let top_ratio = sorted_quantile(&red[red.len().saturating_sub(20)..], 0.5)
            / sorted_quantile(&green[green.len().saturating_sub(20)..], 0.5);
        top_ratio / median_ratio
    }

    fn transform_colors(
        &mut self,
        green_map: impl Fn(f64) -> f64,
        red_map: impl Fn(f64) -> f64,
    ) -> usize {
        let mut changed = 0;
        for idx in 0..self.len() {
            let touched = self.corr_mg[idx].is_some()
                || self.corr_mr[idx].is_some()
                || self.corr_ug[idx].is_some()
                || self.corr_ur[idx].is_some();
            self.corr_mg[idx] = self.corr_mg[idx].map(&green_map);
            self.corr_ug[idx] = self.corr_ug[idx].map(&green_map);
            self.corr_mr[idx] = self.corr_mr[idx].map(&red_map);
            self.corr_ur[idx] = self.corr_ur[idx].map(&red_map);
            if touched {
                changed += 1;
                self.probes[idx].flags = self.probes[idx]
                    .flags
                    .union(CellFlags::DERIVED_NORMALIZATION);
            }
        }
        changed
    }

    /// Stage D (dyeBiasL): both colors scale to the unmasked in-band mean.
    /// Their denominators are unmasked Type-I medians, including zeros.
    pub fn dye_bias_corr_linear(&mut self) -> Result<DyeBiasSummary, PreprocessError> {
        let (green, red) = self.in_band_pools(true, true, false);
        let green_median = sorted_quantile(&green, 0.5);
        let red_median = sorted_quantile(&red, 0.5);
        let (mut foreground, red_foreground) = self.in_band_pools(false, true, false);
        foreground.extend(red_foreground);
        let reference = finite_mean(foreground.iter().copied());
        if !reference.is_finite()
            || !green_median.is_finite()
            || !red_median.is_finite()
            || green_median <= 0.0
            || red_median <= 0.0
        {
            return Err(PreprocessError::EmptyNormControls);
        }
        let green_factor = reference / green_median;
        let red_factor = reference / red_median;
        let probes_scaled = self.transform_colors(|v| v * green_factor, |v| v * red_factor);
        self.refresh_derived_views();
        self.stages_applied
            .push(crate::PrepStage::DyeBiasCorrection);
        Ok(DyeBiasSummary {
            method: DyeBiasMethod::Linear,
            green_count: green.len(),
            red_count: red.len(),
            green_median,
            red_median,
            // Relative red/green scaling; not an absolute factor for both.
            scale_factor: green_median / red_median,
            probes_scaled,
            green_failed_masked: 0,
        })
    }

    /// Stage D (dyeBiasNL): symmetric midpoint quantile maps from Type-I
    /// populations, including Q-masked probes, zeros and unequal sizes.
    /// The RG-distortion guard masks Green Type-I probes without scaling.
    pub fn dye_bias_corr_nonlinear(&mut self) -> Result<DyeBiasSummary, PreprocessError> {
        let (green, red) = self.in_band_pools(true, false, false);
        let green_median = sorted_quantile(&green, 0.5);
        let red_median = sorted_quantile(&red, 0.5);
        let mut summary = DyeBiasSummary {
            method: DyeBiasMethod::Nonlinear,
            green_count: green.len(),
            red_count: red.len(),
            green_median,
            red_median,
            scale_factor: green_median / red_median,
            probes_scaled: 0,
            green_failed_masked: 0,
        };
        let distortion = self.rg_distortion();
        if distortion.is_nan() || distortion > 10.0 {
            for (idx, probe) in self.probes.iter_mut().enumerate() {
                if probe.active_channel == Some(ProbeChannel::Green) {
                    self.dye_bias_masked[idx] = true;
                    probe.masked = true;
                    probe.flags = probe.flags.union(CellFlags::QC_HELD);
                    summary.green_failed_masked += 1;
                }
            }
        } else if green.last().copied().unwrap_or(0.0) > 0.0
            && red.last().copied().unwrap_or(0.0) > 0.0
        {
            // Fit both maps before modifying either color or any audit state.
            let green_map = MidpointMap::new(&green, &red)?;
            let red_map = MidpointMap::new(&red, &green)?;
            summary.probes_scaled =
                self.transform_colors(|v| green_map.apply(v), |v| red_map.apply(v));
        }
        self.refresh_derived_views();
        self.stages_applied
            .push(crate::PrepStage::DyeBiasCorrection);
        Ok(summary)
    }

    /// Stage P (`pOOBAH`): empirical out-of-band detection p-value & threshold masking.
    ///
    /// Evaluates both Green (`max(MG, UG)` vs. `oob_g`) and Red (`max(MR, UR)` vs. `oob_r`)
    /// upper-tail probabilities for every probe and takes their minimum, matching the pinned
    /// SeSAMe reference calculation. Assigns `p = 1.0` with `FAILED_MEASUREMENT` only when
    /// finite signals are absent in both channels.
    pub fn detection_poobah(
        &mut self,
        pval_threshold: f64,
    ) -> Result<PoobahSummary, PreprocessError> {
        if !pval_threshold.is_finite() || pval_threshold <= 0.0 || pval_threshold > 1.0 {
            return Err(PreprocessError::InvalidPvalThreshold(pval_threshold));
        }
        let (mut oob_g, mut oob_r) = self.background_pools();
        let green_background_len = oob_g.len();
        let red_background_len = oob_r.len();
        let green_used_prior = oob_g.len() <= 100;
        let red_used_prior = oob_r.len() <= 100;
        if green_used_prior {
            oob_g = (1..=1000).map(f64::from).collect();
        }
        if red_used_prior {
            oob_r = (1..=1000).map(f64::from).collect();
        }
        let max_g: Vec<Option<f64>> = (0..self.probes.len())
            .map(|idx| channel_max_finite(self.corr_mg[idx], self.corr_ug[idx]))
            .collect();
        let max_r: Vec<Option<f64>> = (0..self.probes.len())
            .map(|idx| channel_max_finite(self.corr_mr[idx], self.corr_ur[idx]))
            .collect();

        let mut newly_masked = 0usize;
        let mut total_masked = 0usize;
        let mut missing_signal_masked = 0usize;

        for idx in 0..self.probes.len() {
            let pg = max_g[idx].map(|v| ecdf_upper_pval(&oob_g, v));
            let pr = max_r[idx].map(|v| ecdf_upper_pval(&oob_r, v));
            let (pval, missing_signal) = match (pg, pr) {
                (Some(a), Some(b)) => (a.min(b), false),
                (Some(a), None) | (None, Some(a)) => (a, false),
                (None, None) => (1.0, true),
            };
            self.detection_pvals[idx] = pval;
            if missing_signal {
                self.probes[idx].flags =
                    self.probes[idx].flags.union(CellFlags::FAILED_MEASUREMENT);
            }
            if pval > pval_threshold {
                self.poobah_masked[idx] = true;
                let probe = &mut self.probes[idx];
                if !probe.masked {
                    probe.masked = true;
                    newly_masked += 1;
                }
                probe.flags = probe.flags.union(CellFlags::QC_HELD);
                if missing_signal || !pval.is_finite() {
                    probe.flags = probe.flags.union(CellFlags::FAILED_MEASUREMENT);
                    missing_signal_masked += 1;
                }
            }
            if self.probes[idx].masked {
                total_masked += 1;
            }
        }
        self.refresh_derived_views();
        self.stages_applied.push(crate::PrepStage::DetectionPoobah);
        Ok(PoobahSummary {
            pval_threshold,
            green_oob_len: oob_g.len(),
            red_oob_len: oob_r.len(),
            green_background_len,
            red_background_len,
            green_used_prior,
            red_used_prior,
            newly_masked,
            total_masked,
            missing_signal_masked,
        })
    }

    /// Stage B (`noob`): normal-exponential out-of-band background subtraction.
    pub fn background_noob(&mut self, offset: f64) -> Result<NoobSummary, PreprocessError> {
        if !offset.is_finite() || offset < 0.0 {
            return Err(PreprocessError::InvalidOffset(offset));
        }
        let (oob_g, oob_r) = self.background_pools();
        if oob_g.iter().filter(|&&v| v > 0.0).count() < 100
            || oob_r.iter().filter(|&&v| v > 0.0).count() < 100
        {
            self.stages_applied.push(crate::PrepStage::BackgroundNoob);
            return Ok(NoobSummary {
                offset,
                green_mu: None,
                green_sigma: None,
                green_alpha: None,
                red_mu: None,
                red_sigma: None,
                red_alpha: None,
                skipped_sparse_background: true,
                probes_corrected: 0,
            });
        }
        let (ib_g, ib_r) = self.in_band_pools(false, false, true);
        // Both fits must succeed before either channel changes.
        let (g_mu, g_sigma, g_alpha) = estimate_noob_params(&oob_g, &ib_g)?;
        let (r_mu, r_sigma, r_alpha) = estimate_noob_params(&oob_r, &ib_r)?;
        let probes_corrected = self.transform_colors(
            |v| normexp_correct(v, g_mu, g_sigma, g_alpha, offset),
            |v| normexp_correct(v, r_mu, r_sigma, r_alpha, offset),
        );
        self.refresh_derived_views();
        self.stages_applied.push(crate::PrepStage::BackgroundNoob);
        Ok(NoobSummary {
            offset,
            green_mu: Some(g_mu),
            green_sigma: Some(g_sigma),
            green_alpha: Some(g_alpha),
            red_mu: Some(r_mu),
            red_sigma: Some(r_sigma),
            red_alpha: Some(r_alpha),
            skipped_sparse_background: false,
            probes_corrected,
        })
    }

    /// Execute the bounded `D -> P -> B` sequence after Stage Q/C.
    /// Commit only on success so a failed stage cannot bias a later retry.
    /// The working copy costs one additional assay for the duration of the call.
    pub fn run_dpb(&mut self, options: QcdpbOptions) -> Result<DpbReport, PreprocessError> {
        let mut candidate = self.clone();
        let report = candidate.apply_dpb(options)?;
        *self = candidate;
        Ok(report)
    }

    fn apply_dpb(&mut self, options: QcdpbOptions) -> Result<DpbReport, PreprocessError> {
        let dye_bias = match options.dye_bias {
            DyeBiasMethod::Linear => self.dye_bias_corr_linear()?,
            DyeBiasMethod::Nonlinear => self.dye_bias_corr_nonlinear()?,
        };
        let poobah = self.detection_poobah(options.pval_threshold)?;
        let noob = self.background_noob(options.noob_offset)?;
        Ok(DpbReport {
            dye_bias,
            poobah,
            noob,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn z_plus_mills_is_tail_stable_positive_and_continuous() {
        assert!((z_plus_mills(-10.0) - 0.098_093_233_962_512).abs() < 1e-10);
        assert!((z_plus_mills(-20.0) - 0.049_753_068_527_851).abs() < 1e-10);
        assert!((z_plus_mills(-100.0) - 0.009_998_000_999_261).abs() < 1e-12);
        assert!((z_plus_mills(0.0) - (2.0 / std::f64::consts::PI).sqrt()).abs() < 1e-14);
        assert!((z_plus_mills(20.0) - 20.0).abs() < 1e-12);

        // Continuity across +/- 3.0 branch transitions
        assert!((z_plus_mills(-3.0 - 1e-6) - z_plus_mills(-3.0 + 1e-6)).abs() < 5e-6);
        assert!((z_plus_mills(3.0 - 1e-6) - z_plus_mills(3.0 + 1e-6)).abs() < 5e-6);

        // Monotonicity and strict positivity in negative tail
        let mut prev = 0.0;
        for z in [-100.0, -50.0, -20.0, -10.0, -5.0, -3.0, -1.0, 0.0] {
            let val = z_plus_mills(z);
            assert!(val > prev && val.is_finite());
            prev = val;
        }

        // normexp_correct at sf/sigma = -10.0 preserves positive conditional mean
        let mu = 100.0;
        let sigma = 10.0;
        let alpha = 100.0;
        let sf = -10.0 * sigma;
        let x = sf + mu + (sigma * sigma) / alpha;
        let corrected = normexp_correct(x, mu, sigma, alpha, 15.0);
        assert!(corrected > 15.0 + 0.98 && corrected < 15.0 + 0.99);
    }

    #[test]
    fn poobah_retains_opposite_channel_when_active_channel_is_absent() {
        let make_probe = |ch: ProbeChannel| crate::PreprocessedProbe {
            manifest_channel: ch,
            active_channel: Some(ch),
            mg: None,
            mr: None,
            ug: None,
            ur: None,
            quality_masked: false,
            channel_failed: false,
            channel_failed_masked: false,
            masked: false,
            flags: CellFlags::empty(),
        };
        let mut assay = PreprocessedAssay {
            probe_ids: vec![
                "cgG".into(),
                "cgR".into(),
                "cgMissGActive".into(),
                "cgMissRActive".into(),
            ],
            probes: vec![
                make_probe(ProbeChannel::Green),
                make_probe(ProbeChannel::Red),
                make_probe(ProbeChannel::Green),
                make_probe(ProbeChannel::Red),
            ],
            corr_mg: vec![Some(4000.0), Some(100.0), None, None],
            corr_mr: vec![Some(100.0), Some(4000.0), Some(4100.0), None],
            corr_ug: vec![Some(1000.0), Some(150.0), None, Some(4200.0)],
            corr_ur: vec![Some(140.0), Some(1000.0), None, None],
            detection_pvals: vec![f64::NAN; 4],
            poobah_masked: vec![false; 4],
            dye_bias_masked: vec![false; 4],
            background_excluded: vec![false; 4],
            negative_controls: vec![false; 4],
            background_selection_explicit: false,
            betas: vec![f64::NAN; 4],
            unmasked_betas: vec![f64::NAN; 4],
            m_values: vec![f64::NAN; 4],
            unmasked_m_values: vec![f64::NAN; 4],
            flags: vec![CellFlags::empty(); 4],
            stages_applied: Vec::new(),
        };
        let poobah = assay.detection_poobah(0.05).unwrap();
        assert_eq!(poobah.missing_signal_masked, 0);
        for idx in [2, 3] {
            assert!(assay.detection_pvals()[idx] <= 0.05);
            assert!(!assay.poobah_masked()[idx]);
            assert!(!assay.flags()[idx].contains(CellFlags::FAILED_MEASUREMENT));
        }
    }
}

#[cfg(test)]
mod parity_regressions;
