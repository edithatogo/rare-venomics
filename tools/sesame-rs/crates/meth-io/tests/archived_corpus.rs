//! Replay the exact prior independent C/R/Cyanea invented corpus.
use meth_io::{Idat, Limits, RawRow, decode_input};
use std::collections::BTreeMap;

const FIXTURES: &str = include_str!("fixtures/archived-idat.tsv");

fn corpus() -> BTreeMap<&'static str, (&'static str, Vec<u8>)> {
    FIXTURES
        .lines()
        .map(|line| {
            let mut fields = line.split('\t');
            let name = fields.next().unwrap();
            let state = fields.next().unwrap();
            let hex = fields.next().unwrap();
            assert!(fields.next().is_none());
            let bytes = (0..hex.len())
                .step_by(2)
                .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
                .collect();
            (name, (state, bytes))
        })
        .collect()
}

fn expected_rows(name: &str) -> Vec<RawRow> {
    let numeric = [(11, 0, 1, 0), (23, 32768, 256, 3), (41, 65535, 65535, 255)];
    let red = [(11, 10, 2, 1), (23, 500, 10, 4), (41, 1000, 15, 5)];
    let mut rows = match name {
        "pair_red.idat" | "pair_red_reordered.idat" | "pair_red_wrong.idat" => red,
        _ => numeric,
    };
    if name == "pair_red_reordered.idat" {
        rows.reverse();
    }
    if name == "pair_red_wrong.idat" {
        rows[2].0 = 42;
    }
    rows.into_iter()
        .map(|(address, mean, sd, beads)| RawRow {
            address,
            mean,
            sd,
            beads,
        })
        .collect()
}

#[test]
fn exact_archived_cases() {
    let cases = corpus();
    assert_eq!(cases.len(), 24);
    let mut accepted = 0;
    let mut rejected = 0;
    for (name, (state, raw)) in &cases {
        let plain = decode_input(raw, Limits::default()).unwrap();
        let parsed = Idat::parse(&plain, Limits::default());
        if *state == "accept_numeric" {
            let parsed = parsed.unwrap_or_else(|error| panic!("{name}: {error:?}"));
            assert!(!parsed.is_empty());
            assert_eq!(
                parsed.rows().collect::<Vec<_>>(),
                expected_rows(name),
                "{name}"
            );
            if let Some(length) = name.strip_prefix("metadata_") {
                let length: usize = length.trim_end_matches(".idat").parse().unwrap();
                let expected: [[&[u8]; 5]; 2] = [
                    [b"t1", b"scan", b"p1", b"c1", b"v1"],
                    [b"t2", b"scan", b"p2", b"c2", b"v2"],
                ];
                assert_eq!(parsed.barcode(), Some(vec![b'A'; length].as_slice()));
                assert_eq!(parsed.run_info(), Some(expected.as_slice()));
            }
            accepted += 1;
        } else {
            assert_eq!(*state, "reject");
            assert!(parsed.is_err(), "{name} unexpectedly accepted");
            rejected += 1;
        }
    }
    assert_eq!((accepted, rejected), (11, 13));
    let green = Idat::parse(&cases["pair_green.idat"].1, Limits::default()).unwrap();
    for (name, expected) in [
        ("pair_red.idat", true),
        ("pair_red_reordered.idat", false),
        ("pair_red_wrong.idat", false),
    ] {
        let red = Idat::parse(&cases[name].1, Limits::default()).unwrap();
        assert_eq!(
            green.require_same_addresses(&red).is_ok(),
            expected,
            "{name}"
        );
    }
}

fn permutations(entries: &mut [usize], depth: usize, action: &mut impl FnMut(&[usize])) {
    if depth == entries.len() {
        action(entries);
        return;
    }
    for i in depth..entries.len() {
        entries.swap(depth, i);
        permutations(entries, depth + 1, action);
        entries.swap(depth, i);
    }
}

#[test]
fn every_directory_order_of_original_payload() {
    let cases = corpus();
    let raw = &cases["numeric.idat"].1;
    let mut count = 0;
    permutations(&mut [0, 1, 2, 3, 4], 0, &mut |order| {
        let mut variant = raw.clone();
        for (i, original) in order.iter().enumerate() {
            let src = 16 + original * 10;
            let dst = 16 + i * 10;
            variant[dst..dst + 10].copy_from_slice(&raw[src..src + 10]);
        }
        let parsed = Idat::parse(&variant, Limits::default()).unwrap();
        assert_eq!(
            parsed.rows().collect::<Vec<_>>(),
            expected_rows("numeric.idat")
        );
        assert_eq!(&variant[66..], &raw[66..]);
        count += 1;
    });
    assert_eq!(count, 120);
}
