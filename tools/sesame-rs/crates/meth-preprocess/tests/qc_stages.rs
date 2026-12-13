//! Independent known answers for SRS-03 Q (qualityMask) and C (inferInfiniumIChannel).

use meth_io::{
    Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, extract_raw_signals, raw_beta,
};
use meth_preprocess::{
    ChannelInferenceOptions, PrepStage, PreprocessError, PreprocessedAssay, quantile_type7,
    union_mask_tracks,
};
use meth_types::{CellFlags, ContractError, ValueOrigin};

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

/// Seven-probe synthetic fixture matching the R 4.5.0 mathematical oracle:
/// - p0 (G): strong G (5000, 1000), low R (110, 140) -> stays G
/// - p1 (R): strong R (4000, 2000), low G (100, 150) -> stays R (also Q-masked)
/// - p2 (G): strong R (3500, 1500), low G (120, 180) -> switches G -> R
/// - p3 (R): exact tie max(3000, 1000) == max(3000, 500) -> switches R -> G
/// - p4 (G): low signal G (200, 150) vs R (250, 190), max 250 < bg_max -> failed
/// - p5 (G): missing UR (MG=4000, UG=2000, MR=100, UR=None) -> failed
/// - p6 (TypeII): UG=6000, UR=2000 -> untouched by Stage C
fn seven_probe_raw_assay(min_beads: u8) -> meth_io::RawAssaySignals {
    // Bead addresses:
    // p0: m=101, u=102
    // p1: m=103, u=104
    // p2: m=105, u=106
    // p3: m=107, u=108
    // p4: m=109, u=110
    // p5: m=111, u=112 (u missing from Red by using separate u_address? Wait: both channels share addresses!)
    // To model missing UR on p5 while keeping MG/UG/MR present, we set p5's m_address=111 (present) and
    // give p5 u_address=112 for Green-only? No, paired IDATs share address sets!
    // Instead: put p5 with m_address=111, u_address=None (missing U in both) OR test partial missingness directly!
    // Wait: in paired IDATs, green and red share exact bead address vectors; a manifest probe with
    // u_address=Some(999) (not in IDAT) has UG=None and UR=None, whereas a manifest probe with
    // m_address=Some(111) and u_address=None has MG/MR present and UG/UR missing!
    let green_rows = [
        (101, 5000, 10, 5),
        (102, 1000, 10, 5),
        (103, 100, 10, 5),
        (104, 150, 10, 5),
        (105, 120, 10, 5),
        (106, 180, 10, 5),
        (107, 3000, 10, 5),
        (108, 1000, 10, 5),
        (109, 200, 10, 2),
        (110, 150, 10, 5),
        (111, 4000, 10, 5),
        (112, 6000, 10, 5),
    ];
    let red_rows = [
        (101, 110, 10, 5),
        (102, 140, 10, 5),
        (103, 4000, 10, 5),
        (104, 2000, 10, 5),
        (105, 3500, 10, 5),
        (106, 1500, 10, 5),
        (107, 3000, 10, 5),
        (108, 500, 10, 5),
        (109, 250, 10, 5),
        (110, 190, 10, 5),
        (111, 100, 10, 5),
        (112, 2000, 10, 5),
    ];
    let green_bytes = encode_idat(&green_rows);
    let red_bytes = encode_idat(&red_rows);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_g_stay".to_string(),
            m_address: Some(101),
            u_address: Some(102),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_r_stay_qmask".to_string(),
            m_address: Some(103),
            u_address: Some(104),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "cg_g_to_r".to_string(),
            m_address: Some(105),
            u_address: Some(106),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_r_to_g_tie".to_string(),
            m_address: Some(107),
            u_address: Some(108),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "cg_g_low_fail".to_string(),
            m_address: Some(109),
            u_address: Some(110),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_g_missing_u".to_string(),
            m_address: Some(111),
            u_address: None,
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_type2".to_string(),
            m_address: None,
            u_address: Some(112),
            channel: ProbeChannel::TypeII,
        },
    ])
    .unwrap();
    extract_raw_signals(&green, &red, &manifest, min_beads).unwrap()
}

#[test]
fn quantile_type7_matches_r_reference_and_rejects_invalid_inputs() {
    assert_eq!(quantile_type7(&[], 0.95), None);
    assert_eq!(quantile_type7(&[f64::NAN, f64::INFINITY], 0.95), None);
    assert_eq!(quantile_type7(&[10.0, 20.0], -0.01), None);
    assert_eq!(quantile_type7(&[10.0, 20.0], 1.01), None);
    assert_eq!(quantile_type7(&[10.0, 20.0], f64::NAN), None);

    assert_eq!(quantile_type7(&[42.0], 0.95), Some(42.0));
    assert_eq!(quantile_type7(&[200.0, 100.0], 0.95), Some(195.0));
    assert_eq!(
        quantile_type7(&[50.0, 10.0, 40.0, 20.0, 30.0, f64::NAN], 0.95),
        Some(48.0)
    );
    let one_to_20: Vec<f64> = (1..=20).map(f64::from).collect();
    let q = quantile_type7(&one_to_20, 0.95).unwrap();
    assert!((q - 19.05).abs() <= 1e-12);
    assert_eq!(quantile_type7(&[10.0, 20.0, 30.0], 0.0), Some(10.0));
    assert_eq!(quantile_type7(&[10.0, 20.0, 30.0], 1.0), Some(30.0));
}

#[test]
fn union_mask_tracks_combines_five_tracks_and_rejects_bad_shapes() {
    assert_eq!(
        union_mask_tracks(&[]),
        Err(PreprocessError::EmptyMaskTracks)
    );
    let a = [false, true, false, false];
    let b = [false, false, true, false];
    let c = [false, true, false, false];
    let d = [false, false, false, true];
    let e = [false, false, false, false];
    assert_eq!(
        union_mask_tracks(&[&a, &b, &c, &d, &e]).unwrap(),
        vec![false, true, true, true]
    );
    let short = [false, true];
    assert_eq!(
        union_mask_tracks(&[&a[..], &short[..]]),
        Err(PreprocessError::MaskLengthMismatch {
            expected: 4,
            actual: 2
        })
    );
}

#[test]
fn stage_q_masks_monotonically_without_overwriting_raw_signals_or_flags() {
    let raw = seven_probe_raw_assay(3);
    let mut assay = PreprocessedAssay::from_raw(&raw);
    assert_eq!(assay.origin(), ValueOrigin::ObservedCorrected);
    assert_eq!(assay.len(), 7);
    assert!(!assay.is_empty());
    assert_eq!(assay.probe_ids(), raw.probe_ids());
    assert!(assay.stages_applied().is_empty());

    // Raw 4-channel observations preserved faithfully
    assert_eq!(assay.probes()[0].mg, Some(5000));
    assert_eq!(assay.probes()[0].ug, Some(1000));
    assert_eq!(assay.probes()[0].mr, Some(110));
    assert_eq!(assay.probes()[0].ur, Some(140));
    assert_eq!(assay.probes()[1].mg, Some(100));
    assert_eq!(assay.probes()[1].ug, Some(150));
    assert_eq!(assay.probes()[1].mr, Some(4000));
    assert_eq!(assay.probes()[1].ur, Some(2000));
    assert_eq!(assay.probes()[6].mg, None);
    assert_eq!(assay.probes()[6].mr, None);
    assert_eq!(assay.probes()[6].ug, Some(6000));
    assert_eq!(assay.probes()[6].ur, Some(2000));
    // Low-bead QC_HELD from SRS-02 (p4 has m_beads=2 < 3) is preserved without erasing MEASURED
    assert_eq!(
        assay.flags()[4],
        CellFlags::MEASURED.union(CellFlags::QC_HELD)
    );

    // Reject wrong mask length
    assert_eq!(
        assay.apply_quality_mask(&[false, true]),
        Err(PreprocessError::MaskLengthMismatch {
            expected: 7,
            actual: 2
        })
    );

    // Apply positional Q mask on index 1 and index 5
    let q_summary = assay
        .apply_quality_mask(&[false, true, false, false, false, true, false])
        .unwrap();
    assert_eq!(q_summary.total_probes, 7);
    assert_eq!(q_summary.newly_masked, 2);
    assert_eq!(q_summary.total_masked, 2);
    assert_eq!(q_summary.unmatched_mask_ids, 0);
    assert_eq!(assay.stages_applied(), &[PrepStage::QualityMask]);

    // Masked beta is NaN, unmasked beta and raw signals remain intact
    assert!(assay.betas()[1].is_nan());
    assert_eq!(assay.unmasked_betas()[1], raw_beta(Some(4000), Some(2000)));
    assert_eq!(assay.probes()[1].mr, Some(4000));
    assert_eq!(assay.probes()[1].ur, Some(2000));
    assert!(assay.probes()[1].quality_masked);
    assert!(assay.probes()[1].masked);
    assert_eq!(
        assay.flags()[1],
        CellFlags::MEASURED.union(CellFlags::QC_HELD)
    );
    assert_eq!(
        assay.flags()[5],
        CellFlags::SIGNAL_MISSING.union(CellFlags::QC_HELD)
    );

    // Second Q by probe IDs is monotonic (never unmasks index 1 or 5) and reports unmatched IDs
    assert_eq!(
        assay.apply_quality_mask_by_ids(&[" "]),
        Err(PreprocessError::BlankProbeId)
    );
    let q_by_id = assay
        .apply_quality_mask_by_ids(&["cg_r_stay_qmask", "cg_type2", "cg_not_in_assay"])
        .unwrap();
    assert_eq!(q_by_id.newly_masked, 1);
    assert_eq!(q_by_id.total_masked, 3);
    assert_eq!(q_by_id.unmatched_mask_ids, 1);
    assert!(assay.probes()[1].masked);
    assert!(assay.probes()[5].masked);
    assert!(assay.probes()[6].masked);
    assert!(assay.betas()[6].is_nan());
    assert_eq!(assay.unmasked_betas()[6], raw_beta(Some(6000), Some(2000)));

    // Zero-copy views share exact validated axes
    let sample = ["sample_qc_01".to_string()];
    let beta_view = assay.beta_view(&sample).unwrap();
    let unmasked_view = assay.unmasked_beta_view(&sample).unwrap();
    let flag_view = assay.flag_view(&sample).unwrap();
    assert_eq!(beta_view.require_same_axes(&unmasked_view), Ok(()));
    assert_eq!(beta_view.require_same_axes(&flag_view), Ok(()));
    assert!(std::ptr::eq(
        beta_view.as_slice().as_ptr(),
        assay.betas().as_ptr()
    ));
    assert!(std::ptr::eq(
        unmasked_view.as_slice().as_ptr(),
        assay.unmasked_betas().as_ptr()
    ));
    assert!(std::ptr::eq(
        flag_view.as_slice().as_ptr(),
        assay.flags().as_ptr()
    ));
    assert_eq!(
        assay.beta_view(&[" ".to_string()]).unwrap_err(),
        PreprocessError::Contract(ContractError::BlankId)
    );
    assert_eq!(
        assay.unmasked_beta_view(&[" ".to_string()]).unwrap_err(),
        PreprocessError::Contract(ContractError::BlankId)
    );
    assert_eq!(
        assay.flag_view(&[" ".to_string()]).unwrap_err(),
        PreprocessError::Contract(ContractError::BlankId)
    );
    assert!(!assay.probes()[0].channel_switched());
    assert_eq!(assay.probes()[6].oob_signals(), (None, None));
}

#[test]
fn stage_qc_matches_r_oracle_for_all_switch_and_mask_combinations() {
    let raw = seven_probe_raw_assay(0);
    let qmask = [false, true, false, false, false, false, false];

    // Default options: switch_failed = false, mask_failed = false
    let mut qc_default = PreprocessedAssay::from_raw(&raw);
    qc_default.apply_quality_mask(&qmask).unwrap();
    let c_default = qc_default.infer_infinium_i_channel(ChannelInferenceOptions::default());
    assert_eq!(
        qc_default.stages_applied(),
        &[PrepStage::QualityMask, PrepStage::InferInfiniumIChannel]
    );
    // R 4.5.0 oracle: bg_max = 1875 (within 1e-11), oob_n = 10, failed = 2, R2R=1, G2G=3, R2G=1, G2R=1
    assert!((c_default.bg_max.unwrap() - 1875.0).abs() <= 1e-11);
    assert_eq!(c_default.oob_pool_len, 10);
    assert_eq!(c_default.failed, 2);
    assert_eq!(c_default.newly_masked, 0);
    assert_eq!(c_default.r_to_r, 1);
    assert_eq!(c_default.g_to_g, 3);
    assert_eq!(c_default.r_to_g, 1);
    assert_eq!(c_default.g_to_r, 1);
    assert_eq!(c_default.unresolved, 0);

    let expected_channels = [
        Some(ProbeChannel::Green),
        Some(ProbeChannel::Red),
        Some(ProbeChannel::Red),
        Some(ProbeChannel::Green),
        Some(ProbeChannel::Green),
        Some(ProbeChannel::Green),
        Some(ProbeChannel::TypeII),
    ];
    for (probe, expected) in qc_default.probes().iter().zip(expected_channels) {
        assert_eq!(probe.active_channel, expected);
    }
    // Check switched probes preserve manifest_channel and update in-band/oob and beta
    assert_eq!(qc_default.probes()[2].manifest_channel, ProbeChannel::Green);
    assert!(qc_default.probes()[2].channel_switched());
    assert_eq!(
        qc_default.probes()[2].in_band_signals(),
        (Some(3500), Some(1500))
    );
    assert_eq!(qc_default.probes()[2].oob_signals(), (Some(120), Some(180)));
    assert_eq!(qc_default.betas()[2], raw_beta(Some(3500), Some(1500)));
    // Tie probe p3 switched R -> G
    assert_eq!(qc_default.probes()[3].manifest_channel, ProbeChannel::Red);
    assert!(qc_default.probes()[3].channel_switched());
    assert_eq!(
        qc_default.probes()[3].in_band_signals(),
        (Some(3000), Some(1000))
    );
    assert_eq!(
        qc_default.probes()[3].oob_signals(),
        (Some(3000), Some(500))
    );
    assert_eq!(qc_default.betas()[3], raw_beta(Some(3000), Some(1000)));
    // Failed low-signal p4 reverted to G, flagged FAILED_MEASUREMENT, unmasked because mask_failed=false
    assert!(qc_default.probes()[4].channel_failed);
    assert!(!qc_default.probes()[4].masked);
    assert!(qc_default.flags()[4].contains(CellFlags::FAILED_MEASUREMENT));
    assert!(qc_default.flags()[4].contains(CellFlags::MEASURED));
    assert_eq!(qc_default.betas()[4], raw_beta(Some(200), Some(150)));
    // Q-masked p1 remains masked after C
    assert!(qc_default.probes()[1].masked);
    assert!(qc_default.betas()[1].is_nan());
    assert_eq!(
        qc_default.unmasked_betas()[1],
        raw_beta(Some(4000), Some(2000))
    );

    // switch_failed = false, mask_failed = true
    let mut qc_mask = PreprocessedAssay::from_raw(&raw);
    qc_mask.apply_quality_mask(&qmask).unwrap();
    let c_mask = qc_mask.infer_infinium_i_channel(ChannelInferenceOptions {
        switch_failed: false,
        mask_failed: true,
    });
    assert_eq!(c_mask.newly_masked, 2);
    assert!(qc_mask.probes()[4].channel_failed_masked);
    assert!(qc_mask.probes()[4].masked);
    assert!(qc_mask.betas()[4].is_nan());
    assert_eq!(qc_mask.unmasked_betas()[4], raw_beta(Some(200), Some(150)));
    assert!(qc_mask.flags()[4].contains(CellFlags::QC_HELD));
    assert!(qc_mask.probes()[5].masked);
    assert!(qc_mask.flags()[5].contains(CellFlags::FAILED_MEASUREMENT));
    assert!(qc_mask.flags()[5].contains(CellFlags::QC_HELD));

    // switch_failed = true, mask_failed = false
    let mut qc_switch = PreprocessedAssay::from_raw(&raw);
    qc_switch.apply_quality_mask(&qmask).unwrap();
    let c_switch = qc_switch.infer_infinium_i_channel(ChannelInferenceOptions {
        switch_failed: true,
        mask_failed: false,
    });
    assert_eq!(c_switch.r_to_r, 1);
    assert_eq!(c_switch.g_to_g, 1);
    assert_eq!(c_switch.r_to_g, 1);
    assert_eq!(c_switch.g_to_r, 2);
    assert_eq!(c_switch.unresolved, 1);
    assert_eq!(
        qc_switch.probes()[4].active_channel,
        Some(ProbeChannel::Red)
    );
    assert_eq!(qc_switch.betas()[4], raw_beta(Some(250), Some(190)));
    assert_eq!(qc_switch.probes()[5].active_channel, None);
    assert_eq!(qc_switch.probes()[5].in_band_signals(), (None, None));
    assert_eq!(qc_switch.probes()[5].oob_signals(), (None, None));
    assert!(qc_switch.betas()[5].is_nan());
    assert!(!qc_switch.probes()[5].masked);

    // switch_failed = true, mask_failed = true
    let mut qc_both = PreprocessedAssay::from_raw(&raw);
    qc_both.apply_quality_mask(&qmask).unwrap();
    let c_both = qc_both.infer_infinium_i_channel(ChannelInferenceOptions {
        switch_failed: true,
        mask_failed: true,
    });
    assert_eq!(c_both.g_to_r, 2);
    assert_eq!(c_both.unresolved, 1);
    assert_eq!(c_both.newly_masked, 2);
    assert!(qc_both.probes()[4].masked);
    assert!(qc_both.betas()[4].is_nan());
    assert_eq!(qc_both.unmasked_betas()[4], raw_beta(Some(250), Some(190)));
    assert!(qc_both.probes()[5].masked);

    // Pre-Q-masked failed probe is not double-counted in Stage C newly_masked
    let mut qc_premasked = PreprocessedAssay::from_raw(&raw);
    qc_premasked
        .apply_quality_mask(&[false, true, false, false, true, false, false])
        .unwrap();
    let c_premasked = qc_premasked.infer_infinium_i_channel(ChannelInferenceOptions {
        switch_failed: false,
        mask_failed: true,
    });
    assert_eq!(c_premasked.failed, 2);
    assert_eq!(c_premasked.newly_masked, 1);
}

#[test]
fn channel_inference_exact_bg_boundary_and_degenerate_pools() {
    // Boundary test: two probes with identical OOB = 500 -> bg_max = 500.0
    // Probe A has max(500, 100) == 500.0 (NOT < bg_max -> NOT failed, switches G -> R)
    // Probe B has max(499, 100) == 499.0 (< bg_max -> FAILED, reverts R -> R)
    let green_bytes = encode_idat(&[
        (1, 500, 1, 5),
        (2, 500, 1, 5),
        (3, 100, 1, 5),
        (4, 100, 1, 5),
    ]);
    let red_bytes = encode_idat(&[
        (1, 500, 1, 5),
        (2, 100, 1, 5),
        (3, 499, 1, 5),
        (4, 500, 1, 5),
    ]);
    // Wait: let's make Probe A have red_max=500, grn_max=400 (provisional R, oob G=(400, 400))
    // and Probe B have red_max=400, grn_max=399 (provisional R, oob G=(399, 399))
    // Actually simpler: Probe A (manifest G) has MG=100, UG=100, MR=500, UR=100 -> provisional R, oob G=(100,100)
    // Probe B (manifest R) has MG=500, UG=500, MR=500, UR=100 -> tie -> provisional G, oob R=(500,100)
    // Better yet: uniform OOB = 500 on Probe A & C so bg_max == 500.0 exactly!
    let _ = (green_bytes, red_bytes);

    let g = encode_idat(&[
        (1, 500, 1, 5),
        (2, 500, 1, 5),
        (3, 499, 1, 5),
        (4, 500, 1, 5),
        (5, 498, 1, 5),
        (6, 100, 1, 5),
    ]);
    let r = encode_idat(&[
        (1, 5000, 1, 5),
        (2, 500, 1, 5),
        (3, 500, 1, 5),
        (4, 100, 1, 5),
        (5, 499, 1, 5),
        (6, 100, 1, 5),
    ]);
    // Probe 0 (R): MG=500, UG=500, MR=5000, UR=500 -> prov R, oob G=[500, 500]
    // Probe 1 (G): MG=499, UG=500 -> grn_max=500, MR=500, UR=100 -> red_max=500 -> tie -> prov G, oob R=[500, 100]
    // Probe 2 (G): MG=498, UG=100 -> grn_max=498, MR=499, UR=100 -> red_max=499 -> prov R, oob G=[498, 100]
    // OOB pool = [100, 100, 498, 500, 500, 500] -> q95 = 500.0 EXACTLY!
    // Probe 1 has max(500, 500) = 500 == bg_max -> NOT failed!
    // Probe 2 has max(499, 498) = 499 < bg_max -> FAILED!
    let green = Idat::parse(&g, Limits::default()).unwrap();
    let red = Idat::parse(&r, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "p_anchor".to_string(),
            m_address: Some(1),
            u_address: Some(2),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "p_exact_bg".to_string(),
            m_address: Some(3),
            u_address: Some(4),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "p_below_bg".to_string(),
            m_address: Some(5),
            u_address: Some(6),
            channel: ProbeChannel::Green,
        },
    ])
    .unwrap();
    let raw = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
    let mut assay = PreprocessedAssay::from_raw(&raw);
    let summary = assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    assert_eq!(summary.bg_max, Some(500.0));
    assert_eq!(summary.failed, 1);
    assert!(!assay.probes()[1].channel_failed);
    assert_eq!(assay.probes()[1].active_channel, Some(ProbeChannel::Green)); // switched on tie at exact bg_max
    assert!(assay.probes()[2].channel_failed);
    assert_eq!(assay.probes()[2].active_channel, Some(ProbeChannel::Green)); // reverted because failed

    // Type-II-only assay: zero Type-I probes -> no-op
    let t2_manifest = ProbeManifest::try_new(vec![ProbeSpec {
        probe_id: "p_only_t2".to_string(),
        m_address: None,
        u_address: Some(1),
        channel: ProbeChannel::TypeII,
    }])
    .unwrap();
    let t2_raw = extract_raw_signals(&green, &red, &t2_manifest, 0).unwrap();
    let mut t2_assay = PreprocessedAssay::from_raw(&t2_raw);
    let t2_summary = t2_assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    assert_eq!(t2_summary.bg_max, None);
    assert_eq!(t2_summary.oob_pool_len, 0);
    assert_eq!(t2_summary.failed, 0);
    assert_eq!(
        t2_summary.r_to_r + t2_summary.g_to_g + t2_summary.r_to_g + t2_summary.g_to_r,
        0
    );

    // All-missing Type-I assay: empty OOB pool -> every Type-I probe failed
    let miss_manifest = ProbeManifest::try_new(vec![ProbeSpec {
        probe_id: "p_miss_t1".to_string(),
        m_address: Some(999),
        u_address: Some(998),
        channel: ProbeChannel::Red,
    }])
    .unwrap();
    let miss_raw = extract_raw_signals(&green, &red, &miss_manifest, 0).unwrap();
    let mut miss_assay = PreprocessedAssay::from_raw(&miss_raw);
    let miss_summary = miss_assay.infer_infinium_i_channel(ChannelInferenceOptions {
        switch_failed: false,
        mask_failed: true,
    });
    assert_eq!(miss_summary.bg_max, None);
    assert_eq!(miss_summary.oob_pool_len, 0);
    assert_eq!(miss_summary.failed, 1);
    assert_eq!(miss_summary.newly_masked, 1);
    assert_eq!(miss_summary.r_to_r, 1);
    assert!(miss_assay.probes()[0].masked);
}

#[test]
fn archived_idat_pair_runs_q_then_c_preserving_raw_lineage() {
    let fixtures = include_str!("../../meth-io/tests/fixtures/archived-idat.tsv");
    let decode_case = |target: &str| -> Vec<u8> {
        let hex = fixtures
            .lines()
            .find_map(|line| {
                let mut parts = line.split('\t');
                let name = parts.next()?;
                let _state = parts.next()?;
                let hex = parts.next()?;
                (name == target).then_some(hex)
            })
            .unwrap();
        (0..hex.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
            .collect()
    };
    let green_bytes = decode_case("pair_green.idat");
    let red_bytes = decode_case("pair_red.idat");
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    // In pair_green.idat / pair_red.idat:
    // addr 11: G=0, R=10; addr 23: G=32768, R=500; addr 41: G=65535, R=1000
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_archived_t2".to_string(),
            m_address: None,
            u_address: Some(11),
            channel: ProbeChannel::TypeII,
        },
        ProbeSpec {
            probe_id: "cg_archived_t1_r_switches_g".to_string(),
            m_address: Some(23),
            u_address: Some(41),
            channel: ProbeChannel::Red,
        },
    ])
    .unwrap();
    let raw = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
    assert_eq!(raw.raw_betas()[1], raw_beta(Some(500), Some(1000)));

    let mut assay = PreprocessedAssay::from_raw(&raw);
    assay.apply_quality_mask(&[true, false]).unwrap();
    let c = assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    // Type-I probe has MG=32768, UG=65535 (grn_max=65535) vs MR=500, UR=1000 (red_max=1000)
    // Provisional G -> OOB R=[500, 1000], bg_max = q95([500, 1000]) = 975.0; 65535 >= 975 -> switches R -> G!
    assert_eq!(c.bg_max, Some(975.0));
    assert_eq!(c.r_to_g, 1);
    assert_eq!(assay.probes()[1].active_channel, Some(ProbeChannel::Green));
    assert_eq!(assay.betas()[1], raw_beta(Some(32768), Some(65535)));
    assert!(assay.betas()[0].is_nan());
    assert_eq!(assay.unmasked_betas()[0], raw_beta(Some(0), Some(10)));
}
