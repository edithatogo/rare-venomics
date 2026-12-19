// SPDX-License-Identifier: GPL-2.0-or-later
#![cfg(feature = "idat")]

use meth_io::{Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, SignalError};
use meth_qc::DetectionCounts;
use meth_qc::array::{
    ArrayError, ControlChannel, ControlSpec, Hm450ArrayLayout, MAX_BATCH_ASSAYS, receive_hm450,
    receive_hm450_batch,
};
use meth_types::ContractError;

// Address, mean intensity and bead count for one invented IDAT record.
type IdatRow = (u32, u16, u8);

// Independent bounded v3 byte fixture; the parser remains meth-io's existing API.
fn idat(rows: &[IdatRow], barcode: &str) -> Vec<u8> {
    let mut barcode_bytes = vec![u8::try_from(barcode.len()).unwrap()];
    barcode_bytes.extend(barcode.bytes());
    let fields: Vec<(u16, Vec<u8>)> = vec![
        (
            1000,
            u32::try_from(rows.len()).unwrap().to_le_bytes().to_vec(),
        ),
        (
            102,
            rows.iter().flat_map(|row| row.0.to_le_bytes()).collect(),
        ),
        (103, vec![0; 2 * rows.len()]),
        (
            104,
            rows.iter().flat_map(|row| row.1.to_le_bytes()).collect(),
        ),
        (107, rows.iter().map(|row| row.2).collect()),
        (402, barcode_bytes),
    ];
    let mut bytes = b"IDAT".to_vec();
    bytes.extend(3_u64.to_le_bytes());
    bytes.extend(u32::try_from(fields.len()).unwrap().to_le_bytes());
    let mut offset = 16 + 10 * fields.len();
    for (code, value) in &fields {
        bytes.extend(code.to_le_bytes());
        bytes.extend(u64::try_from(offset).unwrap().to_le_bytes());
        offset += value.len();
    }
    for (_, value) in fields {
        bytes.extend(value);
    }
    bytes
}

fn probes() -> Vec<ProbeSpec> {
    vec![
        ProbeSpec {
            probe_id: "invented-green".into(),
            m_address: Some(11),
            u_address: Some(12),
            channel: ProbeChannel::Green,
        },
        ProbeSpec {
            probe_id: "invented-red".into(),
            m_address: Some(21),
            u_address: Some(22),
            channel: ProbeChannel::Red,
        },
        ProbeSpec {
            probe_id: "invented-type-ii".into(),
            m_address: None,
            u_address: Some(31),
            channel: ProbeChannel::TypeII,
        },
    ]
}

fn controls() -> Vec<ControlSpec> {
    let names = [
        "NP (C)",
        "NP (G)",
        "NP (A)",
        "NP (T)",
        "BS Conversion I-C1",
        "BS Conversion I-C2",
        "BS Conversion I-C3",
        "BS Conversion I-C4",
        "BS Conversion I-C5",
        "BS Conversion I-C6",
        "Hyb High",
        "Hyb Low",
        "Negative 1",
        "Negative 2",
        "Negative 3",
    ];
    names
        .iter()
        .enumerate()
        .map(|(index, name)| ControlSpec {
            address: 100 + u32::try_from(index).unwrap(),
            kind: match index {
                0..=3 => "NON-POLYMORPHIC",
                4..=9 => "BISULFITE CONVERSION I",
                10..=11 => "HYBRIDIZATION",
                _ => "NEGATIVE",
            }
            .into(),
            extended_type: (*name).into(),
            channel: match index {
                2..=3 | 7..=9 => ControlChannel::Red,
                12..=14 => ControlChannel::Unspecified,
                _ => ControlChannel::Green,
            },
        })
        .collect()
}

fn layout() -> Hm450ArrayLayout {
    Hm450ArrayLayout::try_new(ProbeManifest::try_new(probes()).unwrap(), controls()).unwrap()
}

fn rows() -> (Vec<IdatRow>, Vec<IdatRow>) {
    let mut green = vec![
        (11, 1024, 0),
        (12, 4096, 0),
        (21, 1, 0),
        (22, 1, 0),
        (31, 8192, 0),
    ];
    let mut red = vec![
        (11, 1, 0),
        (12, 1, 0),
        (21, 2048, 0),
        (22, 8192, 0),
        (31, 16384, 0),
    ];
    let green_values = [
        1024, 4096, 1, 1, 4096, 8192, 16384, 1, 1, 1, 8192, 16384, 50, 100, 150,
    ];
    let red_values = [
        1, 1, 8192, 2048, 1, 1, 1, 2048, 4096, 8192, 1, 1, 50, 100, 150,
    ];
    for index in 0..15 {
        let address = 100 + u32::try_from(index).unwrap();
        green.push((address, green_values[index], 0));
        red.push((address, red_values[index], 0));
    }
    (green, red)
}

fn receive(
    green_rows: &[IdatRow],
    red_rows: &[IdatRow],
    layout: &Hm450ArrayLayout,
) -> Result<meth_qc::array::Hm450ArrayResult, ArrayError> {
    let green_bytes = idat(green_rows, "invented-pair");
    let red_bytes = idat(red_rows, "invented-pair");
    let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
    let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
    receive_hm450(&green, &red, layout)
}

#[test]
fn complete_native_family_has_known_values_and_ignores_bead_filtering() {
    let (green, red) = rows();
    let result = receive(&green, &red, &layout()).unwrap();
    assert_eq!(result.mu_medians(), [2048.0, 8192.0]);
    assert_eq!(result.summary().values(), [12.0, 11.5, 12.5, 13.5, 1.0]);
    assert_eq!(
        result.summary().flagged(),
        [false, true, true, false, false]
    );
    assert_eq!(result.detection().probabilities(), &[Some(0.0); 3]);
    assert_eq!(
        result.summary().detection(),
        DetectionCounts {
            total: 3,
            passing: 3,
            missing: 0
        }
    );
    assert_eq!(result.signals().len(), 3);
    let mut more_beads = green.clone();
    for row in &mut more_beads {
        row.2 = 255;
    }
    assert_eq!(
        result.summary(),
        receive(&more_beads, &red, &layout()).unwrap().summary()
    );
}

#[test]
fn zeros_missing_required_addresses_and_missing_medians_remain_distinct() {
    let (mut green, mut red) = rows();
    green[0].1 = 0;
    let result = receive(&green, &red, &layout()).unwrap();
    assert_eq!(result.mu_medians(), [5120.0, 8192.0]);
    assert_eq!(
        result.detection().probabilities(),
        &[None, Some(0.0), Some(0.0)]
    );
    assert_eq!(
        result.summary().detection(),
        DetectionCounts {
            total: 3,
            passing: 2,
            missing: 1
        }
    );
    assert_eq!(result.summary().values()[4], 2.0 / 3.0);
    red[2].1 = 0;
    green[4].1 = 0;
    assert_eq!(
        receive(&green, &red, &layout()).unwrap_err(),
        ArrayError::MissingMuMedian
    );
    let (mut green, red) = rows();
    green.iter_mut().find(|row| row.0 == 100).unwrap().1 = 0;
    assert_eq!(
        receive(&green, &red, &layout()).unwrap_err(),
        ArrayError::MissingSelectedControl { index: 0 }
    );
    let mut incomplete = probes();
    incomplete[0].m_address = None;
    assert_eq!(
        Hm450ArrayLayout::try_new(ProbeManifest::try_new(incomplete).unwrap(), controls())
            .unwrap_err(),
        ArrayError::IncompleteProbeMapping { index: 0 }
    );
    let mut absent = probes();
    absent[0].m_address = Some(999_999);
    let absent_layout =
        Hm450ArrayLayout::try_new(ProbeManifest::try_new(absent).unwrap(), controls()).unwrap();
    let (green, red) = rows();
    assert_eq!(
        receive(&green, &red, &absent_layout).unwrap_err(),
        ArrayError::MissingProbeAddress { index: 0 }
    );
    let mut absent_controls = controls();
    absent_controls[12].address = 999_999;
    let absent_layout =
        Hm450ArrayLayout::try_new(ProbeManifest::try_new(probes()).unwrap(), absent_controls)
            .unwrap();
    assert_eq!(
        receive(&green, &red, &absent_layout).unwrap_err(),
        ArrayError::MissingControlAddress { index: 12 }
    );
    let mut unused = controls();
    unused.push(ControlSpec {
        address: 999_999,
        kind: "NORM_A".into(),
        extended_type: "unused annotation".into(),
        channel: ControlChannel::Unspecified,
    });
    let unused_layout =
        Hm450ArrayLayout::try_new(ProbeManifest::try_new(probes()).unwrap(), unused).unwrap();
    assert_eq!(
        receive(&green, &red, &unused_layout).unwrap().summary(),
        receive(&green, &red, &layout()).unwrap().summary()
    );
}

#[test]
fn manifest_control_and_paired_record_permutations_preserve_identity() {
    let (mut green, mut red) = rows();
    let reference = receive(&green, &red, &layout()).unwrap();
    let mut annotation = probes();
    annotation.reverse();
    let mut control_annotation = controls();
    control_annotation.rotate_left(7);
    let layout = Hm450ArrayLayout::try_new(
        ProbeManifest::try_new(annotation).unwrap(),
        control_annotation,
    )
    .unwrap();
    green.reverse();
    red.reverse();
    let result = receive(&green, &red, &layout).unwrap();
    assert!(reference.signals().iter().rev().eq(result.signals()));
    assert_eq!(reference.summary(), result.summary());
    red.rotate_left(1);
    assert_eq!(
        receive(&green, &red, &layout).unwrap_err(),
        ArrayError::Signals(SignalError::PairMismatch)
    );
}

#[test]
fn malformed_control_names_cardinality_channels_and_addresses_are_rejected() {
    for (index, expected) in [
        (0, ArrayError::ControlIdentity),
        (1, ArrayError::ControlIdentity),
        (2, ArrayError::ControlSelection),
        (3, ArrayError::ControlChannel),
        (4, ArrayError::ControlSelection),
        (5, ArrayError::MissingNegativeControls),
        (6, ArrayError::ControlIdentity),
    ] {
        let mut input = controls();
        match index {
            0 => input[0].address = 0,
            1 => input[1].address = input[0].address,
            2 => input[3].extended_type = "NP (C)".into(),
            3 => input[0].channel = ControlChannel::Red,
            4 => input[4].extended_type = "BS Conversion I-C1-C2".into(),
            5 => input.retain(|control| control.kind != "NEGATIVE"),
            _ => input[0].kind = " ".into(),
        }
        assert_eq!(
            Hm450ArrayLayout::try_new(ProbeManifest::try_new(probes()).unwrap(), input)
                .unwrap_err(),
            expected
        );
        assert!(!expected.to_string().is_empty());
    }
    for omitted in 0..12 {
        let mut input = controls();
        input.remove(omitted);
        assert_eq!(
            Hm450ArrayLayout::try_new(ProbeManifest::try_new(probes()).unwrap(), input)
                .unwrap_err(),
            ArrayError::ControlSelection
        );
    }
}

#[test]
fn atomic_batch_retains_distinct_assays_and_exact_column_major_axes() {
    let (green_rows, red_rows) = rows();
    let doubled_green: Vec<_> = green_rows.iter().map(|&(a, v, b)| (a, 2 * v, b)).collect();
    let doubled_red: Vec<_> = red_rows.iter().map(|&(a, v, b)| (a, 2 * v, b)).collect();
    let original_green = idat(&green_rows, "pair-a");
    let original_red = idat(&red_rows, "pair-a");
    let second_green = idat(&doubled_green, "pair-b");
    let second_red = idat(&doubled_red, "pair-b");
    let first_g = Idat::parse(&original_green, Limits::default()).unwrap();
    let first_r = Idat::parse(&original_red, Limits::default()).unwrap();
    let second_g = Idat::parse(&second_green, Limits::default()).unwrap();
    let second_r = Idat::parse(&second_red, Limits::default()).unwrap();
    let layout = layout();
    let ids = ["assay-z".to_owned(), "assay-a".to_owned()];
    let pairs = [(&first_g, &first_r), (&second_g, &second_r)];
    let batch = receive_hm450_batch(&layout, &ids, &pairs).unwrap();
    assert_eq!(batch.assay_ids(), &ids);
    assert_eq!(batch.probe_ids(), layout.manifest().probe_ids());
    assert_eq!(
        batch.assays()[0].summary().values(),
        [12.0, 11.5, 12.5, 13.5, 1.0]
    );
    assert_eq!(
        batch.assays()[1].summary().values(),
        [13.0, 12.5, 13.5, 14.5, 1.0]
    );
    assert_eq!(
        batch.probabilities_column_major().unwrap(),
        vec![Some(0.0); 6]
    );
    let reverse = receive_hm450_batch(
        &layout,
        &[ids[1].clone(), ids[0].clone()],
        &[pairs[1], pairs[0]],
    )
    .unwrap();
    assert_eq!(batch.assays()[0].summary(), reverse.assays()[1].summary());
    assert_eq!(batch.assays()[1].summary(), reverse.assays()[0].summary());
    assert_eq!(
        receive_hm450_batch(&layout, &[ids[0].clone(), ids[0].clone()], &pairs).unwrap_err(),
        ArrayError::Axes(ContractError::DuplicateId)
    );
    assert_eq!(
        receive_hm450_batch(&layout, &[" ".into(), ids[1].clone()], &pairs).unwrap_err(),
        ArrayError::Axes(ContractError::BlankId)
    );
    assert_eq!(
        receive_hm450_batch(&layout, &[], &[]).unwrap_err(),
        ArrayError::Axes(ContractError::EmptyAxis)
    );
    assert_eq!(
        receive_hm450_batch(&layout, &ids[..1], &pairs).unwrap_err(),
        ArrayError::PairShape
    );
    assert_eq!(
        receive_hm450_batch(&layout, &ids, &[(&first_g, &second_r), pairs[1]]).unwrap_err(),
        ArrayError::PairBarcodeMismatch
    );
    let ids: Vec<_> = (0..=MAX_BATCH_ASSAYS)
        .map(|i| format!("assay-{i}"))
        .collect();
    let pairs = vec![pairs[0]; ids.len()];
    assert_eq!(
        receive_hm450_batch(&layout, &ids, &pairs).unwrap_err(),
        ArrayError::ResourceLimit
    );
}
