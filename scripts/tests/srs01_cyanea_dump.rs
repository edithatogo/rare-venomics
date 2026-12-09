//! Numeric-only test adapter for the unchanged pinned Cyanea parser.
use cyanea_io::parse_idat;
use std::io::{self, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut args = std::env::args_os().skip(1);
    let Some(path) = args.next() else {
        return ExitCode::from(64);
    };
    if args.next().is_some() {
        return ExitCode::from(64);
    }
    let input = match std::fs::read(path) {
        Ok(input) => input,
        Err(error) => {
            eprintln!("adapter_io_error: {error}");
            return ExitCode::from(74);
        }
    };
    let data = match parse_idat(&input) {
        Ok(data) => data,
        Err(error) => {
            eprintln!("reader_error: {error}");
            return ExitCode::from(1);
        }
    };
    let Some(sd) = data.std_devs.as_ref() else {
        eprintln!("incomplete numeric output: SD absent");
        return ExitCode::from(65);
    };
    let n = data.n_entries;
    if n == 0
        || data.illumina_ids.len() != n
        || data.mean_intensities.len() != n
        || sd.len() != n
        || data.n_beads.len() != n
    {
        eprintln!("incomplete numeric output: vector lengths disagree");
        return ExitCode::from(65);
    }
    let mut out = io::BufWriter::new(io::stdout().lock());
    for i in 0..n {
        if writeln!(
            out,
            "{}\t{}\t{}\t{}",
            data.illumina_ids[i], data.mean_intensities[i], sd[i], data.n_beads[i]
        )
        .is_err()
        {
            return ExitCode::from(74);
        }
    }
    if out.flush().is_err() {
        return ExitCode::from(74);
    }
    ExitCode::SUCCESS
}
