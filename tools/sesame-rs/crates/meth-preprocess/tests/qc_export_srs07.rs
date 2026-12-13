//! Known-answer and fail-closed tests for SRS-07 QC, bisulfite conversion
//! control, formatting, `.cg` / flag serialization, `limma_m_value_exchange`,
//! and `run_qcdpb`.

use meth_io::{Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, extract_raw_signals};
use meth_preprocess::{
    ChannelInferenceOptions, DyeBiasMethod, PrepStage, PreprocessError, PreprocessedAssay,
    QcdpbOptions, bis_conversion_control, compute_sample_qc, deserialize_cg_f32_le,
    deserialize_cg_f64_le, deserialize_flags_le, format_pval_f32, format_qc_sig10,
    serialize_cg_f32_le, serialize_cg_f64_le, serialize_flags_le,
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

fn srs07_mixed_raw() -> meth_io::RawAssaySignals {
    // Addresses:
    // 101, 102: cg_g_high (Green M=5000, U=1000; OOB R M=100, U=150)
    // 103, 104: cg_r_low (Red M=500, U=4500; OOB G M=120, U=180)
    // 105, 106: ch_ii_mid (TypeII UG=2500, UR=2500)
    // 107:      rs_r_partial (Red M=3000, U=None; OOB G M=200)
    // 108, 109: ch_ii_qmask (TypeII UG=4000, UR=1000)
    // 110, 111: rs_r_zero (Red M=400, U=400; OOB G M=0, U=0)
    let green_rows = vec![
        (101, 5000, 10, 5),
        (102, 1000, 10, 5),
        (103, 120, 10, 5),
        (104, 180, 10, 5),
        (105, 2500, 10, 5),
        (106, 2500, 10, 5),
        (107, 200, 10, 5),
        (108, 4000, 10, 5),
        (109, 1000, 10, 5),
        (110, 0, 10, 5),
        (111, 0, 10, 5),
    ];
    let red_rows = vec![
        (101, 100, 10, 5),
        (102, 150, 10, 5),
        (103, 500, 10, 5),
        (104, 4500, 10, 5),
        (105, 2500, 10, 5),
        (106, 2500, 10, 5),
        (107, 3000, 10, 5),
        (108, 1000, 10, 5),
        (109, 1000, 10, 5),
        (110, 400, 10, 5),
        (111, 400, 10, 5),
    ];
    let green_bytes = encode_idat(&green_rows);
    let red_bytes = encode_idat(&red_rows);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_g_high".into(),
            channel: ProbeChannel::Green,
            m_address: Some(101),
            u_address: Some(102),
        },
        ProbeSpec {
            probe_id: "cg_r_low".into(),
            channel: ProbeChannel::Red,
            m_address: Some(103),
            u_address: Some(104),
        },
        ProbeSpec {
            probe_id: "ch_ii_mid".into(),
            channel: ProbeChannel::TypeII,
            m_address: None,
            u_address: Some(105),
        },
        ProbeSpec {
            probe_id: "rs_r_partial".into(),
            channel: ProbeChannel::Red,
            m_address: Some(107),
            u_address: None,
        },
        ProbeSpec {
            probe_id: "cg_miss_both".into(),
            channel: ProbeChannel::Green,
            m_address: None,
            u_address: None,
        },
        ProbeSpec {
            probe_id: "ch_ii_qmask".into(),
            channel: ProbeChannel::TypeII,
            m_address: None,
            u_address: Some(108),
        },
        ProbeSpec {
            probe_id: "rs_r_zero".into(),
            channel: ProbeChannel::Red,
            m_address: Some(110),
            u_address: Some(111),
        },
    ])
    .unwrap();
    extract_raw_signals(&green, &red, &manifest, 1).unwrap()
}

fn cg_only_raw() -> meth_io::RawAssaySignals {
    let green_rows = vec![
        (201, 3000, 10, 5),
        (202, 1000, 10, 5),
        (203, 100, 10, 5),
        (204, 150, 10, 5),
    ];
    let red_rows = vec![
        (201, 100, 10, 5),
        (202, 150, 10, 5),
        (203, 3000, 10, 5),
        (204, 1000, 10, 5),
    ];
    let green_bytes = encode_idat(&green_rows);
    let red_bytes = encode_idat(&red_rows);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_1".into(),
            channel: ProbeChannel::Green,
            m_address: Some(201),
            u_address: Some(202),
        },
        ProbeSpec {
            probe_id: "cg_2".into(),
            channel: ProbeChannel::Red,
            m_address: Some(203),
            u_address: Some(204),
        },
    ])
    .unwrap();
    extract_raw_signals(&green, &red, &manifest, 1).unwrap()
}

#[test]
fn compute_sample_qc_enforces_v2_semantics_and_handles_empty_denominators() {
    let raw = srs07_mixed_raw();
    let mut assay = PreprocessedAssay::from_raw(&raw);

    // Invalid thresholds fail closed
    for bad in [0.0, -0.05, 1.01, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert!(matches!(
            compute_sample_qc(&assay, bad),
            Err(PreprocessError::InvalidPvalThreshold(_))
        ));
    }

    // Before pOOBAH, all detection p-values are NaN -> num_dtna == 7, fractions == NaN
    let pre_p = compute_sample_qc(&assay, 0.05).unwrap();
    assert_eq!(pre_p.num_probes, 7);
    assert_eq!(pre_p.num_dtna, 7);
    assert!((pre_p.frac_dtna - 1.0).abs() < 1e-12);
    assert!(pre_p.frac_dt.is_nan());
    assert!(pre_p.frac_dt_masked.is_nan());
    assert!(pre_p.frac_dt_cg.is_nan());
    assert!(pre_p.frac_dt_ch.is_nan());
    assert!(pre_p.frac_dt_rs.is_nan());

    // Apply Q mask to ch_ii_qmask and run pOOBAH(0.5)
    assay.apply_quality_mask_by_ids(&["ch_ii_qmask"]).unwrap();
    assay.detection_poobah(0.5).unwrap();
    let qc = compute_sample_qc(&assay, 0.5).unwrap();

    // Manifest channel counts and prefix counts
    assert_eq!(qc.num_probes, 7);
    assert_eq!(qc.num_probes_ii, 2);
    assert_eq!(qc.num_probes_ir, 3);
    assert_eq!(qc.num_probes_ig, 2);
    assert_eq!(qc.num_probes_cg, 3);
    assert_eq!(qc.num_probes_ch, 2);
    assert_eq!(qc.num_probes_rs, 2);

    // Raw intensity missingness counts across all 7 probes:
    // TypeII probes (2) + cg_miss_both (1) have mg=None, mr=None -> 3 each.
    // rs_r_partial (1) + cg_miss_both (1) have ug=None, ur=None -> 2 each.
    assert_eq!(qc.num_na_mg, 3);
    assert_eq!(qc.num_na_mr, 3);
    assert_eq!(qc.num_na_ug, 2);
    assert_eq!(qc.num_na_ur, 2);

    // Absent-signal cg_miss_both receives p=1.0 (finite!), NOT NaN:
    assert_eq!(assay.detection_pvals()[4], 1.0);
    assert_eq!(qc.num_dtna, 0);
    assert_eq!(qc.frac_dtna, 0.0);

    // Detection outcomes at threshold 0.5:
    // 0 cg_g_high:   OOB G=[0,0,120,180,200], in-band=5000,1000 -> p=0.0 <= 0.5 (unmasked)
    // 1 cg_r_low:    OOB R=[100,150], in-band=500,4500 -> p=0.0 <= 0.5 (unmasked)
    // 2 ch_ii_mid:   ug=2500 > 200, ur=2500 > 150 -> p=0.0 <= 0.5 (unmasked)
    // 3 rs_r_partial: mr=3000 > 150 -> p=0.0 <= 0.5 (unmasked)
    // 4 cg_miss_both: absent signal -> p=1.0 > 0.5 (masked by pOOBAH, counted in overall denom!)
    // 5 ch_ii_qmask: ug=4000, ur=1000 -> p=0.0 <= 0.5 (masked by Q!)
    // 6 rs_r_zero:   mr=400, ur=400 > 150 -> p=0.0 <= 0.5 (unmasked)
    assert_eq!(qc.num_dt, 6);
    assert!((qc.frac_dt - (6.0 / 7.0)).abs() < 1e-12);
    // Unmasked probes are indices 0, 1, 2, 3, 6 (5 probes, all p=0.0 <= 0.5)
    assert_eq!(qc.num_dt_masked, 5);
    assert!((qc.frac_dt_masked - 1.0).abs() < 1e-12);
    // cg: 0 (pass), 1 (pass), 4 (p=1.0 fail) -> 2/3
    assert_eq!(qc.num_dt_cg, 2);
    assert!((qc.frac_dt_cg - (2.0 / 3.0)).abs() < 1e-12);
    // ch: 2 (pass), 5 (pass) -> 2/2
    assert_eq!(qc.num_dt_ch, 2);
    assert!((qc.frac_dt_ch - 1.0).abs() < 1e-12);
    // rs: 3 (pass), 6 (pass) -> 2/2
    assert_eq!(qc.num_dt_rs, 2);
    assert!((qc.frac_dt_rs - 1.0).abs() < 1e-12);

    // Channel intensity summary stats:
    // TypeII G: [2500, 4000] -> mean 3250, median 3250
    // TypeII R: [2500, 1000] -> mean 1750, median 1750
    assert!((qc.mean_ii_g - 3250.0).abs() < 1e-12);
    assert!((qc.median_ii_g - 3250.0).abs() < 1e-12);
    assert!((qc.mean_ii_r - 1750.0).abs() < 1e-12);
    assert!((qc.median_ii_r - 1750.0).abs() < 1e-12);
    // TypeI Green: [5000, 1000] -> mean 3000, median 3000
    assert!((qc.mean_ig - 3000.0).abs() < 1e-12);
    assert!((qc.median_ig - 3000.0).abs() < 1e-12);
    // TypeI Red: [500, 4500, 3000, 400, 400] -> mean 1760, median 500
    assert!((qc.mean_ir - 1760.0).abs() < 1e-12);
    assert!((qc.median_ir - 500.0).abs() < 1e-12);

    // Finite masked betas:
    // 0: 5000/6000 = 5/6 (0.8333.. > 0.7)
    // 1: 500/5000 = 0.1 (< 0.3)
    // 2: 2500/5000 = 0.5
    // 3: NaN (missing U)
    // 4: NaN (missing both + masked)
    // 5: NaN (Q-masked)
    // 6: 400/800 = 0.5
    assert_eq!(qc.num_na_beta, 3);
    assert!((qc.frac_na_beta - (3.0 / 7.0)).abs() < 1e-12);
    let expected_mean_beta = (5.0 / 6.0 + 0.1 + 0.5 + 0.5) / 4.0;
    assert!((qc.mean_beta - expected_mean_beta).abs() < 1e-12);
    assert!((qc.median_beta - 0.5).abs() < 1e-12);
    assert!((qc.frac_meth - 0.25).abs() < 1e-12);
    assert!((qc.frac_unmeth - 0.25).abs() < 1e-12);

    // Empty ch/rs denominators on cg-only fixture return NaN, and all-masked returns NaN
    let mut cg_assay = PreprocessedAssay::from_raw(&cg_only_raw());
    cg_assay.detection_poobah(0.05).unwrap();
    cg_assay.apply_quality_mask(&[true, true]).unwrap();
    let cg_qc = compute_sample_qc(&cg_assay, 0.05).unwrap();
    assert!(cg_qc.frac_dt_ch.is_nan());
    assert!(cg_qc.frac_dt_rs.is_nan());
    assert!(cg_qc.frac_dt_masked.is_nan());
    assert!(cg_qc.mean_ii_g.is_nan());
    assert!(cg_qc.mean_beta.is_nan());
    assert!(cg_qc.median_beta.is_nan());
    assert!(cg_qc.frac_meth.is_nan());
    assert!(cg_qc.frac_unmeth.is_nan());
}

#[test]
fn bis_conversion_control_intersects_raw_infir_ignores_masks_and_omits_missing() {
    let raw = srs07_mixed_raw();
    let mut assay = PreprocessedAssay::from_raw(&raw);
    // Mask a Red probe and run Stage C; GCT must still use raw Type-I Red probes
    // and ignore masks!
    assay.apply_quality_mask_by_ids(&["cg_r_low"]).unwrap();

    // ext_c: cg_r_low (Red: mg=120, ug=180), rs_r_partial (Red: mg=200, ug=None),
    // plus cg_g_high (Green -> MUST be ignored!) and unknown_id (ignored).
    // C values = [120, 180, 200] -> mean_c = 500 / 3
    // ext_t: rs_r_partial (Red: mg=200, ug=None) with ch_ii_mid (TypeII -> ignored).
    // Wait: use two separate C and T sets:
    // C = [cg_r_low] -> mean_c = (120 + 180) / 2 = 150
    // T = [rs_r_partial] -> mean_t = 200 / 1 = 200 (omits None ug!)
    let gct = bis_conversion_control(
        &assay,
        &["cg_r_low", "cg_g_high", "unknown_id"],
        &["rs_r_partial", "ch_ii_mid"],
    );
    assert!((gct - (150.0 / 200.0)).abs() < 1e-12);

    // Empty C or T intersection -> NaN
    assert!(bis_conversion_control(&assay, &["cg_g_high"], &["rs_r_partial"]).is_nan());
    assert!(bis_conversion_control(&assay, &["cg_r_low"], &["ch_ii_mid"]).is_nan());

    // Zero mean_t -> NaN
    assert!(bis_conversion_control(&assay, &["cg_r_low"], &["rs_r_zero"]).is_nan());
}

#[test]
fn formatting_helpers_match_sig10_and_binary32_sig6_specs() {
    assert_eq!(format_qc_sig10(f64::NAN), "NA");
    assert_eq!(format_qc_sig10(f64::INFINITY), "NA");
    assert_eq!(format_qc_sig10(f64::NEG_INFINITY), "NA");
    assert_eq!(format_qc_sig10(0.0), "0");
    assert_eq!(format_qc_sig10(-0.0), "0");
    assert_eq!(format_qc_sig10(1.0), "1");
    assert_eq!(format_qc_sig10(0.05), "0.05");
    assert_eq!(format_qc_sig10(0.0001), "0.0001");
    assert_eq!(format_qc_sig10(0.00009999999999), "9.999999999e-05");
    assert_eq!(format_qc_sig10(1_234_567_890.0), "1234567890");
    assert_eq!(format_qc_sig10(12_345_678_901.0), "1.23456789e+10");
    assert_eq!(format_qc_sig10(-0.12345678901), "-0.123456789");

    assert_eq!(format_pval_f32(f64::NAN), "NA");
    assert_eq!(format_pval_f32(f64::INFINITY), "NA");
    assert_eq!(format_pval_f32(f64::MAX), "NA");
    assert_eq!(format_pval_f32(0.0), "0");
    assert_eq!(format_pval_f32(0.049_999_999), "0.05");
    assert_eq!(format_pval_f32(1.0 / 3.0), "0.333333");
    assert_eq!(format_pval_f32(1e-5), "1e-05");
}

#[test]
fn run_qcdpb_executes_optional_q_and_c_d_p_qc_b_chain() {
    let raw = srs07_mixed_raw();

    // Without Q mask tracks
    let mut no_q = PreprocessedAssay::from_raw(&raw);
    let r_no_q = no_q
        .run_qcdpb(
            &[],
            ChannelInferenceOptions::default(),
            QcdpbOptions {
                dye_bias: DyeBiasMethod::Linear,
                pval_threshold: 0.5,
                noob_offset: 15.0,
            },
        )
        .unwrap();
    assert!(r_no_q.quality_mask.is_none());
    assert_eq!(
        no_q.stages_applied(),
        &[
            PrepStage::InferInfiniumIChannel,
            PrepStage::DyeBiasCorrection,
            PrepStage::DetectionPoobah,
            PrepStage::BackgroundNoob,
        ]
    );
    assert_eq!(r_no_q.sample_qc.num_probes, 7);
    assert_eq!(r_no_q.sample_qc.num_dtna, 0);

    // With Q mask tracks (multi-track union with overlap + unmatched ID)
    let mut with_q = PreprocessedAssay::from_raw(&raw);
    let track1 = ["ch_ii_qmask"];
    let track2 = ["ch_ii_qmask", "unknown_probe"];
    let r_with_q = with_q
        .run_qcdpb(
            &[&track1, &track2],
            ChannelInferenceOptions::default(),
            QcdpbOptions {
                dye_bias: DyeBiasMethod::Nonlinear,
                pval_threshold: 0.5,
                noob_offset: 15.0,
            },
        )
        .unwrap();
    let q_sum = r_with_q.quality_mask.unwrap();
    assert_eq!(q_sum.newly_masked, 1);
    assert_eq!(q_sum.unmatched_mask_ids, 1);
    assert_eq!(
        with_q.stages_applied(),
        &[
            PrepStage::QualityMask,
            PrepStage::InferInfiniumIChannel,
            PrepStage::DyeBiasCorrection,
            PrepStage::DetectionPoobah,
            PrepStage::BackgroundNoob,
        ]
    );
    assert!(with_q.betas()[5].is_nan());
    assert!(with_q.m_values()[5].is_nan());

    // Blank probe ID in mask_tracks fails closed
    let mut bad_q = PreprocessedAssay::from_raw(&raw);
    assert_eq!(
        bad_q.run_qcdpb(
            &[&[" "]],
            ChannelInferenceOptions::default(),
            QcdpbOptions::default()
        ),
        Err(PreprocessError::BlankProbeId)
    );
}

#[test]
fn cg_and_flag_serialization_round_trip_and_fail_closed() {
    let vals = [0.25, f64::NAN, -1.5, 0.875];
    let bytes_f32 = serialize_cg_f32_le(&vals);
    assert_eq!(bytes_f32.len(), 16);
    let decoded_f32 = deserialize_cg_f32_le(&bytes_f32, 4).unwrap();
    assert_eq!(decoded_f32[0], 0.25_f32);
    assert!(decoded_f32[1].is_nan());
    assert_eq!(decoded_f32[2], -1.5_f32);
    assert_eq!(decoded_f32[3], 0.875_f32);

    assert_eq!(
        deserialize_cg_f32_le(&bytes_f32[..12], 4),
        Err(PreprocessError::InvalidExportBytes {
            expected: 16,
            actual: 12
        })
    );
    assert_eq!(
        deserialize_cg_f32_le(&bytes_f32, usize::MAX),
        Err(PreprocessError::InvalidExportBytes {
            expected: usize::MAX,
            actual: 16
        })
    );

    let bytes_f64 = serialize_cg_f64_le(&vals);
    assert_eq!(bytes_f64.len(), 32);
    let decoded_f64 = deserialize_cg_f64_le(&bytes_f64, 4).unwrap();
    assert_eq!(decoded_f64[0], 0.25);
    assert!(decoded_f64[1].is_nan());
    assert_eq!(decoded_f64[2], -1.5);
    assert_eq!(decoded_f64[3], 0.875);
    assert_eq!(
        deserialize_cg_f64_le(&bytes_f64[..24], 4),
        Err(PreprocessError::InvalidExportBytes {
            expected: 32,
            actual: 24
        })
    );

    let flags = [
        CellFlags::MEASURED,
        CellFlags::MEASURED.union(CellFlags::QC_HELD),
        CellFlags::SIGNAL_MISSING.union(CellFlags::FAILED_MEASUREMENT),
        CellFlags::DERIVED_NORMALIZATION,
    ];
    let flag_bytes = serialize_flags_le(&flags);
    assert_eq!(flag_bytes.len(), 16);
    assert_eq!(deserialize_flags_le(&flag_bytes, 4).unwrap(), flags);
    assert_eq!(
        deserialize_flags_le(&flag_bytes[..8], 4),
        Err(PreprocessError::InvalidExportBytes {
            expected: 16,
            actual: 8
        })
    );

    // Unknown higher bit must fail closed with Contract(InvalidFlags)
    let mut bad_flag_bytes = flag_bytes.clone();
    let bad_bits = (1_u32 << 10).to_le_bytes();
    bad_flag_bytes[4..8].copy_from_slice(&bad_bits);
    assert_eq!(
        deserialize_flags_le(&bad_flag_bytes, 4),
        Err(PreprocessError::Contract(ContractError::InvalidFlags))
    );
}

#[test]
fn limma_m_value_exchange_exposes_zero_copy_aligned_views_and_rejects_bad_axes() {
    let raw = srs07_mixed_raw();
    let mut assay = PreprocessedAssay::from_raw(&raw);
    let sample_ids = vec!["sample_01".to_string()];

    // Pre-D/B origin is ObservedCorrected
    let pre = assay.limma_m_value_exchange(&sample_ids).unwrap();
    assert_eq!(pre.origin, ValueOrigin::ObservedCorrected);
    assert_eq!(pre.axes.shape(), (7, 1));
    assert_eq!(pre.matrix.axes(), pre.axes);
    assert_eq!(pre.flags.len(), 7);

    // Post-QCDPB origin is Normalized
    assay
        .run_qcdpb(
            &[&["ch_ii_qmask"]],
            ChannelInferenceOptions::default(),
            QcdpbOptions {
                dye_bias: DyeBiasMethod::Linear,
                pval_threshold: 0.5,
                noob_offset: 15.0,
            },
        )
        .unwrap();
    let post = assay.limma_m_value_exchange(&sample_ids).unwrap();
    assert_eq!(post.origin, ValueOrigin::Normalized);
    assert_eq!(post.matrix.as_slice().len(), 7);
    assert!(post.matrix.get(5, 0).unwrap().is_nan());
    assert!(post.flags[5].contains(CellFlags::QC_HELD));
    assert!(post.flags[0].contains(CellFlags::DERIVED_NORMALIZATION));

    // Fail closed on empty, blank, or multi-sample axis mismatch
    let empty: Vec<String> = Vec::new();
    assert_eq!(
        assay.limma_m_value_exchange(&empty).unwrap_err(),
        PreprocessError::Contract(ContractError::EmptyAxis)
    );
    let blank = vec!["   ".to_string()];
    assert_eq!(
        assay.limma_m_value_exchange(&blank).unwrap_err(),
        PreprocessError::Contract(ContractError::BlankId)
    );
    let two_samples = vec!["s1".to_string(), "s2".to_string()];
    assert_eq!(
        assay.limma_m_value_exchange(&two_samples).unwrap_err(),
        PreprocessError::Contract(ContractError::Shape)
    );
}
