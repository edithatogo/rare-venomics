//! Invented 8-by-8 observed-M interchange fixture, not a cohort or an engine.
//! Usage: cargo run -p meth-preprocess --example export_named_input -- NEW_DIR
//! The complete fixture intentionally retains two entirely held/absent rows.
//! Pinned limma-rust named-v1 rejects their zero residual degrees of freedom.
//! A separate explicit six-feature synthetic selection can exercise that
//! producer; keep this full fixture/status universe and its BH family distinct.

use meth_preprocess::exchange::{NAMED_CONTRACT, NamedLimmaInput};
use meth_types::{AxesRef, CellFlags, DenseRef, MethylationScale, ObservedValuesRef, ValueOrigin};
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::PathBuf;

fn invalid(error: impl std::fmt::Debug) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, format!("{error:?}"))
}

fn main() -> io::Result<()> {
    let mut args = std::env::args_os().skip(1);
    let output = args
        .next()
        .map(PathBuf::from)
        .ok_or_else(|| invalid("expected NEW_DIR"))?;
    if args.next().is_some() {
        return Err(invalid("expected exactly one NEW_DIR"));
    }
    let features: Vec<String> = [
        "complete_zero",
        "complete_positive",
        "complete_negative",
        "complete_large",
        "complete_small",
        "partial_observation",
        "held_measurement",
        "absent_on_platform",
    ]
    .into_iter()
    .map(String::from)
    .collect();
    let samples: Vec<String> = [
        "control_1",
        "control_2",
        "control_3",
        "control_4",
        "case_1",
        "case_2",
        "case_3",
        "case_4",
    ]
    .into_iter()
    .map(String::from)
    .collect();
    let coefficients = vec!["intercept".to_owned(), "case".to_owned()];
    let contrast_ids = vec!["case_minus_control".to_owned()];
    // Literal row-oriented teaching table. Source buffers below are column-major.
    let rows = [
        [-1.3, -0.9, -0.8, -1.0, -0.9, -1.2, -1.0, -0.9],
        [0.1, 0.3, 0.2, 0.4, 0.7, 0.8, 0.6, 0.9],
        [1.4, 1.0, 1.2, 0.8, 0.2, -0.2, 0.0, 0.4],
        [-2.5, -2.0, -2.25, -1.75, -0.75, -0.25, -0.5, 0.0],
        [0.6, 0.7, 0.8, 0.9, 0.8, 1.0, 1.2, 1.4],
        [0.1, -0.1, 0.3, 0.5, 0.8, 1.0, 1.2, f64::NAN],
        [-2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
        [f64::NAN; 8],
    ];
    let mut values = Vec::with_capacity(64);
    let mut flags = Vec::with_capacity(64);
    for col in 0..8 {
        for (row, numbers) in rows.iter().enumerate() {
            values.push(numbers[col]);
            flags.push(match row {
                6 => CellFlags::MEASURED.union(CellFlags::QC_HELD),
                7 => CellFlags::PROBE_ABSENT,
                _ if numbers[col].is_nan() => CellFlags::SIGNAL_MISSING,
                _ => CellFlags::MEASURED,
            });
        }
    }
    let design = [
        1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0,
    ];
    let contrast = [0.0, 1.0];
    let axes = AxesRef::try_new(&features, &samples).map_err(invalid)?;
    let observed = ObservedValuesRef::try_new(
        DenseRef::try_new(&values, axes).map_err(invalid)?,
        DenseRef::try_new(&flags, axes).map_err(invalid)?,
        MethylationScale::Log2MethylationOdds,
        ValueOrigin::ObservedCorrected,
    )
    .map_err(invalid)?;
    let input = NamedLimmaInput::try_new(
        observed,
        DenseRef::try_new(
            &design,
            AxesRef::try_new(&samples, &coefficients).map_err(invalid)?,
        )
        .map_err(invalid)?,
        DenseRef::try_new(
            &contrast,
            AxesRef::try_new(&coefficients, &contrast_ids).map_err(invalid)?,
        )
        .map_err(invalid)?,
        None,
    )
    .map_err(invalid)?;
    // Refuse an existing path; never overwrite an earlier fixture or result.
    fs::create_dir(&output)?;
    let mut values_file = BufWriter::new(File::create_new(output.join("input_log2.csv"))?);
    input.write_values_csv(&mut values_file)?;
    values_file.flush()?;
    let mut design_file = BufWriter::new(File::create_new(output.join("design.csv"))?);
    input.write_design_csv(&mut design_file)?;
    design_file.flush()?;
    let mut contrasts_file = BufWriter::new(File::create_new(output.join("contrasts.csv"))?);
    input.write_contrasts_csv(&mut contrasts_file)?;
    contrasts_file.flush()?;
    let mut status_file = BufWriter::new(File::create_new(output.join("cell_status.csv"))?);
    input.write_status_csv(&mut status_file)?;
    status_file.flush()?;
    let mut declaration = File::create_new(output.join("input_contract.json"))?;
    writeln!(
        declaration,
        "{{\"contract\":\"{NAMED_CONTRACT}\",\"purpose\":\"synthetic_qualification\",\"input_scale\":\"log2_methylation_odds\",\"origin\":\"observed_corrected\",\"status_companion\":\"cell_status.csv\",\"producer_boundary\":\"separate_process\",\"weights\":\"none\"}}"
    )?;
    Ok(())
}
