//! Bounded CPU-only SeSAMe.rs `D`, `P`, and `B` preprocessing stages plus
//! derived beta and M-value views.
//!
//! Preserves raw four-channel observations (`mg`, `mr`, `ug`, `ur`) and
//! per-stage masks without overwriting source measurements.

use crate::{PreprocessError, PreprocessedAssay, quantile_type7};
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
}

/// Audit summary emitted by Stage P (`pOOBAH` empirical OOB detection).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PoobahSummary {
    pub pval_threshold: f64,
    pub green_oob_len: usize,
    pub red_oob_len: usize,
    pub newly_masked: usize,
    pub total_masked: usize,
    pub missing_signal_masked: usize,
}

/// Audit summary emitted by Stage B (`noob` OOB background subtraction).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct NoobSummary {
    pub offset: f64,
    pub green_mu: f64,
    pub green_sigma: f64,
    pub green_alpha: f64,
    pub red_mu: f64,
    pub red_sigma: f64,
    pub red_alpha: f64,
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

fn map_quantile_red_to_green(value: f64, sorted_red: &[f64], sorted_grn: &[f64]) -> f64 {
    let n_r = sorted_red.len();
    let n_g = sorted_grn.len();
    if n_r == 1 {
        return value * (sorted_grn[0] / sorted_red[0]);
    }
    if value <= sorted_red[0] {
        return value * (sorted_grn[0] / sorted_red[0]);
    }
    if value >= sorted_red[n_r - 1] {
        return value * (sorted_grn[n_g - 1] / sorted_red[n_r - 1]);
    }
    let hi = sorted_red.partition_point(|&v| v < value).min(n_r - 1);
    let lo = hi.saturating_sub(1);
    let span = sorted_red[hi] - sorted_red[lo];
    let rank_r = if span > 0.0 {
        (lo as f64) + (value - sorted_red[lo]) / span
    } else {
        lo as f64
    };
    let prob = rank_r / ((n_r - 1) as f64);
    let g_pos = prob * ((n_g - 1) as f64);
    let g_lo = g_pos.floor() as usize;
    let g_hi = (g_pos.ceil() as usize).min(n_g - 1);
    let g_frac = g_pos - (g_lo as f64);
    (1.0 - g_frac) * sorted_grn[g_lo] + g_frac * sorted_grn[g_hi]
}

fn estimate_noob_params(
    oob_pool: &[f64],
    in_band_pool: &[f64],
) -> Result<(f64, f64, f64), PreprocessError> {
    if oob_pool.is_empty() || in_band_pool.is_empty() {
        return Err(PreprocessError::EmptyOobPool);
    }
    let mu = quantile_type7(oob_pool, 0.5).ok_or(PreprocessError::EmptyOobPool)?;
    let abs_dev: Vec<f64> = oob_pool.iter().map(|&v| (v - mu).abs()).collect();
    let mad = quantile_type7(&abs_dev, 0.5).unwrap_or(0.0);
    let sigma = (mad * 1.4826).max(1.0);
    let mean_ib = in_band_pool.iter().sum::<f64>() / (in_band_pool.len() as f64);
    let alpha = (mean_ib - mu).max(10.0);
    Ok((mu, sigma, alpha))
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
            let b = corrected_beta(m_sig, u_sig, 0.0);
            let mval = beta_to_m_value(m_sig, u_sig, 1.0);
            self.unmasked_betas[idx] = b;
            self.unmasked_m_values[idx] = mval;
            self.betas[idx] = if probe.masked { f64::NAN } else { b };
            self.m_values[idx] = if probe.masked { f64::NAN } else { mval };
            self.flags[idx] = probe.flags;
        }
    }

    fn channel_in_band_pools(&self) -> (Vec<f64>, Vec<f64>) {
        let mut grn = Vec::new();
        let mut red = Vec::new();
        for (idx, probe) in self.probes.iter().enumerate() {
            match probe.active_channel {
                Some(ProbeChannel::Green) => {
                    for val in [self.corr_mg[idx], self.corr_ug[idx]].into_iter().flatten() {
                        if val.is_finite() && val > 0.0 {
                            grn.push(val);
                        }
                    }
                }
                Some(ProbeChannel::Red) => {
                    for val in [self.corr_mr[idx], self.corr_ur[idx]].into_iter().flatten() {
                        if val.is_finite() && val > 0.0 {
                            red.push(val);
                        }
                    }
                }
                Some(ProbeChannel::TypeII) => {
                    if let Some(val) = self.corr_ug[idx]
                        && val.is_finite()
                        && val > 0.0
                    {
                        grn.push(val);
                    }
                    if let Some(val) = self.corr_ur[idx]
                        && val.is_finite()
                        && val > 0.0
                    {
                        red.push(val);
                    }
                }
                None => {}
            }
        }
        grn.sort_by(f64::total_cmp);
        red.sort_by(f64::total_cmp);
        (grn, red)
    }

    fn oob_pools(&self) -> (Vec<f64>, Vec<f64>) {
        let mut oob_g = Vec::new();
        let mut oob_r = Vec::new();
        for (idx, probe) in self.probes.iter().enumerate() {
            match probe.active_channel {
                Some(ProbeChannel::Red) => {
                    for val in [self.corr_mg[idx], self.corr_ug[idx]].into_iter().flatten() {
                        if val.is_finite() {
                            oob_g.push(val);
                        }
                    }
                }
                Some(ProbeChannel::Green) => {
                    for val in [self.corr_mr[idx], self.corr_ur[idx]].into_iter().flatten() {
                        if val.is_finite() {
                            oob_r.push(val);
                        }
                    }
                }
                Some(ProbeChannel::TypeII) | None => {}
            }
        }
        oob_g.sort_by(f64::total_cmp);
        oob_r.sort_by(f64::total_cmp);
        (oob_g, oob_r)
    }

    /// Stage D (`dyeBiasL`): linear median-ratio scaling of Red channel signals
    /// to match the Green channel median without mutating raw `u16` inputs.
    pub fn dye_bias_corr_linear(&mut self) -> Result<DyeBiasSummary, PreprocessError> {
        let (grn, red) = self.channel_in_band_pools();
        if grn.is_empty() || red.is_empty() {
            return Err(PreprocessError::EmptyNormControls);
        }
        let grn_med = quantile_type7(&grn, 0.5).ok_or(PreprocessError::EmptyNormControls)?;
        let red_med = quantile_type7(&red, 0.5).ok_or(PreprocessError::EmptyNormControls)?;
        if grn_med <= 0.0 || red_med <= 0.0 {
            return Err(PreprocessError::EmptyNormControls);
        }
        let scale = grn_med / red_med;
        let mut probes_scaled = 0usize;
        for idx in 0..self.probes.len() {
            let mut touched = false;
            if let Some(v) = self.corr_mr[idx] {
                self.corr_mr[idx] = Some(v * scale);
                touched = true;
            }
            if let Some(v) = self.corr_ur[idx] {
                self.corr_ur[idx] = Some(v * scale);
                touched = true;
            }
            if touched {
                probes_scaled += 1;
                self.probes[idx].flags = self.probes[idx]
                    .flags
                    .union(CellFlags::DERIVED_NORMALIZATION);
            }
        }
        self.refresh_derived_views();
        self.stages_applied
            .push(crate::PrepStage::DyeBiasCorrection);
        Ok(DyeBiasSummary {
            method: DyeBiasMethod::Linear,
            green_count: grn.len(),
            red_count: red.len(),
            green_median: grn_med,
            red_median: red_med,
            scale_factor: scale,
            probes_scaled,
        })
    }

    /// Stage D (`dyeBiasNL`): empirical quantile-normalization of Red channel
    /// signals onto the Green channel intensity distribution.
    pub fn dye_bias_corr_nonlinear(&mut self) -> Result<DyeBiasSummary, PreprocessError> {
        let (grn, red) = self.channel_in_band_pools();
        if grn.is_empty() || red.is_empty() {
            return Err(PreprocessError::EmptyNormControls);
        }
        let grn_med = quantile_type7(&grn, 0.5).ok_or(PreprocessError::EmptyNormControls)?;
        let red_med = quantile_type7(&red, 0.5).ok_or(PreprocessError::EmptyNormControls)?;
        if grn_med <= 0.0 || red_med <= 0.0 {
            return Err(PreprocessError::EmptyNormControls);
        }
        let mut probes_scaled = 0usize;
        for idx in 0..self.probes.len() {
            let mut touched = false;
            if let Some(v) = self.corr_mr[idx] {
                self.corr_mr[idx] = Some(map_quantile_red_to_green(v, &red, &grn));
                touched = true;
            }
            if let Some(v) = self.corr_ur[idx] {
                self.corr_ur[idx] = Some(map_quantile_red_to_green(v, &red, &grn));
                touched = true;
            }
            if touched {
                probes_scaled += 1;
                self.probes[idx].flags = self.probes[idx]
                    .flags
                    .union(CellFlags::DERIVED_NORMALIZATION);
            }
        }
        self.refresh_derived_views();
        self.stages_applied
            .push(crate::PrepStage::DyeBiasCorrection);
        Ok(DyeBiasSummary {
            method: DyeBiasMethod::Nonlinear,
            green_count: grn.len(),
            red_count: red.len(),
            green_median: grn_med,
            red_median: red_med,
            scale_factor: grn_med / red_med,
            probes_scaled,
        })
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
        let (oob_g, oob_r) = self.oob_pools();
        let max_g: Vec<Option<f64>> = (0..self.probes.len())
            .map(|idx| channel_max_finite(self.corr_mg[idx], self.corr_ug[idx]))
            .collect();
        let max_r: Vec<Option<f64>> = (0..self.probes.len())
            .map(|idx| channel_max_finite(self.corr_mr[idx], self.corr_ur[idx]))
            .collect();
        let needs_g = max_g.iter().any(Option::is_some);
        let needs_r = max_r.iter().any(Option::is_some);
        if (needs_g && oob_g.is_empty()) || (needs_r && oob_r.is_empty()) {
            return Err(PreprocessError::EmptyOobPool);
        }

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
            if missing_signal || !pval.is_finite() || pval > pval_threshold {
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
        let (oob_g, oob_r) = self.oob_pools();
        let (ib_g, ib_r) = self.channel_in_band_pools();
        let (g_mu, g_sigma, g_alpha) = estimate_noob_params(&oob_g, &ib_g)?;
        let (r_mu, r_sigma, r_alpha) = estimate_noob_params(&oob_r, &ib_r)?;

        let mut probes_corrected = 0usize;
        for idx in 0..self.probes.len() {
            let mut touched = false;
            if let Some(v) = self.corr_mg[idx] {
                self.corr_mg[idx] = Some(normexp_correct(v, g_mu, g_sigma, g_alpha, offset));
                touched = true;
            }
            if let Some(v) = self.corr_ug[idx] {
                self.corr_ug[idx] = Some(normexp_correct(v, g_mu, g_sigma, g_alpha, offset));
                touched = true;
            }
            if let Some(v) = self.corr_mr[idx] {
                self.corr_mr[idx] = Some(normexp_correct(v, r_mu, r_sigma, r_alpha, offset));
                touched = true;
            }
            if let Some(v) = self.corr_ur[idx] {
                self.corr_ur[idx] = Some(normexp_correct(v, r_mu, r_sigma, r_alpha, offset));
                touched = true;
            }
            if touched {
                probes_corrected += 1;
                self.probes[idx].flags = self.probes[idx]
                    .flags
                    .union(CellFlags::DERIVED_NORMALIZATION);
            }
        }
        self.refresh_derived_views();
        self.stages_applied.push(crate::PrepStage::BackgroundNoob);
        Ok(NoobSummary {
            offset,
            green_mu: g_mu,
            green_sigma: g_sigma,
            green_alpha: g_alpha,
            red_mu: r_mu,
            red_sigma: r_sigma,
            red_alpha: r_alpha,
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
