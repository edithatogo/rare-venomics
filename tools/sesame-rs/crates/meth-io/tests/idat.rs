//! Independent tiny known answers for the checked IDAT v3 receiving boundary.
use flate2::{Compression, write::GzEncoder};
use meth_io::{Idat, IdatError, Limits, RawRow, decode_input};
use std::borrow::Cow;
use std::io::Write;

fn fields() -> Vec<(u16, Vec<u8>)> {
    vec![
        (1000, 3_u32.to_le_bytes().to_vec()),
        (
            102,
            [11_u32, 23, 41]
                .into_iter()
                .flat_map(u32::to_le_bytes)
                .collect(),
        ),
        (
            103,
            [1_u16, 256, 65535]
                .into_iter()
                .flat_map(u16::to_le_bytes)
                .collect(),
        ),
        (
            104,
            [0_u16, 32768, 65535]
                .into_iter()
                .flat_map(u16::to_le_bytes)
                .collect(),
        ),
        (107, vec![0, 3, 255]),
    ]
}

fn encode(fields: &[(u16, Vec<u8>)], reversed: bool) -> Vec<u8> {
    let mut output = b"IDAT".to_vec();
    output.extend(3_u64.to_le_bytes());
    output.extend(u32::try_from(fields.len()).unwrap().to_le_bytes());
    let mut offset = 16 + fields.len() * 10;
    let mut directory = Vec::new();
    for (code, value) in fields {
        let mut entry = code.to_le_bytes().to_vec();
        entry.extend(u64::try_from(offset).unwrap().to_le_bytes());
        directory.push(entry);
        offset += value.len();
    }
    if reversed {
        directory.reverse();
    }
    output.extend(directory.into_iter().flatten());
    for (_, value) in fields {
        output.extend(value);
    }
    output
}

fn string(value: &[u8]) -> Vec<u8> {
    let mut remaining = value.len();
    let mut result = Vec::new();
    while remaining >= 128 {
        result.push(((remaining & 127) | 128) as u8);
        remaining >>= 7;
    }
    result.push(remaining as u8);
    result.extend(value);
    result
}

#[test]
fn exact_rows_and_unmodified_raw_fields() {
    for reversed in [false, true] {
        let mut fields = fields();
        fields.push((900, vec![0, 255, 1]));
        let data = encode(&fields, reversed);
        let idat = Idat::parse(&data, Limits::default()).unwrap();
        assert_eq!(idat.len(), 3);
        assert_eq!(
            idat.rows().collect::<Vec<_>>(),
            [
                RawRow {
                    address: 11,
                    mean: 0,
                    sd: 1,
                    beads: 0
                },
                RawRow {
                    address: 23,
                    mean: 32768,
                    sd: 256,
                    beads: 3
                },
                RawRow {
                    address: 41,
                    mean: 65535,
                    sd: 65535,
                    beads: 255
                },
            ]
        );
        assert_eq!(idat.field(900), Some(&[0, 255, 1][..]));
        assert_eq!(idat.field(901), None);
        assert_eq!(idat.barcode(), None);
        assert_eq!(idat.run_info(), None);
        assert!(std::ptr::eq(
            idat.field(107).unwrap().as_ptr(),
            data.as_ptr().wrapping_add(data.len() - 6)
        ));
    }
}

#[test]
fn preserves_all_five_metadata_fields_and_non_utf8_bytes() {
    let truth: [[&[u8]; 5]; 2] = [
        [b"t1", b"scan", b"p1", b"c1", b"v1"],
        [b"t2", b"scan", b"\xff", b"c2", b""],
    ];
    for length in [127, 128, 255, 256] {
        let barcode = vec![b'A'; length];
        let mut run = 2_u32.to_le_bytes().to_vec();
        for record in truth {
            for value in record {
                run.extend(string(value));
            }
        }
        let mut fields = fields();
        fields.extend([(402, string(&barcode)), (300, run)]);
        let data = encode(&fields, false);
        let idat = Idat::parse(&data, Limits::default()).unwrap();
        assert_eq!(idat.barcode(), Some(barcode.as_slice()));
        assert_eq!(idat.run_info(), Some(truth.as_slice()));
        assert_eq!(idat.rows().count(), 3);
    }
    let mut fields = fields();
    fields.push((300, 0_u32.to_le_bytes().to_vec()));
    let data = encode(&fields, false);
    assert_eq!(
        Idat::parse(&data, Limits::default()).unwrap().run_info(),
        Some(&[][..])
    );
}

#[test]
fn invalid_directory_and_numeric_shapes_are_held() {
    let original = encode(&fields(), false);
    let limits = Limits::default();
    for n in 0..original.len() {
        assert!(Idat::parse(&original[..n], limits).is_err());
    }
    let mut bad = original.clone();
    bad[0] = b'X';
    assert!(matches!(Idat::parse(&bad, limits), Err(IdatError::Format)));
    bad = original.clone();
    bad[4] = 2;
    assert!(matches!(Idat::parse(&bad, limits), Err(IdatError::Version)));
    for offset in [0_u64, 4, u64::MAX] {
        bad = original.clone();
        bad[18..26].copy_from_slice(&offset.to_le_bytes());
        assert!(Idat::parse(&bad, limits).is_err());
    }
    bad = original.clone();
    let repeated = bad[38..46].to_vec();
    bad[48..56].copy_from_slice(&repeated);
    assert!(Idat::parse(&bad, limits).is_err());
    for missing in [1000, 102, 103, 104, 107] {
        let mut entries = fields();
        entries.retain(|(code, _)| *code != missing);
        assert!(Idat::parse(&encode(&entries, false), limits).is_err());
    }
    let mut entries = fields();
    entries.push(entries[3].clone());
    assert!(matches!(
        Idat::parse(&encode(&entries, false), limits),
        Err(IdatError::DuplicateField)
    ));
    let mut entries = fields();
    entries[1].1[..4].copy_from_slice(&23_u32.to_le_bytes());
    assert!(matches!(
        Idat::parse(&encode(&entries, false), limits),
        Err(IdatError::DuplicateAddress)
    ));
    for count in [0_u32, u32::MAX, 2, 4] {
        let mut entries = fields();
        entries[0].1 = count.to_le_bytes().to_vec();
        assert!(Idat::parse(&encode(&entries, false), limits).is_err());
    }
}

#[test]
fn incomplete_or_unbounded_metadata_is_held() {
    let limits = Limits::default();
    for value in [
        vec![0x80],
        vec![0x80; 20],
        vec![4, b'A'],
        vec![1, b'A', b'B'],
    ] {
        let mut entries = fields();
        entries.push((402, value));
        assert!(matches!(
            Idat::parse(&encode(&entries, false), limits),
            Err(IdatError::Metadata)
        ));
    }
    for value in [
        1_u32.to_le_bytes().to_vec(),
        [1_u32.to_le_bytes().as_slice(), &[0; 4]].concat(),
        [1_u32.to_le_bytes().as_slice(), &[0; 6]].concat(),
    ] {
        let mut entries = fields();
        entries.push((300, value));
        assert!(Idat::parse(&encode(&entries, false), limits).is_err());
    }
    let mut entries = fields();
    entries.push((300, [1_u32.to_le_bytes().as_slice(), &[0; 5]].concat()));
    let data = encode(&entries, false);
    let limits = Limits {
        max_run_records: 0,
        ..limits
    };
    assert!(matches!(Idat::parse(&data, limits), Err(IdatError::Limit)));
}

#[test]
fn address_pairing_does_not_reorder_or_infer_biological_identity() {
    let limits = Limits::default();
    let green_bytes = encode(&fields(), false);
    let green = Idat::parse(&green_bytes, limits).unwrap();
    let mut red_fields = fields();
    red_fields[3].1[0] = 10;
    let red_bytes = encode(&red_fields, true);
    let red = Idat::parse(&red_bytes, limits).unwrap();
    assert_eq!(green.require_same_addresses(&red), Ok(()));
    red_fields[1].1 = [41_u32, 23, 11]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .collect();
    let reordered_bytes = encode(&red_fields, false);
    let reordered = Idat::parse(&reordered_bytes, limits).unwrap();
    assert_eq!(
        green.require_same_addresses(&reordered),
        Err(IdatError::PairMismatch)
    );
    red_fields[1].1 = [11_u32, 23, 42]
        .into_iter()
        .flat_map(u32::to_le_bytes)
        .collect();
    let wrong_bytes = encode(&red_fields, false);
    let wrong = Idat::parse(&wrong_bytes, limits).unwrap();
    assert_eq!(
        green.require_same_addresses(&wrong),
        Err(IdatError::PairMismatch)
    );
}

#[test]
fn gzip_crc_truncation_and_expanded_byte_limit() {
    let raw = encode(&fields(), false);
    let limits = Limits::default();
    let plain = decode_input(&raw, limits).unwrap();
    assert!(matches!(plain, Cow::Borrowed(_)));
    assert!(std::ptr::eq(plain.as_ptr(), raw.as_ptr()));
    let mut encoder = GzEncoder::new(Vec::new(), Compression::default());
    encoder.write_all(&raw).unwrap();
    let compressed = encoder.finish().unwrap();
    let decoded = decode_input(&compressed, limits).unwrap();
    assert!(matches!(decoded, Cow::Owned(_)));
    assert_eq!(decoded.as_ref(), raw);
    assert_eq!(Idat::parse(&decoded, limits).unwrap().rows().count(), 3);
    let mut corrupt = compressed.clone();
    let crc = corrupt.len() - 8;
    corrupt[crc] ^= 1;
    assert!(matches!(
        decode_input(&corrupt, limits),
        Err(IdatError::Compression)
    ));
    assert!(decode_input(&compressed[..compressed.len() - 1], limits).is_err());
    let mut trailing = compressed.clone();
    trailing.extend(b"trailing");
    assert!(decode_input(&trailing, limits).is_err());
    let limited = Limits {
        max_bytes: raw.len() - 1,
        ..limits
    };
    assert!(matches!(decode_input(&raw, limited), Err(IdatError::Limit)));
    assert!(matches!(
        decode_input(&compressed, limited),
        Err(IdatError::Limit)
    ));
    assert!(matches!(Idat::parse(&raw, limited), Err(IdatError::Limit)));
    for limited in [
        Limits {
            max_fields: 4,
            ..limits
        },
        Limits {
            max_entries: 2,
            ..limits
        },
    ] {
        assert!(matches!(Idat::parse(&raw, limited), Err(IdatError::Limit)));
    }
}
