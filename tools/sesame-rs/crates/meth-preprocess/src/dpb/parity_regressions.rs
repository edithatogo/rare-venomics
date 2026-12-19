//! Synthetic checks for independently stage-fed D/P/B repairs.
//! The optional R gate consumes actual pinned-source outputs, never a Rust
//! generated expectation. It is deliberately ignored unless explicitly run.

use super::*;
use crate::{PrepStage, PreprocessedProbe};
use std::collections::BTreeSet;

const INPUT: &str = include_str!("../../tests/fixtures/dpb-stage-inputs.tsv");

#[derive(Clone)]
struct Row {
    case: String,
    stage: String,
    threshold: f64,
    offset: f64,
    id: String,
    channel: ProbeChannel,
    mask: bool,
    background: bool,
    negative: bool,
    signals: [Option<f64>; 4],
}

fn number(value: &str) -> Option<f64> {
    if value == "NA" {
        None
    } else {
        let value: f64 = value.parse().expect("numeric fixture cell");
        assert!(value.is_finite() && value >= 0.0);
        Some(value)
    }
}

fn fixture() -> Vec<Row> {
    let mut lines = INPUT.lines();
    assert_eq!(
        lines.next().unwrap(),
        "case\tstage\tthreshold\toffset\tprobe_id\tchannel\tmask\tbackground_excluded\tnegative_control\tmg\tmr\tug\tur"
    );
    let mut identities = BTreeSet::new();
    lines
        .map(|line| {
            let fields: Vec<_> = line.split('\t').collect();
            assert_eq!(fields.len(), 13);
            assert!(identities.insert((fields[0].to_string(), fields[4].to_string())));
            let bit = |text| match text {
                "0" => false,
                "1" => true,
                _ => panic!("invalid fixture boolean"),
            };
            Row {
                case: fields[0].into(),
                stage: fields[1].into(),
                threshold: fields[2].parse().unwrap(),
                offset: fields[3].parse().unwrap(),
                id: fields[4].into(),
                channel: match fields[5] {
                    "G" => ProbeChannel::Green,
                    "R" => ProbeChannel::Red,
                    "2" => ProbeChannel::TypeII,
                    _ => panic!("invalid fixture channel"),
                },
                mask: bit(fields[6]),
                background: bit(fields[7]),
                negative: bit(fields[8]),
                signals: [
                    number(fields[9]),
                    number(fields[10]),
                    number(fields[11]),
                    number(fields[12]),
                ],
            }
        })
        .collect()
}

fn case_rows(name: &str) -> Vec<Row> {
    let rows: Vec<_> = fixture()
        .into_iter()
        .filter(|row| row.case == name)
        .collect();
    assert!(!rows.is_empty(), "unknown fixture case: {name}");
    rows
}

fn assay(rows: &[Row]) -> PreprocessedAssay {
    let count = rows.len();
    // Stage-fed fixtures may contain fractional corrected intensities.
    // They never fabricate fractional values as raw u16 observations.
    let raw = |v: Option<f64>| {
        v.filter(|x| x.fract() == 0.0 && *x <= u16::MAX as f64)
            .map(|x| x as u16)
    };
    let mut answer = PreprocessedAssay {
        probe_ids: rows.iter().map(|row| row.id.clone()).collect(),
        probes: rows
            .iter()
            .map(|row| PreprocessedProbe {
                manifest_channel: row.channel,
                active_channel: Some(row.channel),
                mg: raw(row.signals[0]),
                mr: raw(row.signals[1]),
                ug: raw(row.signals[2]),
                ur: raw(row.signals[3]),
                quality_masked: row.mask,
                channel_failed: false,
                channel_failed_masked: false,
                masked: row.mask,
                flags: if row.mask {
                    CellFlags::QC_HELD
                } else {
                    CellFlags::empty()
                },
            })
            .collect(),
        corr_mg: rows.iter().map(|row| row.signals[0]).collect(),
        corr_mr: rows.iter().map(|row| row.signals[1]).collect(),
        corr_ug: rows.iter().map(|row| row.signals[2]).collect(),
        corr_ur: rows.iter().map(|row| row.signals[3]).collect(),
        detection_pvals: vec![f64::NAN; count],
        poobah_masked: vec![false; count],
        dye_bias_masked: vec![false; count],
        background_excluded: vec![false; count],
        negative_controls: vec![false; count],
        background_selection_explicit: false,
        betas: vec![f64::NAN; count],
        unmasked_betas: vec![f64::NAN; count],
        m_values: vec![f64::NAN; count],
        unmasked_m_values: vec![f64::NAN; count],
        flags: vec![CellFlags::empty(); count],
        stages_applied: Vec::new(),
    };
    let ids: Vec<_> = rows.iter().map(|row| row.id.as_str()).collect();
    let excluded: Vec<_> = rows.iter().map(|row| row.background).collect();
    let negative: Vec<_> = rows.iter().map(|row| row.negative).collect();
    answer
        .configure_background(&ids, &excluded, &negative)
        .unwrap();
    answer.refresh_derived_views();
    answer
}

fn execute(assay: &mut PreprocessedAssay, row: &Row) -> Result<(), PreprocessError> {
    match row.stage.as_str() {
        "D" => assay.dye_bias_corr_nonlinear().map(|_| ()),
        "L" => assay.dye_bias_corr_linear().map(|_| ()),
        "P" => assay.detection_poobah(row.threshold).map(|_| ()),
        "B" => assay.background_noob(row.offset).map(|_| ()),
        _ => panic!("unsupported fixture stage"),
    }
}

fn assert_unchanged(actual: &PreprocessedAssay, before: &PreprocessedAssay) {
    assert_eq!(actual.probes, before.probes);
    assert_eq!(actual.corr_mg, before.corr_mg);
    assert_eq!(actual.corr_mr, before.corr_mr);
    assert_eq!(actual.corr_ug, before.corr_ug);
    assert_eq!(actual.corr_ur, before.corr_ur);
    assert_eq!(actual.flags, before.flags);
    assert_eq!(actual.stages_applied, before.stages_applied);
    assert_eq!(actual.dye_bias_masked, before.dye_bias_masked);
    assert_eq!(actual.poobah_masked, before.poobah_masked);
    for (a, b) in actual.betas.iter().zip(&before.betas) {
        assert_eq!(a.to_bits(), b.to_bits());
    }
}

#[test]
fn symmetric_midpoints_tails_and_raw_immutability_are_analytical() {
    let rows = case_rows("d_midpoint");
    let mut data = assay(&rows);
    let raw_before = data.probes.clone();
    let report = data.dye_bias_corr_nonlinear().unwrap();
    assert_eq!(report.green_count, 4);
    assert_eq!(report.red_count, 4);
    assert_eq!(data.corr_mg[0], Some(3.0));
    assert_eq!(data.corr_ug[0], Some(12.0));
    assert_eq!(data.corr_mr[2], Some(3.0));
    assert_eq!(data.corr_ur[2], Some(12.0));
    assert_eq!(data.corrected_in_band(4), Some((Some(1.5), Some(1.5))));
    assert_eq!(data.corrected_in_band(5), Some((Some(24.0), Some(36.0))));
    assert_eq!(data.unmasked_betas[5], 0.4);
    assert!(data.betas[0].is_nan());
    for (after, before) in data.probes.iter().zip(raw_before) {
        assert_eq!(
            (after.mg, after.mr, after.ug, after.ur),
            (before.mg, before.mr, before.ug, before.ur)
        );
    }
}

#[test]
fn ties_use_average_rank_and_zero_betas_keep_reference_floors() {
    let map = MidpointMap::new(&[1.0, 1.0, 1.0, 4.0], &[0.0, 10.0, 100.0, 1000.0]).unwrap();
    assert_eq!(map.apply(1.0), 5.5);
    assert_eq!(map.apply(0.0), 0.0);
    assert_eq!(map.apply(5.0), 503.0);
    assert_eq!(sesame_beta(Some(0.0), Some(0.0)), 0.5);
    assert_eq!(sesame_beta(Some(0.25), Some(4.0)), 1.0 / 4.25);
    assert!(sesame_beta(None, Some(0.0)).is_nan());
    assert!(corrected_beta(Some(0.0), Some(0.0), 0.0).is_nan());
}

#[test]
fn distortion_guard_has_strict_boundary_and_separate_mask_lineage() {
    let mut equal = assay(&case_rows("d_guard_equal"));
    assert_eq!(equal.rg_distortion(), 10.0);
    let report = equal.dye_bias_corr_nonlinear().unwrap();
    assert_eq!(report.green_failed_masked, 0);
    assert!(equal.dye_bias_masked().iter().all(|held| !held));
    for name in ["d_guard_over", "d_guard_missing", "d_zero"] {
        let mut data = assay(&case_rows(name));
        let before = data.clone();
        let report = data.dye_bias_corr_nonlinear().unwrap();
        assert_eq!(report.probes_scaled, 0);
        assert_eq!(data.corr_mg, before.corr_mg);
        assert_eq!(data.corr_mr, before.corr_mr);
        assert_eq!(data.corr_ug, before.corr_ug);
        assert_eq!(data.corr_ur, before.corr_ur);
        for (idx, probe) in data.probes.iter().enumerate() {
            assert_eq!(
                data.dye_bias_masked[idx],
                probe.active_channel == Some(ProbeChannel::Green)
            );
        }
    }
}

#[test]
fn sparse_prior_boundary_and_threshold_masks_are_exact() {
    let mut data = assay(&case_rows("p_sparse"));
    let report = data.detection_poobah(0.05).unwrap();
    assert!(report.green_used_prior && report.red_used_prior);
    assert_eq!(data.detection_pvals[0], 1.0 - 950.0 / 1000.0);
    assert!(data.poobah_masked[0]); // binary64 1 - .95 is above .05
    assert!(!data.poobah_masked[1]);
    assert_eq!(data.detection_pvals[2], 1.0);
    assert_eq!(data.detection_pvals[3], 1.0);
    assert!(!data.poobah_masked[4]);
    let mut boundary = assay(&case_rows("p_100_101"));
    let report = boundary.detection_poobah(0.05).unwrap();
    assert_eq!(
        (report.green_background_len, report.red_background_len),
        (100, 101)
    );
    assert!(report.green_used_prior);
    assert!(!report.red_used_prior);
    let mut one = assay(&case_rows("p_threshold_one"));
    one.detection_poobah(1.0).unwrap();
    assert_eq!(one.detection_pvals, vec![1.0]);
    assert!(!one.probes[0].masked);
    assert!(one.flags[0].contains(CellFlags::FAILED_MEASUREMENT));
}

#[test]
fn background_selection_is_independent_of_quality_and_axis_checked() {
    let rows = case_rows("p_selection");
    let mut data = assay(&rows);
    let (green, red) = data.background_pools();
    assert_eq!((green.len(), red.len()), (103, 103));
    assert_eq!(green[0], 0.5);
    assert_eq!(red[0], 0.25);
    assert_eq!(green[102], 200.0);
    assert_eq!(red[102], 300.0);
    assert!(!green.contains(&65000.0));
    let mut ids = data.probe_ids.clone();
    ids.swap(0, 1);
    let mask = vec![false; ids.len()];
    assert_eq!(
        data.configure_background(&ids, &mask, &mask),
        Err(PreprocessError::BackgroundAxisMismatch)
    );
    let ids = data.probe_ids.clone();
    assert!(matches!(
        data.configure_background(&ids, &[], &mask),
        Err(PreprocessError::MaskLengthMismatch { .. })
    ));
    data.detection_poobah(0.05).unwrap();
    assert_eq!(
        data.configure_background(&ids, &mask, &mask),
        Err(PreprocessError::BackgroundAlreadyApplied)
    );
}

#[test]
fn noob_sparse_branch_and_degenerate_fits_do_not_mutate_signals() {
    let mut data = assay(&case_rows("b_sparse99"));
    let before = data.clone();
    let summary = data.background_noob(15.0).unwrap();
    assert!(summary.skipped_sparse_background);
    assert_eq!(summary.green_mu, None);
    assert_eq!(summary.probes_corrected, 0);
    assert_eq!(data.corr_mg, before.corr_mg);
    assert_eq!(data.corr_ur, before.corr_ur);
    assert_eq!(data.flags, before.flags);
    assert_eq!(data.stages_applied(), &[PrepStage::BackgroundNoob]);
    for name in ["b_constant_bg", "b_constant_ib", "d_singular"] {
        let rows = case_rows(name);
        let mut data = assay(&rows);
        let before = data.clone();
        assert!(execute(&mut data, &rows[0]).is_err());
        assert_unchanged(&data, &before);
    }
    let mut fitted = assay(&case_rows("b_fit100"));
    let summary = fitted.background_noob(15.0).unwrap();
    assert!(!summary.skipped_sparse_background);
    assert!(summary.green_mu.is_some());
    assert!(summary.green_sigma.unwrap() > 0.0);
    assert!(
        fitted
            .corr_ug
            .iter()
            .flatten()
            .all(|v| v.is_finite() && *v > 15.0)
    );
}

#[test]
fn huber_location_keeps_fixed_mad_and_declared_convergence() {
    let (mu, sigma) = huber_location_scale(&[0.0, 1.0, 2.0, 3.0, 100.0]).unwrap();
    assert_eq!(sigma, 1.4826);
    // Fixed point: 5 mu = 0 + 1 + 2 + 3 + mu + 1.5 * sigma.
    assert!((mu - (6.0 + 1.5 * sigma) / 4.0).abs() < 1e-6 * sigma);
    assert_eq!(
        huber_location_scale(&[2.0; 5]),
        Err(PreprocessError::DegenerateNoobScale)
    );
    let mut data = assay(&case_rows("b_alpha_floor"));
    let fit = data.background_noob(15.0).unwrap();
    assert_eq!(fit.green_alpha, Some(10.0));
    assert_eq!(fit.red_alpha, Some(10.0));
}

#[test]
fn default_qc_denominator_keeps_dye_mask_lineage() {
    let mut data = assay(&case_rows("d_guard_missing"));
    data.dye_bias_corr_nonlinear().unwrap();
    data.detection_poobah(1.0).unwrap();
    let qc = crate::compute_sample_qc(&data, 1.0).unwrap();
    assert_eq!(qc.num_dt, 2);
    assert_eq!(qc.num_dt_masked, 0);
    assert!(qc.frac_dt_masked.is_nan());
    assert_eq!(qc.num_na_beta, 2);
}

#[test]
fn stage_results_are_equivariant_to_row_permutation() {
    for name in ["d_ties", "linear_mean", "p_selection", "b_controls"] {
        let rows = case_rows(name);
        let mut reversed = rows.clone();
        reversed.reverse();
        let mut forward = assay(&rows);
        let mut backward = assay(&reversed);
        execute(&mut forward, &rows[0]).unwrap();
        execute(&mut backward, &reversed[0]).unwrap();
        for idx in 0..rows.len() {
            let reverse_idx = rows.len() - 1 - idx;
            assert_eq!(
                forward.probes[idx].masked,
                backward.probes[reverse_idx].masked
            );
            for (a, b) in [
                (forward.corr_mg[idx], backward.corr_mg[reverse_idx]),
                (forward.corr_mr[idx], backward.corr_mr[reverse_idx]),
                (forward.corr_ug[idx], backward.corr_ug[reverse_idx]),
                (forward.corr_ur[idx], backward.corr_ur[reverse_idx]),
            ] {
                assert_eq!(a, b);
            }
            assert_eq!(
                forward.detection_pvals[idx].to_bits(),
                backward.detection_pvals[reverse_idx].to_bits()
            );
        }
    }
}

#[test]
fn poobah_rerun_never_removes_existing_masks() {
    let mut data = assay(&case_rows("p_sparse"));
    data.detection_poobah(0.05).unwrap();
    let before: Vec<_> = data.probes.iter().map(|probe| probe.masked).collect();
    data.detection_poobah(1.0).unwrap();
    assert_eq!(
        data.probes
            .iter()
            .map(|probe| probe.masked)
            .collect::<Vec<_>>(),
        before
    );
}

#[test]
fn reference_gate_rejects_missingness_and_numeric_corruption() {
    for (actual, expected) in [(0.0, "NA"), (f64::NAN, "0"), (0.1, "0.2")] {
        assert!(
            std::panic::catch_unwind(|| assert_reference(actual, expected, "mutation")).is_err()
        );
    }
}

fn assert_reference(actual: f64, expected: &str, label: &str) {
    if expected == "NA" {
        assert!(actual.is_nan(), "{label}: expected NA, got {actual}");
        return;
    }
    let expected: f64 = expected.parse().expect("reference f64");
    assert!(
        expected.is_finite() && actual.is_finite(),
        "{label}: nonfinite value"
    );
    let delta = (actual - expected).abs();
    assert!(
        delta <= 1e-12 || delta <= 1e-12 * expected.abs(),
        "{label}: actual={actual:.17e}, reference={expected:.17e}, delta={delta:.17e}"
    );
}

#[test]
#[ignore = "requires unchanged pinned R source output from hosted qualification"]
fn stage_fed_pinned_r_oracle() {
    let output = std::env::var("SESAME_STAGE_REFERENCE_OUTPUT")
        .expect("set SESAME_STAGE_REFERENCE_OUTPUT to actual pinned R output");
    let output = std::fs::read_to_string(output).expect("read pinned R stage output");
    let mut lines = output.lines();
    assert_eq!(
        lines.next().unwrap(),
        "case\tstage\tprobe_id\tstatus\tmg\tmr\tug\tur\tmask\tbeta\tunmasked_beta\tdetection_p"
    );
    let reference: Vec<Vec<_>> = lines.map(|line| line.split('\t').collect()).collect();
    let rows = fixture();
    assert_eq!(reference.len(), rows.len(), "complete fixture row coverage");
    let mut start = 0;
    while start < rows.len() {
        let mut end = start + 1;
        while end < rows.len() && rows[end].case == rows[start].case {
            end += 1;
        }
        let case = &rows[start..end];
        let mut data = assay(case);
        let before = data.clone();
        let result = execute(&mut data, &case[0]);
        let expected_error = matches!(
            case[0].case.as_str(),
            "d_singular" | "b_constant_bg" | "b_constant_ib"
        );
        assert_eq!(result.is_err(), expected_error, "{}", case[0].case);
        if expected_error {
            assert_unchanged(&data, &before);
        }
        for (idx, row) in case.iter().enumerate() {
            let expected = &reference[start + idx];
            assert_eq!(expected.len(), 12);
            assert_eq!(expected[0], row.case);
            assert_eq!(expected[1], row.stage);
            assert_eq!(expected[2], row.id);
            assert_eq!(expected[3], if expected_error { "error" } else { "ok" });
            if expected_error {
                continue;
            }
            let label = format!("{}:{}", row.case, row.id);
            for (signal, field) in [
                (data.corr_mg[idx], 4),
                (data.corr_mr[idx], 5),
                (data.corr_ug[idx], 6),
                (data.corr_ur[idx], 7),
            ] {
                assert_reference(signal.unwrap_or(f64::NAN), expected[field], &label);
            }
            assert_eq!(
                if data.probes[idx].masked { "1" } else { "0" },
                expected[8],
                "{label}: mask"
            );
            assert_reference(data.betas[idx], expected[9], &label);
            assert_reference(data.unmasked_betas[idx], expected[10], &label);
            assert_reference(data.detection_pvals[idx], expected[11], &label);
        }
        start = end;
    }
}
