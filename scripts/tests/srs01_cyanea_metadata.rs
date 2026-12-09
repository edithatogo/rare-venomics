//! Test-only metadata readout of the pinned Cyanea parser.
//! The four inputs and their exact known answers already exist in SRS-01.
use cyanea_io::parse_idat;
use std::path::Path;
use std::process::ExitCode;

fn hex(value: &str) -> String {
    const DIGITS: &[u8] = b"0123456789abcdef";
    let mut result = String::with_capacity(value.len() * 2);
    for byte in value.bytes() {
        result.push(char::from(DIGITS[usize::from(byte >> 4)]));
        result.push(char::from(DIGITS[usize::from(byte & 15)]));
    }
    result
}

fn main() -> ExitCode {
    let mut args = std::env::args_os().skip(1);
    let Some(directory) = args.next() else {
        return ExitCode::from(64);
    };
    if args.next().is_some() {
        return ExitCode::from(64);
    }
    let mut matches = 0;
    println!("fixture\tbarcode_state\tbarcode_hex\tbarcode_match\truninfo_state\truninfo_hex\tfull_records_match");
    for length in [127, 128, 255, 256] {
        let name = format!("metadata_{length}.idat");
        let raw = match std::fs::read(Path::new(&directory).join(&name)) {
            Ok(raw) => raw,
            Err(error) => {
                eprintln!("input: {error}");
                return ExitCode::from(74);
            }
        };
        let data = match parse_idat(&raw) {
            Ok(data) => data,
            Err(error) => {
                eprintln!("reader: {error}");
                return ExitCode::from(65);
            }
        };
        // The metadata correction must not change any numeric measurements.
        assert_eq!(data.n_entries, 3);
        assert_eq!(data.illumina_ids, [11, 23, 41]);
        assert_eq!(data.mean_intensities, [0, 32768, 65535]);
        assert_eq!(data.std_devs.as_deref(), Some(&[1, 256, 65535][..]));
        assert_eq!(data.n_beads, [0, 3, 255]);
        let expected = "A".repeat(length);
        let barcode_match = data.barcode.as_deref() == Some(expected.as_str());
        if barcode_match {
            matches += 1;
        }
        let (barcode_state, barcode_hex) = match data.barcode.as_deref() {
            Some(value) => ("present", hex(value)),
            None => ("not_exposed", "-".to_string()),
        };
        let pairs = data
            .run_info
            .iter()
            .map(|(first, second)| format!("{},{}", hex(first), hex(second)))
            .collect::<Vec<_>>()
            .join(";");
        // The current upstream API exposes pairs, not five-field records.
        // Retain the actual pair values; never promote them to full RunInfo.
        println!(
            "{name}\t{barcode_state}\t{barcode_hex}\t{barcode_match}\tlegacy_pairs\t{pairs}\tunsupported"
        );
    }
    // Same assertion in the pre-repair RED and post-repair GREEN executions.
    if matches == 4 {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(1)
    }
}
