//! Known-answer and fail-closed tests for SRS-04 D, P, B, and beta/M-value stages.

use meth_io::{Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, extract_raw_signals};
use meth_preprocess::{
    ChannelInferenceOptions, DyeBiasMethod, PrepStage, PreprocessError, PreprocessedAssay,
    QcdpbOptions, beta_to_m_value, corrected_beta,
};
use meth_types::CellFlags;

fn encode_idat(rows: &[(u32, u16, u16, u8)]) -> Vec<u8> {
    let count = u32::try_from(rows.len()).unwrap();
    let fields: Vec<(u16, Vec<u8>)> = vec![
        (1000, count.to_le_bytes().to_vec()),
        (
            102,
            rows.iter()
                .flat_map(|(a, _, _, _)| a.to_le_bytes())
                .collect(),
        ),
        (
            103,
            rows.iter()
                .flat_map(|(_, _, sd, _)| sd.to_le_bytes())
                .collect(),
        ),
        (
            104,
            rows.iter()
                .flat_map(|(_, m, _, _)| m.to_le_bytes())
                .collect(),
        ),
        (107, rows.iter().map(|(_, _, _, b)| *b).collect()),
    ];
    let mut output = b"IDAT".to_vec();
    output.extend(3_u64.to_le_bytes());
    output.extend(u32::try_from(fields.len()).unwrap().to_le_bytes());
    let mut offset = 16 + fields.len() * 10;
    for (code, value) in &fields {
        output.extend(code.to_le_bytes());
        output.extend(u64::try_from(offset).unwrap().to_le_bytes());
        offset += value.len();
    }
    for (_, value) in &fields {
        output.extend(value);
    }
    output
}

fn fixture_raw(balanced: bool, include_missing: bool) -> meth_io::RawAssaySignals {
    let r_scale = if balanced { 1 } else { 2 };
    let mut green_rows = vec![
        (101, 4000, 10, 5),
        (102, 1000, 10, 5),
        (103, 100, 10, 5),
        (104, 150, 10, 5),
        (105, 3000, 10, 5),
        (106, 1000, 10, 5),
        (107, 90, 10, 5),
        (108, 120, 10, 5),
    ];
    let mut red_rows = vec![
        (101, 100, 10, 5),
        (102, 140, 10, 5),
        (103, 4000 / r_scale, 10, 5),
        (104, 1000 / r_scale, 10, 5),
        (105, 1000 / r_scale, 10, 5),
        (106, 3000 / r_scale, 10, 5),
        (107, 110, 10, 5),
        (108, 130, 10, 5),
    ];
    if include_missing {
        green_rows.push((109, 10, 10, 0));
        red_rows.push((109, 10, 10, 0));
    }
    let green_bytes = encode_idat(&green_rows);
    let red_bytes = encode_idat(&red_rows);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let mut specs = vec![
        ProbeSpec {
            probe_id: "cgG".into(),
            channel: ProbeChannel::Green,
            m_address: Some(101),
            u_address: Some(102),
        },
        ProbeSpec {
            probe_id: "cgR".into(),
            channel: ProbeChannel::Red,
            m_address: Some(103),
            u_address: Some(104),
        },
        ProbeSpec {
            probe_id: "cgII".into(),
            channel: ProbeChannel::TypeII,
            m_address: None,
            u_address: Some(105),
        },
        ProbeSpec {
            probe_id: "cgBg".into(),
            channel: ProbeChannel::Green,
            m_address: Some(107),
            u_address: Some(108),
        },
    ];
    if include_missing {
        specs.push(ProbeSpec {
            probe_id: "cgMiss".into(),
            channel: ProbeChannel::Red,
            m_address: None,
            u_address: None,
        });
    }
    let manifest = ProbeManifest::try_new(specs).unwrap();
    extract_raw_signals(&green, &red, &manifest, 1).unwrap()
}

#[test]
fn linear_and_nonlinear_dye_bias_preserve_raw_and_match_analytical_identities() {
    let raw_bal = fixture_raw(true, false);
    let mut assay_lin = PreprocessedAssay::from_raw(&raw_bal);
    let sum_lin = assay_lin.dye_bias_corr_linear().unwrap();
    assert!((sum_lin.scale_factor - 0.224).abs() < 1e-12);
    assert_eq!(assay_lin.stages_applied(), &[PrepStage::DyeBiasCorrection]);
    assert!(assay_lin.flags()[1].contains(CellFlags::DERIVED_NORMALIZATION));
    // Raw u16 intensities remain untouched
    assert_eq!(assay_lin.probes()[1].mr, Some(4000));

    let raw_skew = fixture_raw(false, false);
    let mut assay_skew = PreprocessedAssay::from_raw(&raw_skew);
    let sum_skew = assay_skew.dye_bias_corr_linear().unwrap();
    assert!((sum_skew.scale_factor - 0.448).abs() < 1e-12);

    let mut assay_nl = PreprocessedAssay::from_raw(&raw_skew);
    let sum_nl = assay_nl.dye_bias_corr_nonlinear().unwrap();
    assert_eq!(sum_nl.method, DyeBiasMethod::Nonlinear);
    let (m_corr, u_corr) = assay_nl.corrected_in_band(1).unwrap();
    assert!(m_corr.unwrap() > u_corr.unwrap());
}

#[test]
fn failed_pipeline_preserves_prior_stages_and_retry_matches_clean_run() {
    let mut clean = PreprocessedAssay::from_raw(&fixture_raw(false, true));
    clean.infer_infinium_i_channel(ChannelInferenceOptions::default());
    let mut retry = clean.clone();
    for options in [
        QcdpbOptions {
            pval_threshold: f64::NAN,
            ..QcdpbOptions::default()
        },
        QcdpbOptions {
            noob_offset: -1.0,
            ..QcdpbOptions::default()
        },
    ] {
        assert!(retry.run_dpb(options).is_err());
        assert_eq!(retry.stages_applied(), clean.stages_applied());
        assert_eq!(retry.flags(), clean.flags());
        assert_eq!(retry.poobah_masked(), clean.poobah_masked());
        for i in 0..clean.len() {
            assert_eq!(retry.corrected_in_band(i), clean.corrected_in_band(i));
            assert_eq!(
                retry.detection_pvals()[i].to_bits(),
                clean.detection_pvals()[i].to_bits()
            );
        }
    }
    clean.run_dpb(QcdpbOptions::default()).unwrap();
    retry.run_dpb(QcdpbOptions::default()).unwrap();
    assert_eq!(retry.stages_applied(), clean.stages_applied());
    for i in 0..clean.len() {
        assert_eq!(retry.betas()[i].to_bits(), clean.betas()[i].to_bits());
        assert_eq!(retry.m_values()[i].to_bits(), clean.m_values()[i].to_bits());
    }
}

#[test]
fn poobah_noob_and_full_qcdpb_pipeline_and_views_succeed() {
    let raw = fixture_raw(false, true);
    let mut assay = PreprocessedAssay::from_raw(&raw);
    assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    let report = assay.run_dpb(QcdpbOptions::default()).unwrap();
    assert_eq!(
        assay.stages_applied(),
        &[
            PrepStage::InferInfiniumIChannel,
            PrepStage::DyeBiasCorrection,
            PrepStage::DetectionPoobah,
            PrepStage::BackgroundNoob,
        ]
    );
    // Strong probes pass pOOBAH (p == 0.0); background & missing probes are masked
    assert!(assay.detection_pvals()[0] <= 0.05);
    assert!(!assay.poobah_masked()[0]);
    assert!(assay.poobah_masked()[3]);
    assert!(assay.poobah_masked()[4]);
    assert_eq!(assay.detection_pvals()[4], 1.0);
    assert!(assay.flags()[4].contains(CellFlags::FAILED_MEASUREMENT));
    assert!(assay.flags()[4].contains(CellFlags::QC_HELD));
    assert_eq!(report.poobah.missing_signal_masked, 1);
    assert!(assay.betas()[3].is_nan());
    assert!(assay.m_values()[3].is_nan());
    assert!(assay.unmasked_betas()[0].is_finite());
    assert!(assay.unmasked_m_values()[0].is_finite());
    assert!(report.noob.skipped_sparse_background);
    assert_eq!(report.noob.probes_corrected, 0);
    assert_eq!(report.noob.green_mu, None);

    let ids = ["S1".to_string()];
    let pval_view = assay.detection_pval_view(&ids).unwrap();
    assert_eq!(pval_view.as_slice().len(), 5);
    assert_eq!(pval_view.as_slice()[4], 1.0);
    assert_eq!(assay.m_value_view(&ids).unwrap().as_slice().len(), 5);
    assert_eq!(
        assay.unmasked_m_value_view(&ids).unwrap().as_slice().len(),
        5
    );
    assert!(assay.corrected_in_band(99).is_none());
}

#[test]
fn analytical_beta_m_value_and_fail_closed_errors() {
    assert!((corrected_beta(Some(30.0), Some(10.0), 0.0) - 0.75).abs() < 1e-12);
    assert!((beta_to_m_value(Some(3.0), Some(1.0), 1.0) - 1.0).abs() < 1e-12);
    assert!(corrected_beta(None, Some(1.0), 0.0).is_nan());
    assert!(corrected_beta(Some(0.0), Some(0.0), 0.0).is_nan());
    assert!(beta_to_m_value(Some(-1.0), Some(1.0), 1.0).is_nan());
    assert!(beta_to_m_value(Some(0.0), Some(0.0), 0.0).is_nan());

    let raw = fixture_raw(true, false);
    let mut assay = PreprocessedAssay::from_raw(&raw);
    assert!(matches!(
        assay.detection_poobah(0.0),
        Err(PreprocessError::InvalidPvalThreshold(_))
    ));
    assert!(matches!(
        assay.detection_poobah(1.5),
        Err(PreprocessError::InvalidPvalThreshold(_))
    ));
    assert!(matches!(
        assay.background_noob(-1.0),
        Err(PreprocessError::InvalidOffset(_))
    ));

    // Type-II-only: P uses the 1:1000 prior; sparse B leaves signals intact.
    let g_bytes = encode_idat(&[(201, 500, 10, 5), (202, 500, 10, 5)]);
    let r_bytes = encode_idat(&[(201, 500, 10, 5), (202, 500, 10, 5)]);
    let g_id = Idat::parse(&g_bytes, Limits::default()).unwrap();
    let r_id = Idat::parse(&r_bytes, Limits::default()).unwrap();
    let man = ProbeManifest::try_new(vec![ProbeSpec {
        probe_id: "cgOnlyII".into(),
        channel: ProbeChannel::TypeII,
        m_address: None,
        u_address: Some(201),
    }])
    .unwrap();
    let raw_ii = extract_raw_signals(&g_id, &r_id, &man, 1).unwrap();
    let mut assay_ii = PreprocessedAssay::from_raw(&raw_ii);
    let detection = assay_ii.detection_poobah(0.05).unwrap();
    assert!(detection.green_used_prior && detection.red_used_prior);
    assert_eq!(assay_ii.detection_pvals(), &[0.5]);
    let before = assay_ii.corrected_in_band(0);
    let background = assay_ii.background_noob(15.0).unwrap();
    assert!(background.skipped_sparse_background);
    assert_eq!(assay_ii.corrected_in_band(0), before);

    // Green-only assay lacks Red norm controls -> EmptyNormControls on D
    let man_g = ProbeManifest::try_new(vec![ProbeSpec {
        probe_id: "cgOnlyG".into(),
        channel: ProbeChannel::Green,
        m_address: Some(201),
        u_address: Some(202),
    }])
    .unwrap();
    let raw_g = extract_raw_signals(&g_id, &r_id, &man_g, 1).unwrap();
    let mut assay_g = PreprocessedAssay::from_raw(&raw_g);
    assert_eq!(
        assay_g.dye_bias_corr_linear(),
        Err(PreprocessError::EmptyNormControls)
    );
    let guard = assay_g.dye_bias_corr_nonlinear().unwrap();
    assert_eq!(guard.green_failed_masked, 1);
    assert_eq!(guard.probes_scaled, 0);
    assert_eq!(assay_g.dye_bias_masked(), &[true]);
}

#[test]
fn absent_signal_reports_pval_one_and_sparse_noob_preserves_low_intensity() {
    let g_bytes = encode_idat(&[
        (101, 4000, 10, 5),
        (102, 1000, 10, 5),
        (103, 50, 10, 5),
        (104, 5, 10, 5),
    ]);
    let r_bytes = encode_idat(&[
        (101, 50, 10, 5),
        (102, 60, 10, 5),
        (103, 4000, 10, 5),
        (104, 5, 10, 5),
    ]);
    let g_id = Idat::parse(&g_bytes, Limits::default()).unwrap();
    let r_id = Idat::parse(&r_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cgG".into(),
            channel: ProbeChannel::Green,
            m_address: Some(101),
            u_address: Some(102),
        },
        ProbeSpec {
            probe_id: "cgR".into(),
            channel: ProbeChannel::Red,
            m_address: Some(103),
            u_address: Some(103),
        },
        ProbeSpec {
            probe_id: "cgMissG".into(),
            channel: ProbeChannel::Green,
            m_address: None,
            u_address: None,
        },
        ProbeSpec {
            probe_id: "cgMissII".into(),
            channel: ProbeChannel::TypeII,
            m_address: None,
            u_address: None,
        },
        ProbeSpec {
            probe_id: "cgLowII".into(),
            channel: ProbeChannel::TypeII,
            m_address: None,
            u_address: Some(104),
        },
    ])
    .unwrap();
    let raw = extract_raw_signals(&g_id, &r_id, &manifest, 1).unwrap();
    let mut assay = PreprocessedAssay::from_raw(&raw);
    let poobah = assay.detection_poobah(0.05).unwrap();
    assert_eq!(poobah.missing_signal_masked, 2);
    assert_eq!(assay.detection_pvals()[2], 1.0);
    assert_eq!(assay.detection_pvals()[3], 1.0);
    assert!(assay.flags()[2].contains(CellFlags::FAILED_MEASUREMENT));
    assert!(assay.flags()[3].contains(CellFlags::FAILED_MEASUREMENT));
    let summary = assay.background_noob(15.0).unwrap();
    assert!(summary.skipped_sparse_background);
    let (_, u_low) = assay.corrected_in_band(4).unwrap();
    assert_eq!(u_low, Some(5.0));
}

#[test]
fn poobah_evaluates_both_color_channels_and_retains_opposite_channel_signals() {
    let g_bytes = encode_idat(&[
        (101, 4000, 10, 5),
        (102, 1000, 10, 5),
        (103, 100, 10, 5),
        (104, 150, 10, 5),
        (105, 85, 10, 5),
        (106, 4800, 10, 5),
        (107, 80, 10, 5),
        (108, 90, 10, 5),
        (109, 4800, 10, 5),
        (110, 120, 10, 5),
    ]);
    let r_bytes = encode_idat(&[
        (101, 100, 10, 5),
        (102, 140, 10, 5),
        (103, 4000, 10, 5),
        (104, 1000, 10, 5),
        (105, 4700, 10, 5),
        (106, 85, 10, 5),
        (107, 4700, 10, 5),
        (108, 120, 10, 5),
        (109, 80, 10, 5),
        (110, 90, 10, 5),
    ]);
    let g_id = Idat::parse(&g_bytes, Limits::default()).unwrap();
    let r_id = Idat::parse(&r_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cgG".into(),
            channel: ProbeChannel::Green,
            m_address: Some(101),
            u_address: Some(102),
        },
        ProbeSpec {
            probe_id: "cgR".into(),
            channel: ProbeChannel::Red,
            m_address: Some(103),
            u_address: Some(104),
        },
        // Type-I Green with weak Green (80, 90) and strong opposite-channel Red (4700)
        ProbeSpec {
            probe_id: "cgGWeakStrongR".into(),
            channel: ProbeChannel::Green,
            m_address: Some(107),
            u_address: Some(108),
        },
        // Type-I Red with weak Red (80, 90) and strong opposite-channel Green (4800)
        ProbeSpec {
            probe_id: "cgRWeakStrongG".into(),
            channel: ProbeChannel::Red,
            m_address: Some(109),
            u_address: Some(110),
        },
        // Single-address Type-I Green with weak Green (85) and strong Red (4700)
        ProbeSpec {
            probe_id: "cgGSingleM".into(),
            channel: ProbeChannel::Green,
            m_address: Some(105),
            u_address: None,
        },
        // Single-address Type-I Red with weak Red (85) and strong Green (4800)
        ProbeSpec {
            probe_id: "cgRSingleU".into(),
            channel: ProbeChannel::Red,
            m_address: None,
            u_address: Some(106),
        },
    ])
    .unwrap();
    let raw = extract_raw_signals(&g_id, &r_id, &manifest, 1).unwrap();
    let mut assay = PreprocessedAssay::from_raw(&raw);
    let poobah = assay.detection_poobah(0.05).unwrap();
    assert_eq!(poobah.missing_signal_masked, 0);
    // All four opposite-channel / single-address probes pass via the strong channel.
    for idx in [2, 3, 4, 5] {
        assert_eq!(assay.detection_pvals()[idx], 0.0);
        assert!(!assay.poobah_masked()[idx]);
        assert!(!assay.flags()[idx].contains(CellFlags::FAILED_MEASUREMENT));
    }
}

#[test]
fn poobah_masks_only_above_the_threshold_on_the_raw_background_probe() {
    let raw = fixture_raw(true, false);
    // cgBg has green maximum 120 and red maximum 130. Both small pools
    // use the 1..=1000 prior. The smaller upper tail is the red one.
    let p = 1.0_f64 - 130.0 / 1000.0;
    for (threshold, masked) in [(p.next_down(), true), (p, false), (p.next_up(), false)] {
        let mut assay = PreprocessedAssay::from_raw(&raw);
        let report = assay.detection_poobah(threshold).unwrap();
        assert!(report.green_used_prior && report.red_used_prior);
        assert_eq!(assay.detection_pvals()[3].to_bits(), p.to_bits());
        assert_eq!(assay.poobah_masked()[3], masked);
        assert_eq!(assay.flags()[3].contains(CellFlags::QC_HELD), masked);
        assert_eq!(report.newly_masked, usize::from(masked));
    }
}
