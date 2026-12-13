//! Sample-level QC metrics (`sesame-hm450-qc-v2`), bisulfite-conversion
//! control (`bisConversionControl`), and deterministic QC/p-value formatting.
//!
//! Preserves raw four-channel observations and existing probe masks without
//! mutating assay state or inferring biological admission.

use crate::{PreprocessError, PreprocessedAssay, quantile_type7};
use meth_io::ProbeChannel;
use std::collections::HashSet;

/// Sample-level QC summary following `sesame-hm450-qc-v2` semantics.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SampleQcStats {
    pub num_probes: usize,
    pub num_probes_ii: usize,
    pub num_probes_ir: usize,
    pub num_probes_ig: usize,
    pub num_probes_cg: usize,
    pub num_probes_ch: usize,
    pub num_probes_rs: usize,
    pub num_na_mg: usize,
    pub num_na_mr: usize,
    pub num_na_ug: usize,
    pub num_na_ur: usize,
    pub num_dtna: usize,
    pub frac_dtna: f64,
    pub num_dt: usize,
    pub frac_dt: f64,
    pub num_dt_masked: usize,
    pub frac_dt_masked: f64,
    pub num_dt_cg: usize,
    pub frac_dt_cg: f64,
    pub num_dt_ch: usize,
    pub frac_dt_ch: f64,
    pub num_dt_rs: usize,
    pub frac_dt_rs: f64,
    pub mean_ii_g: f64,
    pub mean_ii_r: f64,
    pub median_ii_g: f64,
    pub median_ii_r: f64,
    pub mean_ig: f64,
    pub median_ig: f64,
    pub mean_ir: f64,
    pub median_ir: f64,
    pub num_na_beta: usize,
    pub frac_na_beta: f64,
    pub mean_beta: f64,
    pub median_beta: f64,
    pub frac_meth: f64,
    pub frac_unmeth: f64,
}

#[derive(Default)]
struct DetectionAccum {
    pass: usize,
    denom: usize,
}

impl DetectionAccum {
    fn push(&mut self, pval: f64, threshold: f64) {
        if pval.is_finite() {
            self.denom += 1;
            if pval <= threshold {
                self.pass += 1;
            }
        }
    }

    fn finish(self) -> (usize, f64) {
        let frac = if self.denom == 0 {
            f64::NAN
        } else {
            (self.pass as f64) / (self.denom as f64)
        };
        (self.pass, frac)
    }
}

fn mean_and_median(values: &[f64]) -> (f64, f64) {
    let mut sum = 0.0_f64;
    let mut count = 0usize;
    for &v in values {
        if v.is_finite() {
            sum += v;
            count += 1;
        }
    }
    if count == 0 {
        return (f64::NAN, f64::NAN);
    }
    let mean = sum / (count as f64);
    let median = quantile_type7(values, 0.5).unwrap_or(f64::NAN);
    (mean, median)
}

/// Compute `sesame-hm450-qc-v2` sample QC statistics over a [`PreprocessedAssay`].
///
/// Absent-signal pOOBAH failures (`p == 1.0`) are treated as finite detection
/// failures (included in `frac_dt*` denominators and NOT counted in `num_dtna`),
/// while non-finite (`NaN`) detection p-values count in `num_dtna` / `frac_dtna`.
/// Uses `probe.quality_masked || probe.channel_failed_masked` as the pre-`P`
/// mask; pass an explicit pre-detection mask via
/// [`compute_sample_qc_with_pre_mask`] when invoking mid-pipeline after `P`.
/// Beta QC metrics (`mean_beta`, `median_beta`, `frac_meth`, `frac_unmeth`,
/// `num_na_beta`, `frac_na_beta`) are computed on an independent `D -> B -> P`
/// (`dyeBiasNL` -> `noob(15.0)` -> `pOOBAH`) clone without mutating `assay`.
pub fn compute_sample_qc(
    assay: &PreprocessedAssay,
    pval_threshold: f64,
) -> Result<SampleQcStats, PreprocessError> {
    compute_sample_qc_with_pre_mask(assay, pval_threshold, None)
}

/// Compute `sesame-hm450-qc-v2` sample QC statistics using an optional explicit
/// pre-detection mask (`pre_detection_masked`) for `num_dt_masked` /
/// `frac_dt_masked` and an independent `D -> B -> P` clone for beta metrics.
pub fn compute_sample_qc_with_pre_mask(
    assay: &PreprocessedAssay,
    pval_threshold: f64,
    pre_detection_masked: Option<&[bool]>,
) -> Result<SampleQcStats, PreprocessError> {
    if !pval_threshold.is_finite() || pval_threshold <= 0.0 || pval_threshold > 1.0 {
        return Err(PreprocessError::InvalidPvalThreshold(pval_threshold));
    }
    if let Some(mask) = pre_detection_masked
        && mask.len() != assay.len()
    {
        return Err(PreprocessError::MaskLengthMismatch {
            expected: assay.len(),
            actual: mask.len(),
        });
    }

    let num_probes = assay.len();
    let mut num_probes_ii = 0usize;
    let mut num_probes_ir = 0usize;
    let mut num_probes_ig = 0usize;
    let mut num_probes_cg = 0usize;
    let mut num_probes_ch = 0usize;
    let mut num_probes_rs = 0usize;

    let mut num_na_mg = 0usize;
    let mut num_na_mr = 0usize;
    let mut num_na_ug = 0usize;
    let mut num_na_ur = 0usize;

    let mut num_dtna = 0usize;
    let mut dt_all = DetectionAccum::default();
    let mut dt_masked = DetectionAccum::default();
    let mut dt_cg = DetectionAccum::default();
    let mut dt_ch = DetectionAccum::default();
    let mut dt_rs = DetectionAccum::default();

    let mut ii_g = Vec::new();
    let mut ii_r = Vec::new();
    let mut ig_vals = Vec::new();
    let mut ir_vals = Vec::new();

    let mut pre_mask_buf = Vec::with_capacity(num_probes);
    for (idx, ((id, probe), &pval)) in assay
        .probe_ids()
        .iter()
        .zip(assay.probes().iter())
        .zip(assay.detection_pvals().iter())
        .enumerate()
    {
        match probe.manifest_channel {
            ProbeChannel::TypeII => {
                num_probes_ii += 1;
                if let Some(v) = probe.ug {
                    ii_g.push(f64::from(v));
                }
                if let Some(v) = probe.ur {
                    ii_r.push(f64::from(v));
                }
            }
            ProbeChannel::Red => {
                num_probes_ir += 1;
                if let Some(v) = probe.mr {
                    ir_vals.push(f64::from(v));
                }
                if let Some(v) = probe.ur {
                    ir_vals.push(f64::from(v));
                }
            }
            ProbeChannel::Green => {
                num_probes_ig += 1;
                if let Some(v) = probe.mg {
                    ig_vals.push(f64::from(v));
                }
                if let Some(v) = probe.ug {
                    ig_vals.push(f64::from(v));
                }
            }
        }

        if probe.mg.is_none() {
            num_na_mg += 1;
        }
        if probe.mr.is_none() {
            num_na_mr += 1;
        }
        if probe.ug.is_none() {
            num_na_ug += 1;
        }
        if probe.ur.is_none() {
            num_na_ur += 1;
        }

        if !pval.is_finite() {
            num_dtna += 1;
        }
        dt_all.push(pval, pval_threshold);
        let was_pre_masked = match pre_detection_masked {
            Some(mask) => mask[idx],
            None => probe.quality_masked || probe.channel_failed_masked,
        };
        pre_mask_buf.push(was_pre_masked);
        if !was_pre_masked {
            dt_masked.push(pval, pval_threshold);
        }

        if id.starts_with("cg") {
            num_probes_cg += 1;
            dt_cg.push(pval, pval_threshold);
        } else if id.starts_with("ch") {
            num_probes_ch += 1;
            dt_ch.push(pval, pval_threshold);
        } else if id.starts_with("rs") {
            num_probes_rs += 1;
            dt_rs.push(pval, pval_threshold);
        }
    }

    let frac_dtna = if num_probes == 0 {
        f64::NAN
    } else {
        (num_dtna as f64) / (num_probes as f64)
    };
    let (num_dt, frac_dt) = dt_all.finish();
    let (num_dt_masked, frac_dt_masked) = dt_masked.finish();
    let (num_dt_cg, frac_dt_cg) = dt_cg.finish();
    let (num_dt_ch, frac_dt_ch) = dt_ch.finish();
    let (num_dt_rs, frac_dt_rs) = dt_rs.finish();

    let (mean_ii_g, median_ii_g) = mean_and_median(&ii_g);
    let (mean_ii_r, median_ii_r) = mean_and_median(&ii_r);
    let (mean_ig, median_ig) = mean_and_median(&ig_vals);
    let (mean_ir, median_ir) = mean_and_median(&ir_vals);

    let mut dbp_copy = assay.clone_for_dbp(&pre_mask_buf);
    let dbp_ok = dbp_copy.dye_bias_corr_nonlinear().is_ok()
        && dbp_copy.background_noob(15.0).is_ok()
        && dbp_copy.detection_poobah(pval_threshold).is_ok();
    let beta_values = if dbp_ok {
        dbp_copy.betas()
    } else {
        assay.betas()
    };

    let mut num_na_beta = 0usize;
    let mut finite_betas = Vec::with_capacity(num_probes);
    let mut meth_count = 0usize;
    let mut unmeth_count = 0usize;
    for &b in beta_values {
        if b.is_finite() {
            finite_betas.push(b);
            if b > 0.7 {
                meth_count += 1;
            }
            if b < 0.3 {
                unmeth_count += 1;
            }
        } else {
            num_na_beta += 1;
        }
    }
    let frac_na_beta = if num_probes == 0 {
        f64::NAN
    } else {
        (num_na_beta as f64) / (num_probes as f64)
    };
    let (mean_beta, median_beta) = mean_and_median(&finite_betas);
    let (frac_meth, frac_unmeth) = if finite_betas.is_empty() {
        (f64::NAN, f64::NAN)
    } else {
        let denom = finite_betas.len() as f64;
        ((meth_count as f64) / denom, (unmeth_count as f64) / denom)
    };

    Ok(SampleQcStats {
        num_probes,
        num_probes_ii,
        num_probes_ir,
        num_probes_ig,
        num_probes_cg,
        num_probes_ch,
        num_probes_rs,
        num_na_mg,
        num_na_mr,
        num_na_ug,
        num_na_ur,
        num_dtna,
        frac_dtna,
        num_dt,
        frac_dt,
        num_dt_masked,
        frac_dt_masked,
        num_dt_cg,
        frac_dt_cg,
        num_dt_ch,
        frac_dt_ch,
        num_dt_rs,
        frac_dt_rs,
        mean_ii_g,
        mean_ii_r,
        median_ii_g,
        median_ii_r,
        mean_ig,
        median_ig,
        mean_ir,
        median_ir,
        num_na_beta,
        frac_na_beta,
        mean_beta,
        median_beta,
        frac_meth,
        frac_unmeth,
    })
}

/// Independent SeSAMe `bisConversionControl` (GCT) calculation over raw Type-I
/// Red (`ProbeChannel::Red`) green-channel (`mg`, `ug`) signals.
///
/// Intersects `ext_c_ids` and `ext_t_ids` against `assay.probe_ids()`, ignores
/// probe masks, omits missing `mg`/`ug` intensities within each mean, and
/// returns `mean_c / mean_t` (or `f64::NAN` if either pool is empty or `mean_t == 0.0`).
pub fn bis_conversion_control(
    assay: &PreprocessedAssay,
    ext_c_ids: &[&str],
    ext_t_ids: &[&str],
) -> f64 {
    let c_set: HashSet<&str> = ext_c_ids.iter().copied().collect();
    let t_set: HashSet<&str> = ext_t_ids.iter().copied().collect();

    let mut sum_c = 0.0_f64;
    let mut count_c = 0usize;
    let mut sum_t = 0.0_f64;
    let mut count_t = 0usize;

    for (id, probe) in assay.probe_ids().iter().zip(assay.probes().iter()) {
        if probe.manifest_channel != ProbeChannel::Red {
            continue;
        }
        let id_str = id.as_str();
        if c_set.contains(id_str) {
            if let Some(mg) = probe.mg {
                sum_c += f64::from(mg);
                count_c += 1;
            }
            if let Some(ug) = probe.ug {
                sum_c += f64::from(ug);
                count_c += 1;
            }
        }
        if t_set.contains(id_str) {
            if let Some(mg) = probe.mg {
                sum_t += f64::from(mg);
                count_t += 1;
            }
            if let Some(ug) = probe.ug {
                sum_t += f64::from(ug);
                count_t += 1;
            }
        }
    }

    if count_c == 0 || count_t == 0 {
        return f64::NAN;
    }
    let mean_c = sum_c / (count_c as f64);
    let mean_t = sum_t / (count_t as f64);
    if !mean_c.is_finite() || !mean_t.is_finite() || mean_t == 0.0 {
        return f64::NAN;
    }
    mean_c / mean_t
}

fn format_sig_g(v: f64, sig_digits: usize) -> String {
    if !v.is_finite() {
        return "NA".to_string();
    }
    if v == 0.0 {
        return "0".to_string();
    }
    let sign = if v.is_sign_negative() { "-" } else { "" };
    let abs_v = v.abs();
    let prec = sig_digits.saturating_sub(1);
    let sci = format!("{abs_v:.prec$e}");
    let (mantissa, exp_str) = sci
        .split_once('e')
        .expect("scientific notation always includes exponent");
    let exp: isize = exp_str.parse().expect("exponent is valid integer");
    let digits: String = mantissa.chars().filter(|&c| c != '.').collect();

    if (-4..sig_digits as isize).contains(&exp) {
        if exp >= 0 {
            let int_len = (exp as usize) + 1;
            let int_part = &digits[..int_len];
            let frac_part = digits[int_len..].trim_end_matches('0');
            if frac_part.is_empty() {
                format!("{sign}{int_part}")
            } else {
                format!("{sign}{int_part}.{frac_part}")
            }
        } else {
            let zeros = "0".repeat((-exp - 1) as usize);
            let frac = format!("{zeros}{digits}");
            let frac = frac.trim_end_matches('0');
            format!("{sign}0.{frac}")
        }
    } else {
        let first = &digits[..1];
        let rest = digits[1..].trim_end_matches('0');
        let exp_sign = if exp < 0 { '-' } else { '+' };
        let exp_abs = exp.unsigned_abs();
        if rest.is_empty() {
            format!("{sign}{first}e{exp_sign}{exp_abs:02}")
        } else {
            format!("{sign}{first}.{rest}e{exp_sign}{exp_abs:02}")
        }
    }
}

/// Format a QC scalar to 10 significant digits (`%.10g` semantics), returning
/// `"NA"` for non-finite values.
pub fn format_qc_sig10(v: f64) -> String {
    format_sig_g(v, 10)
}

/// Cast a p-value to IEEE binary32 (`f32`) and format to 6 significant digits
/// (`binary32 then %.6g` semantics), returning `"NA"` for non-finite values.
pub fn format_pval_f32(v: f64) -> String {
    if !v.is_finite() {
        return "NA".to_string();
    }
    let f32_val = v as f32;
    if !f32_val.is_finite() {
        return "NA".to_string();
    }
    format_sig_g(f64::from(f32_val), 6)
}
