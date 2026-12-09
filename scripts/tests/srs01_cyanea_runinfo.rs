//! Read complete RunInfo records from the experimental candidate.
//! All inputs are the existing invented SRS-01 fixtures.
use cyanea_io::parse_idat;
use std::path::Path;

fn hex(value: &str) -> String {
    let mut out = String::with_capacity(value.len() * 2);
    for byte in value.bytes() {
        use std::fmt::Write;
        write!(out, "{byte:02x}").expect("String writes are infallible");
    }
    out
}

fn main() {
    let directory = std::env::args_os().nth(1).expect("fixture directory");
    let directory = Path::new(&directory);
    let expected = [
        ["t1", "scan", "p1", "c1", "v1"],
        ["t2", "scan", "p2", "c2", "v2"],
    ];
    let no_metadata = parse_idat(&std::fs::read(directory.join("numeric.idat")).unwrap()).unwrap();
    assert!(no_metadata.run_info_records.is_none());
    println!("fixture\tfull_records_hex\tlegacy_pairs_hex");
    for length in [127, 128, 255, 256] {
        let name = format!("metadata_{length}.idat");
        let input = std::fs::read(directory.join(&name)).unwrap();
        let data = parse_idat(&input).unwrap();
        assert_eq!(data.n_entries, 3);
        assert_eq!(data.illumina_ids, [11, 23, 41]);
        assert_eq!(data.mean_intensities, [0, 32768, 65535]);
        assert_eq!(data.std_devs.as_deref(), Some(&[1, 256, 65535][..]));
        assert_eq!(data.n_beads, [0, 3, 255]);
        assert_eq!(data.barcode.as_deref(), Some("A".repeat(length).as_str()));
        let records = data.run_info_records.as_ref().expect("RunInfo present");
        assert_eq!(records.len(), 2);
        for (record, known) in records.iter().zip(expected) {
            for (actual, expected) in record.iter().zip(known) {
                assert_eq!(actual, expected);
            }
        }
        // Preserve the actual earlier pair representation for compatibility.
        assert_eq!(
            data.run_info,
            [
                ("t1".to_string(), "scan".to_string()),
                ("p1".to_string(), "c1".to_string())
            ]
        );
        let complete = records
            .iter()
            .map(|record| record.iter().map(|value| hex(value)).collect::<Vec<_>>().join(","))
            .collect::<Vec<_>>()
            .join(";");
        let legacy = data
            .run_info
            .iter()
            .map(|(a, b)| format!("{},{}", hex(a), hex(b)))
            .collect::<Vec<_>>()
            .join(";");
        println!("{name}\t{complete}\t{legacy}");
    }
    let empty = parse_idat(&std::fs::read(directory.join("runinfo_empty.idat")).unwrap()).unwrap();
    assert_eq!(empty.run_info_records.as_deref(), Some(&[][..]));
    assert!(empty.run_info.is_empty());
}
