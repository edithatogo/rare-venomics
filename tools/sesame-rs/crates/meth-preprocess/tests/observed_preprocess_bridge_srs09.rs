//! Exercise the typed boundary on actual IDAT -> Q/C/D preprocessing state.

use meth_io::{Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, extract_raw_signals};
use meth_preprocess::exchange::NamedLimmaInput;
use meth_preprocess::{ChannelInferenceOptions, PreprocessedAssay};
use meth_types::{AxesRef, CellFlags, ContractError, DenseRef, ObservationError, ValueOrigin};

fn encode_idat(means: &[u16; 6]) -> Vec<u8> {
    let fields = [
        (1000_u16, 6_u32.to_le_bytes().to_vec()),
        (102, (101_u32..107).flat_map(u32::to_le_bytes).collect()),
        (103, [0_u8; 12].to_vec()),
        (
            104,
            means.iter().flat_map(|mean| mean.to_le_bytes()).collect(),
        ),
        (107, [5_u8; 6].to_vec()),
    ];
    let mut bytes = b"IDAT".to_vec();
    bytes.extend(3_u64.to_le_bytes());
    bytes.extend(5_u32.to_le_bytes());
    let mut offset = 66_u64;
    for (code, value) in &fields {
        bytes.extend(code.to_le_bytes());
        bytes.extend(offset.to_le_bytes());
        offset += value.len() as u64;
    }
    for (_, value) in fields {
        bytes.extend(value);
    }
    bytes
}

fn assay() -> PreprocessedAssay {
    let green_bytes = encode_idat(&[1023, 255, 255, 127, 1, 1]);
    let red_bytes = encode_idat(&[511, 255, 2047, 511, 2, 2]);
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    let manifest = ProbeManifest::try_new(vec![
        ProbeSpec {
            probe_id: "measured_held_TC11".to_owned(),
            channel: ProbeChannel::Green,
            m_address: Some(101),
            u_address: Some(102),
        },
        ProbeSpec {
            probe_id: "measured_eligible".to_owned(),
            channel: ProbeChannel::Red,
            m_address: Some(103),
            u_address: Some(104),
        },
        ProbeSpec {
            probe_id: "channel_failed_finite".to_owned(),
            channel: ProbeChannel::Green,
            m_address: Some(105),
            u_address: Some(106),
        },
    ])
    .unwrap();
    PreprocessedAssay::from_raw(&extract_raw_signals(&green, &red, &manifest, 3).unwrap())
}

#[test]
fn bridge_retains_held_and_failed_finite_observations_with_truthful_origin() {
    let mut assay = assay();
    let samples = ["invented_sample".to_owned()];
    assert_eq!(
        assay.observed_m_value_view(&samples).unwrap().origin(),
        ValueOrigin::ObservedCorrected
    );
    assay.apply_quality_mask(&[true, false, false]).unwrap();
    assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    let source_bits: Vec<_> = assay
        .unmasked_m_values()
        .iter()
        .map(|value| value.to_bits())
        .collect();
    let source_flags = assay.flags().to_vec();
    assert!(source_flags[2].contains(CellFlags::FAILED_MEASUREMENT));
    let view = assay.observed_m_value_view(&samples).unwrap();
    assert_eq!(
        view.values().as_slice().as_ptr(),
        assay.unmasked_m_values().as_ptr()
    );
    assert_eq!(*view.values().get(0, 0).unwrap(), 2.0);
    assert_eq!(*view.values().get(2, 0).unwrap(), 0.0);
    assert!(view.analysis_value(0, 0).unwrap().is_nan());
    assert!(view.analysis_value(2, 0).unwrap().is_nan());
    let coefficient_ids = ["intercept".to_owned()];
    let contrasts = ["mean".to_owned()];
    let design = [1.0];
    let contrast = [1.0];
    let input = NamedLimmaInput::try_new(
        view,
        DenseRef::try_new(
            &design,
            AxesRef::try_new(&samples, &coefficient_ids).unwrap(),
        )
        .unwrap(),
        DenseRef::try_new(
            &contrast,
            AxesRef::try_new(&coefficient_ids, &contrasts).unwrap(),
        )
        .unwrap(),
        None,
    )
    .unwrap();
    let mut sidecar = Vec::new();
    input.write_status_csv(&mut sidecar).unwrap();
    let text = String::from_utf8(sidecar).unwrap();
    assert!(text.contains(
        "\"measured_held_TC11\",\"invented_sample\",2,3,NA,log2_methylation_odds,observed_corrected"
    ));
    assert!(text.contains("\"channel_failed_finite\",\"invented_sample\",0,65,NA,log2_methylation_odds,observed_corrected"));
    assert_eq!(
        assay
            .unmasked_m_values()
            .iter()
            .map(|value| value.to_bits())
            .collect::<Vec<_>>(),
        source_bits
    );
    assert_eq!(assay.flags(), source_flags);
    assay.dye_bias_corr_linear().unwrap();
    assert_eq!(
        assay.observed_m_value_view(&samples).unwrap().origin(),
        ValueOrigin::Normalized
    );
}

#[test]
fn checked_bridge_rejects_invalid_sample_identity() {
    let assay = assay();
    assert_eq!(
        assay.observed_m_value_view(&[" ".to_owned()]).unwrap_err(),
        ObservationError::Contract(ContractError::BlankId)
    );
}
