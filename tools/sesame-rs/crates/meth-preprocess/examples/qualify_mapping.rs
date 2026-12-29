//! Fixed synthetic full-ID mapping fixture; no genomic or cohort claims.
//! Usage: cargo run -p meth-preprocess --example qualify_mapping
//! Optional arguments: --input-audit NEW_PATH [--stage-times NEW_PATH].
//! Both files require new destinations. The optional clocks use nanoseconds.
//! TSV stdout retains all six targets for each of three explicit policies.
//! A separate receiving driver must run and bind any external C/R comparison.

use meth_preprocess::ReplicateCollapseRule;
use meth_preprocess::mapping::{MappedValues, MappingDisposition, MappingPlan, ProbeMappingRow};
use meth_types::{AxesRef, CellFlags, DenseRef, MethylationScale, ObservedValuesRef, ValueOrigin};
use std::fs::File;
use std::io::{self, BufWriter, Write};
use std::path::PathBuf;

fn invalid(error: impl std::fmt::Debug) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, format!("{error:?}"))
}

fn ids(values: &[&str]) -> Vec<String> {
    values.iter().map(|value| (*value).to_owned()).collect()
}

fn write_input_audit(writer: &mut impl Write, observed: &ObservedValuesRef<'_>) -> io::Result<()> {
    writeln!(writer, "feature_id\tassay_id\tvalue\tflags")?;
    let axes = observed.values().axes();
    for (row, source) in axes.feature_ids().iter().enumerate() {
        for (column, assay) in axes.assay_ids().iter().enumerate() {
            let value = *observed.values().get(row, column).unwrap();
            let value = if value.is_nan() {
                "NA".to_owned()
            } else {
                value.to_string()
            };
            writeln!(
                writer,
                "{source}\t{assay}\t{value}\t{}",
                observed.flags().get(row, column).unwrap().bits(),
            )?;
        }
    }
    Ok(())
}

fn write_projection<Rule>(
    writer: &mut impl Write,
    method: &'static str,
    mapped: MappedValues<Rule>,
    mark: &mut impl FnMut(&'static str, &'static str),
) -> io::Result<()> {
    mark(method, "apply");
    mapped.observed_view().map_err(invalid)?;
    mark(method, "view");
    for (row, target) in mapped.target_ids.iter().enumerate() {
        let source_indices = mapped.target_sources[row]
            .iter()
            .map(usize::to_string)
            .collect::<Vec<_>>()
            .join(",");
        for (column, assay) in mapped.assay_ids.iter().enumerate() {
            let index = column * mapped.target_ids.len() + row;
            let value = if mapped.values[index].is_nan() {
                "NA".to_owned()
            } else {
                mapped.values[index].to_string()
            };
            writeln!(
                writer,
                "{method}\t{target}\t{assay}\t{value}\t{}\t{}\t{source_indices}",
                mapped.flags[index].bits(),
                mapped.contributing_counts[index],
            )?;
        }
    }
    // Include the projection cleanup with its own row export.
    drop(mapped);
    mark(method, "rows");
    Ok(())
}

fn main() -> io::Result<()> {
    let mut args = std::env::args_os().skip(1);
    let input_audit = match args.next() {
        None => None,
        Some(flag) if flag == "--input-audit" => Some(
            args.next()
                .map(PathBuf::from)
                .ok_or_else(|| invalid("expected --input-audit NEW_PATH"))?,
        ),
        Some(_) => return Err(invalid("expected optional --input-audit NEW_PATH")),
    };
    let timing_path = match (args.next(), args.next(), args.next()) {
        (None, None, None) => None,
        (Some(flag), Some(path), None) if flag == "--stage-times" => Some(path),
        _ => {
            return Err(invalid(
                "expected --input-audit NEW_PATH [--stage-times NEW_PATH]",
            ));
        }
    };
    let sources = ids(&[
        "cg00000001_TC21",
        "cg00000001_TC22",
        "cg00000002_TC21",
        "cg00000002_TC22",
        "cg00000003_TC21",
        "cg00000003_TC22",
        "cg00000004_TC21",
        "cg00000005_TC21",
    ]);
    let targets = ids(&[
        "cg00000004",
        "cg00000001",
        "cg00000003",
        "cg00000006",
        "cg00000002",
        "cg00000005",
    ]);
    let assays = ids(&["A", "B"]);
    // Literal source rows. Missing-first and missing-later cells distinguish
    // first-finite selection from first-source-row selection without tolerance.
    let source_values = [
        [0.25, 0.75],
        [0.75, 0.25],
        [f64::NAN, 0.125],
        [0.5, f64::NAN],
        [f64::NAN, f64::NAN],
        [f64::NAN, f64::NAN],
        [0.0, 1.0],
        [0.875, 0.625],
    ];
    let mut values = Vec::with_capacity(sources.len() * assays.len());
    let mut flags = Vec::with_capacity(values.capacity());
    for column in 0..assays.len() {
        for row in &source_values {
            let value: f64 = row[column];
            values.push(value);
            flags.push(if value.is_nan() {
                CellFlags::SIGNAL_MISSING
            } else {
                CellFlags::MEASURED
            });
        }
    }
    // Explicit full-ID map in source order; no prefix or coordinate inference.
    let target_indices = [1, 1, 4, 4, 2, 2, 0, 5];
    let rows = sources
        .iter()
        .zip(target_indices)
        .map(|(source_id, target)| ProbeMappingRow {
            source_id,
            targets: &targets[target..target + 1],
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let mut clocks = Vec::with_capacity(if timing_path.is_some() { 15 } else { 0 });
    let start = timing_path.as_ref().map(|_| std::time::Instant::now());
    let mut mark = |scope: &'static str, stage: &'static str| {
        if let Some(origin) = start {
            clocks.push((scope, stage, origin.elapsed().as_nanos()));
        }
    };
    let axes = AxesRef::try_new(&sources, &assays).map_err(invalid)?;
    mark("source", "axes");
    let observed = ObservedValuesRef::try_new(
        DenseRef::try_new(&values, axes).map_err(invalid)?,
        DenseRef::try_new(&flags, axes).map_err(invalid)?,
        MethylationScale::Beta,
        ValueOrigin::ObservedCorrected,
    )
    .map_err(invalid)?;
    mark("source", "view");
    if let Some(path) = input_audit {
        let mut audit = BufWriter::new(File::create_new(path)?);
        write_input_audit(&mut audit, &observed)?;
        audit.flush()?;
    }
    mark("source", "audit");
    let plan = MappingPlan::try_new(&sources, &targets, &rows).map_err(invalid)?;
    mark("mapping", "plan");
    let mut writer = BufWriter::new(io::stdout().lock());
    writeln!(
        writer,
        "method\ttarget_id\tassay_id\tvalue\tflags\tcontributing_count\tsource_indices"
    )?;
    mark("output", "header");
    write_projection(
        &mut writer,
        "first_finite",
        plan.apply(&observed, ReplicateCollapseRule::FirstSource)
            .map_err(invalid)?,
        &mut mark,
    )?;
    write_projection(
        &mut writer,
        "first_source_row",
        plan.apply_first_source_row_including_missing(&observed)
            .map_err(invalid)?,
        &mut mark,
    )?;
    write_projection(
        &mut writer,
        "mean_observed",
        plan.apply(&observed, ReplicateCollapseRule::MeanObserved)
            .map_err(invalid)?,
        &mut mark,
    )?;
    writer.flush()?;
    mark("output", "flush");
    if let Some(path) = timing_path {
        let mut timing = BufWriter::new(File::create_new(path)?);
        writeln!(timing, "stage\telapsed_ns")?;
        for (scope, stage, elapsed) in clocks {
            writeln!(timing, "{scope}.{stage}\t{elapsed}")?;
        }
        timing.flush()?;
    }
    Ok(())
}
