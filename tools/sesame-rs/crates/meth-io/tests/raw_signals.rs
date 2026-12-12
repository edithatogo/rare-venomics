//! Independent known answers for SRS-02 observed raw signals and raw betas.
use meth_io::{
    Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, RawProbeSignal, SignalError,
    extract_raw_signals, raw_beta,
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

fn green_red_pair() -> (Vec<u8>, Vec<u8>) {
    let green = encode_idat(&[(11, 0, 1, 0), (23, 32768, 256, 3), (41, 65535, 65535, 255)]);
    let red = encode_idat(&[(11, 10, 2, 1), (23, 500, 10, 4), (41, 1000, 15, 5)]);
    (green, red)
}

#[test]
fn raw_beta_matches_pinned_sesame_formula_and_handles_extremes() {
    assert_eq!(raw_beta(Some(0), Some(0)), 0.5);
    assert_eq!(raw_beta(Some(0), Some(1)), 0.5);
    assert_eq!(raw_beta(Some(1), Some(0)), 0.5);
    assert_eq!(raw_beta(Some(100), Some(300)), 0.25);
    assert_eq!(raw_beta(Some(65535), Some(65535)), 0.5);
    assert_eq!(raw_beta(Some(65535), Some(0)), 1.0);
    assert_eq!(raw_beta(Some(0), Some(65535)), 1.0 / 65535.0);
    assert!(raw_beta(None, Some(100)).is_nan());
    assert!(raw_beta(Some(100), None).is_nan());
    assert!(raw_beta(None, None).is_nan());
}

#[test]
fn manifest_validation_rejects_empty_blank_duplicate_zero_and_channel_mismatch() {
    assert_eq!(
        ProbeManifest::try_new(vec![]),
        Err(SignalError::EmptyManifest)
    );
    for blank in ["", " \t"] {
        assert_eq!(
            ProbeManifest::try_new(vec![ProbeSpec {
                probe_id: blank.to_string(),
                m_address: None,
                u_address: Some(11),
                channel: ProbeChannel::TypeII,
            }]),
            Err(SignalError::BlankProbeId)
        );
    }
    assert_eq!(
        ProbeManifest::try_new(vec![
            ProbeSpec {
                probe_id: "cg00000001".to_string(),
                m_address: None,
                u_address: Some(11),
                channel: ProbeChannel::TypeII,
            },
            ProbeSpec {
                probe_id: "cg00000001".to_string(),
                m_address: None,
                u_address: Some(23),
                channel: ProbeChannel::TypeII,
            },
        ]),
        Err(SignalError::DuplicateProbeId)
    );
    assert_eq!(
        ProbeManifest::try_new(vec![ProbeSpec {
            probe_id: "cg_zero_m".to_string(),
            m_address: Some(0),
            u_address: Some(11),
            channel: ProbeChannel::Green,
        }]),
        Err(SignalError::InvalidAddress)
    );
    assert_eq!(
        ProbeManifest::try_new(vec![ProbeSpec {
            probe_id: "cg_zero_u".to_string(),
            m_address: None,
            u_address: Some(0),
            channel: ProbeChannel::TypeII,
        }]),
        Err(SignalError::InvalidAddress)
    );
    assert_eq!(
        ProbeManifest::try_new(vec![ProbeSpec {
            probe_id: "cg_bad_type2".to_string(),
            m_address: Some(11),
            u_address: Some(23),
            channel: ProbeChannel::TypeII,
        }]),
        Err(SignalError::ChannelAddressMismatch)
    );
}

#[test]
fn extracts_type_i_green_red_and_type_ii_with_oob_and_zero_copy_views() {
    let (green_bytes, red_bytes) = green_red_pair();
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_type1_g".to_string(),
            m_address: Some(11),
            u_address: Some(23),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_type1_r".to_string(),
            m_address: Some(41),
            u_address: Some(23),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "cg_type2".to_string(),
            m_address: None,
            u_address: Some(41),
            channel: ProbeChannel::TypeII,
        },
        ProbeSpec {
            probe_id: "cg_absent".to_string(),
            m_address: None,
            u_address: Some(999),
            channel: ProbeChannel::TypeII,
        },
        ProbeSpec {
            probe_id: "cg_partial".to_string(),
            m_address: Some(11),
            u_address: None,
            channel: ProbeChannel::Green,
        },
    ])
    .unwrap();
    assert_eq!(manifest.len(), 5);
    assert!(!manifest.is_empty());
    assert_eq!(manifest.probes().len(), 5);
    assert_eq!(manifest.probe_ids()[0], "cg_type1_g");

    let signals = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
    assert_eq!(signals.origin(), ValueOrigin::ObservedRaw);
    assert_eq!(signals.len(), 5);
    assert!(!signals.is_empty());
    assert_eq!(signals.probe_ids(), manifest.probe_ids());
    assert_eq!(
        signals.rows(),
        &[
            RawProbeSignal {
                channel: ProbeChannel::Green,
                m_signal: Some(0),
                u_signal: Some(32768),
                oob_m: Some(10),
                oob_u: Some(500),
                m_beads: Some(0),
                u_beads: Some(3),
                flags: CellFlags::MEASURED,
            },
            RawProbeSignal {
                channel: ProbeChannel::Red,
                m_signal: Some(1000),
                u_signal: Some(500),
                oob_m: Some(65535),
                oob_u: Some(32768),
                m_beads: Some(5),
                u_beads: Some(4),
                flags: CellFlags::MEASURED,
            },
            RawProbeSignal {
                channel: ProbeChannel::TypeII,
                m_signal: Some(65535),
                u_signal: Some(1000),
                oob_m: None,
                oob_u: None,
                m_beads: Some(255),
                u_beads: Some(5),
                flags: CellFlags::MEASURED,
            },
            RawProbeSignal {
                channel: ProbeChannel::TypeII,
                m_signal: None,
                u_signal: None,
                oob_m: None,
                oob_u: None,
                m_beads: None,
                u_beads: None,
                flags: CellFlags::SIGNAL_MISSING,
            },
            RawProbeSignal {
                channel: ProbeChannel::Green,
                m_signal: Some(0),
                u_signal: None,
                oob_m: Some(10),
                oob_u: None,
                m_beads: Some(0),
                u_beads: None,
                flags: CellFlags::SIGNAL_MISSING,
            },
        ]
    );

    let assay = ["fixture_sample_01".to_string()];
    let beta_view = signals.raw_beta_view(&assay).unwrap();
    let flag_view = signals.flag_view(&assay).unwrap();
    assert_eq!(beta_view.require_same_axes(&flag_view), Ok(()));
    assert_eq!(beta_view.axes(), signals.axes(&assay).unwrap());
    assert!(std::ptr::eq(
        beta_view.as_slice().as_ptr(),
        signals.raw_betas().as_ptr()
    ));
    assert!(std::ptr::eq(
        flag_view.as_slice().as_ptr(),
        signals.flags().as_ptr()
    ));
    assert_eq!(*beta_view.get(0, 0).unwrap(), 1.0 / 32768.0);
    assert_eq!(*beta_view.get(1, 0).unwrap(), 1000.0 / 1500.0);
    assert_eq!(*beta_view.get(2, 0).unwrap(), 65535.0 / 66535.0);
    assert!(beta_view.get(3, 0).unwrap().is_nan());
    assert!(beta_view.get(4, 0).unwrap().is_nan());

    let blank = [" ".to_string()];
    assert_eq!(
        signals.raw_beta_view(&blank).unwrap_err(),
        SignalError::Contract(ContractError::BlankId)
    );
    assert_eq!(
        signals.flag_view(&blank).unwrap_err(),
        SignalError::Contract(ContractError::BlankId)
    );
}

#[test]
fn min_beads_marks_qc_held_without_erasing_raw_intensities_or_betas() {
    let (green_bytes, red_bytes) = green_red_pair();
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_zero_bead".to_string(),
            m_address: Some(11),
            u_address: Some(23),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_four_bead".to_string(),
            m_address: Some(41),
            u_address: Some(23),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "cg_partial_zero_bead".to_string(),
            m_address: Some(11),
            u_address: None,
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_partial_u_low_bead".to_string(),
            m_address: None,
            u_address: Some(11),
            channel: ProbeChannel::Red,
        },
    ])
    .unwrap();

    let min1 = extract_raw_signals(&green, &red, &manifest, 1).unwrap();
    assert_eq!(
        min1.flags()[0],
        CellFlags::MEASURED.union(CellFlags::QC_HELD)
    );
    assert_eq!(min1.rows()[0].m_signal, Some(0));
    assert_eq!(min1.rows()[0].u_signal, Some(32768));
    assert_eq!(min1.raw_betas()[0], 1.0 / 32768.0);
    assert_eq!(min1.flags()[1], CellFlags::MEASURED);
    assert_eq!(
        min1.flags()[2],
        CellFlags::SIGNAL_MISSING.union(CellFlags::QC_HELD)
    );
    assert_eq!(min1.flags()[3], CellFlags::SIGNAL_MISSING);

    let min5 = extract_raw_signals(&green, &red, &manifest, 5).unwrap();
    assert_eq!(
        min5.flags()[1],
        CellFlags::MEASURED.union(CellFlags::QC_HELD)
    );
    assert_eq!(
        min5.flags()[3],
        CellFlags::SIGNAL_MISSING.union(CellFlags::QC_HELD)
    );
}

#[test]
fn missing_signals_do_not_establish_platform_absence() {
    let (green_bytes, red_bytes) = green_red_pair();
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_partial_m_observed".to_string(),
            m_address: Some(11),
            u_address: None,
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "cg_partial_u_observed".to_string(),
            m_address: None,
            u_address: Some(23),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "cg_address_not_received".to_string(),
            m_address: None,
            u_address: Some(999),
            channel: ProbeChannel::TypeII,
        },
        ProbeSpec {
            probe_id: "cg_mapping_unknown".to_string(),
            m_address: None,
            u_address: None,
            channel: ProbeChannel::Green,
        },
    ])
    .unwrap();
    let signals = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
    for (flags, beta) in signals.flags().iter().zip(signals.raw_betas()) {
        assert!(flags.contains(CellFlags::SIGNAL_MISSING));
        assert!(!flags.contains(CellFlags::PROBE_ABSENT));
        assert!(!flags.contains(CellFlags::MEASURED));
        assert!(beta.is_nan());
    }
    assert_eq!(signals.rows()[0].m_signal, Some(0));
    assert_eq!(signals.rows()[1].u_signal, Some(500));
}

#[test]
fn rejects_mismatched_or_reordered_idat_pairs() {
    let (green_bytes, _) = green_red_pair();
    let reordered_red = encode_idat(&[(41, 1000, 15, 5), (23, 500, 10, 4), (11, 10, 2, 1)]);
    let wrong_red = encode_idat(&[(11, 10, 2, 1), (23, 500, 10, 4), (42, 1000, 15, 5)]);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![ProbeSpec {
        probe_id: "cg1".to_string(),
        m_address: None,
        u_address: Some(11),
        channel: ProbeChannel::TypeII,
    }])
    .unwrap();
    for bad_bytes in [&reordered_red, &wrong_red] {
        let bad = Idat::parse(bad_bytes, Limits::default()).unwrap();
        assert_eq!(
            extract_raw_signals(&green, &bad, &manifest, 0).unwrap_err(),
            SignalError::PairMismatch
        );
    }
}

#[test]
fn archived_idat_pair_extracts_exact_known_signals() {
    let fixtures = include_str!("fixtures/archived-idat.tsv");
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
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "cg_archived_t2_11".to_string(),
            m_address: None,
            u_address: Some(11),
            channel: ProbeChannel::TypeII,
        },
        ProbeSpec {
            probe_id: "cg_archived_t1_r".to_string(),
            m_address: Some(23),
            u_address: Some(41),
            channel: ProbeChannel::Red,
        },
    ])
    .unwrap();
    let signals = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
    assert_eq!(signals.raw_betas()[0], 1.0 / 10.0);
    assert_eq!(signals.raw_betas()[1], 500.0 / 1500.0);
}
