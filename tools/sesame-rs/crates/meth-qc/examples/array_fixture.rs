// SPDX-License-Identifier: GPL-2.0-or-later
// IDAT-enabled distribution selects GPL-3.0-or-later compatibility; see NOTICE.md.
// Bounded hosted-qualification transport, not a production admission command.

use meth_io::{Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, decode_input};
use meth_qc::array::{
    ControlChannel, ControlSpec, Hm450ArrayLayout, MAX_BATCH_ASSAYS, MAX_BATCH_CELLS,
    receive_hm450_batch,
};
use meth_qc::detection::{
    DetectionDesign, DetectionSignal, MAX_DETECTION_LOCI, MAX_NEGATIVE_CONTROLS, NativeDetection,
    detect_native,
};
use meth_qc::{HM450_THRESHOLDS, METRIC_NAMES};
use std::collections::HashSet;
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufWriter, Read, Write};
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const TEXT_LIMIT: usize = 128 * 1024 * 1024;
const TOTAL_INPUT_LIMIT: usize = 512 * 1024 * 1024;

fn bounded_read(path: &str, cap: usize) -> Result<Vec<u8>> {
    let input = File::open(path)?;
    if !input.metadata()?.is_file() || input.metadata()?.len() > cap as u64 {
        return Err("input file exceeds its byte bound or is not a regular file".into());
    }
    let mut bytes = Vec::new();
    input.take(cap as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > cap {
        return Err("input grew beyond its byte bound".into());
    }
    Ok(bytes)
}

fn table_text(path: &str, header: &[&str], max_rows: usize) -> Result<String> {
    let content = String::from_utf8(bounded_read(path, TEXT_LIMIT)?)?;
    let mut lines = content.lines();
    if lines.next() != Some(header.join("\t").as_str()) {
        return Err("fixture header differs from the versioned contract".into());
    }
    // Validate every row before semantic parsing, preserving later-row error
    // precedence while allowing detection to borrow from one bounded buffer.
    let mut rows = 0;
    for line in lines {
        if rows >= max_rows {
            return Err("fixture row bound exceeded".into());
        }
        let mut fields = line.split('\t');
        if fields.clone().count() != header.len()
            || fields.any(|field| field.len() > 4096 || field.chars().any(char::is_control))
        {
            return Err("invalid fixture field count, length or control character".into());
        }
        rows += 1;
    }
    if rows == 0 {
        return Err("fixture has no data rows".into());
    }
    Ok(content)
}

fn table(path: &str, header: &[&str], max_rows: usize) -> Result<Vec<Vec<String>>> {
    Ok(table_text(path, header, max_rows)?
        .lines()
        .skip(1)
        .map(|line| line.split('\t').map(str::to_owned).collect())
        .collect())
}

fn identifier(value: &str) -> Result<&str> {
    if value.trim().is_empty() || value.len() > 256 || value.chars().any(char::is_control) {
        return Err("blank, oversized or unsafe fixture identifier".into());
    }
    Ok(value)
}

fn address(value: &str) -> Result<Option<u32>> {
    if value == "NA" {
        return Ok(None);
    }
    let parsed: u32 = value.parse()?;
    if parsed == 0 {
        return Err("zero is not a manifest address".into());
    }
    Ok(Some(parsed))
}

fn raw(value: &str) -> Result<Option<u16>> {
    if value == "NA" {
        Ok(None)
    } else {
        Ok(Some(value.parse()?))
    }
}

fn number(value: Option<f64>) -> String {
    value.map_or_else(|| "NA".to_owned(), |value| format!("{value:.17e}"))
}

fn truth(value: bool) -> &'static str {
    if value { "TRUE" } else { "FALSE" }
}

fn staging_path(target: &Path) -> std::path::PathBuf {
    // A valid destination may already use the filesystem's full name limit.
    let mut path = target.with_file_name(format!(".meth-qc-{}.partial", std::process::id()));
    if path == target {
        path.set_extension("stage");
    }
    path
}

// One writer per destination in the caller's scratch directory. Readers only
// see the final name after every writer has flushed and closed its file.
fn publish_outputs(output: &str, write: impl FnOnce(&Path) -> Result<()>) -> Result<()> {
    let target = Path::new(output);
    let check_new = || match target.symlink_metadata() {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(error),
        Ok(_) => Err(std::io::ErrorKind::AlreadyExists.into()),
    };
    check_new()?;
    let pending = staging_path(target);
    fs::create_dir(&pending)?;
    let result = write(&pending).and_then(|()| {
        check_new()?;
        fs::rename(&pending, target)?;
        Ok(())
    });
    if result.is_err() {
        // Preserve the original failure, even if cleanup also fails.
        let _ = fs::remove_dir_all(&pending);
    }
    result
}

fn output_file(directory: &Path, name: &str) -> Result<BufWriter<File>> {
    Ok(BufWriter::new(File::create_new(directory.join(name))?))
}

fn write_detection(
    probabilities: &mut impl Write,
    backgrounds: &mut impl Write,
    assay: &str,
    probes: &[impl AsRef<str>],
    result: &NativeDetection,
) -> Result<()> {
    if probes.len() != result.probabilities().len() {
        return Err("output detection axis mismatch".into());
    }
    for (probe, &value) in probes.iter().zip(result.probabilities()) {
        let probe = probe.as_ref();
        write!(probabilities, "{assay}\t{probe}\t")?;
        if let Some(value) = value {
            write!(probabilities, "{value:.17e}")?;
        } else {
            probabilities.write_all(b"NA")?;
        }
        writeln!(
            probabilities,
            "\t{}\t{}",
            truth(value.is_some_and(|p| p < meth_qc::DETECTION_THRESHOLD)),
            truth(value.is_none())
        )?;
    }
    for (channel, value) in [
        ("Grn", result.green_background()),
        ("Red", result.red_background()),
    ] {
        writeln!(
            backgrounds,
            "{assay}\t{channel}\t{}\t{}\t{}\t{}",
            number(value.location()),
            number(value.scale()),
            value.present(),
            value.missing()
        )?;
    }
    Ok(())
}

fn detection_outputs(directory: &Path) -> Result<(BufWriter<File>, BufWriter<File>)> {
    let mut detection = output_file(directory, "detection.tsv")?;
    let mut background = output_file(directory, "background.tsv")?;
    writeln!(detection, "assay_id\tprobe_id\tp\tpassing\tmissing")?;
    writeln!(
        background,
        "assay_id\tchannel\tlocation\tscale\tpresent\tmissing"
    )?;
    Ok((detection, background))
}

fn array_mode(
    manifest_path: &str,
    control_path: &str,
    pair_path: &str,
    output: &str,
) -> Result<()> {
    let manifest = table(
        manifest_path,
        &["probe_id", "m_address", "u_address", "channel"],
        MAX_DETECTION_LOCI,
    )?
    .into_iter()
    .map(|row| {
        Ok(ProbeSpec {
            probe_id: identifier(&row[0])?.to_owned(),
            m_address: address(&row[1])?,
            u_address: address(&row[2])?,
            channel: match row[3].as_str() {
                "Grn" => ProbeChannel::Green,
                "Red" => ProbeChannel::Red,
                "II" => ProbeChannel::TypeII,
                _ => return Err("unrecognized native probe design".into()),
            },
        })
    })
    .collect::<Result<Vec<_>>>()?;
    let manifest = ProbeManifest::try_new(manifest).map_err(|error| format!("{error:?}"))?;
    let controls = table(
        control_path,
        &["address", "type", "extended_type", "channel"],
        MAX_NEGATIVE_CONTROLS,
    )?
    .into_iter()
    .map(|row| {
        Ok(ControlSpec {
            address: address(&row[0])?.ok_or("control address is missing")?,
            kind: identifier(&row[1])?.to_owned(),
            extended_type: row[2].clone(),
            channel: match row[3].as_str() {
                "Grn" => ControlChannel::Green,
                "Red" => ControlChannel::Red,
                "Both" => ControlChannel::Both,
                "" | "NA" => ControlChannel::Unspecified,
                _ => return Err("invalid method control channel role".into()),
            },
        })
    })
    .collect::<Result<Vec<_>>>()?;
    let layout = Hm450ArrayLayout::try_new(manifest, controls)?;
    let pairs = table(pair_path, &["assay_id", "green", "red"], MAX_BATCH_ASSAYS)?;
    let ids = pairs
        .iter()
        .map(|row| identifier(&row[0]).map(str::to_owned))
        .collect::<Result<Vec<_>>>()?;
    let limits = Limits::default();
    let mut cumulative_bytes = 0usize;
    let mut owned_pairs = Vec::new();
    for row in &pairs {
        let mut channels = Vec::new();
        for path in &row[1..] {
            let original = bounded_read(path, limits.max_bytes)?;
            let decoded = decode_input(&original, limits).map_err(|error| format!("{error:?}"))?;
            cumulative_bytes = cumulative_bytes
                .checked_add(decoded.len())
                .ok_or("input byte count overflow")?;
            if cumulative_bytes > TOTAL_INPUT_LIMIT {
                return Err("aggregate decoded input byte limit exceeded".into());
            }
            channels.push(decoded.into_owned());
        }
        owned_pairs.push(channels);
    }
    let parsed_pairs = owned_pairs
        .iter()
        .map(|pair| {
            Ok((
                Idat::parse(&pair[0], limits).map_err(|error| format!("{error:?}"))?,
                Idat::parse(&pair[1], limits).map_err(|error| format!("{error:?}"))?,
            ))
        })
        .collect::<Result<Vec<_>>>()?;
    let references: Vec<_> = parsed_pairs
        .iter()
        .map(|(green, red)| (green, red))
        .collect();
    let batch = receive_hm450_batch(&layout, &ids, &references)?;
    publish_outputs(output, |output| {
        let (mut detection, mut background) = detection_outputs(output)?;
        let mut signals = output_file(output, "signals.tsv")?;
        let mut summary = output_file(output, "summary.tsv")?;
        let mut intermediate = output_file(output, "intermediates.tsv")?;
        writeln!(signals, "assay_id\tprobe_id\tmethylated\tunmethylated")?;
        writeln!(
            summary,
            "assay_id\tmetric\tvalue\treference_threshold\tflagged\tdetection_total\tdetection_passing\tdetection_missing"
        )?;
        writeln!(intermediate, "assay_id\tfield\tvalue")?;
        for (assay, result) in batch.assay_ids().iter().zip(batch.assays()) {
            write_detection(
                &mut detection,
                &mut background,
                assay,
                batch.probe_ids(),
                result.detection(),
            )?;
            for (probe, raw) in batch.probe_ids().iter().zip(result.signals()) {
                writeln!(
                    signals,
                    "{assay}\t{probe}\t{}\t{}",
                    number(raw.methylated.filter(|&v| v != 0).map(f64::from)),
                    number(raw.unmethylated.filter(|&v| v != 0).map(f64::from))
                )?;
            }
            let diagnostic = result.summary();
            for (i, metric) in METRIC_NAMES.iter().enumerate() {
                writeln!(
                    summary,
                    "{assay}\t{metric}\t{}\t{}\t{}\t{}\t{}\t{}",
                    number(Some(diagnostic.values()[i])),
                    number(Some(HM450_THRESHOLDS[i])),
                    truth(diagnostic.flagged()[i]),
                    diagnostic.detection().total,
                    diagnostic.detection().passing,
                    diagnostic.detection().missing
                )?;
            }
            let controls = result.controls();
            let fields = [
                ("methylated_median", result.mu_medians()[0]),
                ("unmethylated_median", result.mu_medians()[1]),
                ("np_c_green", controls.np_green_c_g[0]),
                ("np_g_green", controls.np_green_c_g[1]),
                ("np_a_red", controls.np_red_a_t[0]),
                ("np_t_red", controls.np_red_a_t[1]),
                ("bs_c1_green", controls.bisulfite_green_c1_c2_c3[0]),
                ("bs_c2_green", controls.bisulfite_green_c1_c2_c3[1]),
                ("bs_c3_green", controls.bisulfite_green_c1_c2_c3[2]),
                ("bs_c4_red", controls.bisulfite_red_c4_c5_c6[0]),
                ("bs_c5_red", controls.bisulfite_red_c4_c5_c6[1]),
                ("bs_c6_red", controls.bisulfite_red_c4_c5_c6[2]),
                ("hyb_high_green", controls.hybridization_green_high_low[0]),
                ("hyb_low_green", controls.hybridization_green_high_low[1]),
            ];
            for (field, value) in fields {
                writeln!(intermediate, "{assay}\t{field}\t{}", number(Some(value)))?;
            }
        }
        detection.flush()?;
        background.flush()?;
        signals.flush()?;
        summary.flush()?;
        intermediate.flush()?;
        Ok(())
    })
}

#[derive(Default)]
struct DetectionAssay<'a> {
    id: &'a str,
    probe_ids: Vec<&'a str>,
    signals: Vec<DetectionSignal>,
    control_ids: Vec<&'a str>,
    green: Vec<Option<u16>>,
    red: Vec<Option<u16>>,
}

fn write_detection_times(
    writer: &mut dyn Write,
    assays: usize,
    loci: usize,
    controls: usize,
    offsets: [u128; 4],
) -> Result<()> {
    if !offsets.is_sorted() {
        return Err("detection stage offsets went backwards".into());
    }
    writeln!(writer, "assays\tloci\tcontrols\tstage\telapsed_ns")?;
    let names = ["parse_signals", "join_controls", "detect", "export"];
    for (stage, ns) in names.into_iter().zip(offsets) {
        writeln!(writer, "{assays}\t{loci}\t{controls}\t{stage}\t{ns}")?;
    }
    writer.flush()?;
    Ok(())
}

fn detect_mode(
    signal_path: &str,
    control_path: &str,
    output: &str,
    timing: Option<&mut dyn Write>,
) -> Result<()> {
    // Keep the clock and diagnostic I/O off the uninstrumented path.
    let origin = timing.is_some().then(std::time::Instant::now);
    let elapsed = || origin.map_or(0, |start| start.elapsed().as_nanos());
    let rows = table_text(
        signal_path,
        &[
            "assay_id",
            "probe_id",
            "design",
            "methylated",
            "unmethylated",
        ],
        MAX_BATCH_CELLS,
    )?;
    let mut assays: Vec<DetectionAssay<'_>> = Vec::new();
    let mut seen_assays = HashSet::new();
    let mut seen_probes = HashSet::new();
    let mut row = Vec::with_capacity(5);
    for line in rows.lines().skip(1) {
        row.clear();
        row.extend(line.split('\t'));
        if assays.last().is_none_or(|assay| assay.id != row[0]) {
            if assays.len() >= MAX_BATCH_ASSAYS || !seen_assays.insert(identifier(row[0])?) {
                return Err("assay axis is oversized, duplicated or noncontiguous".into());
            }
            assays.push(DetectionAssay {
                id: row[0],
                ..DetectionAssay::default()
            });
            seen_probes.clear();
        }
        let assay = assays.last_mut().ok_or("missing assay")?;
        let probe = identifier(row[1])?;
        if !seen_probes.insert(probe) || assay.probe_ids.len() >= MAX_DETECTION_LOCI {
            return Err("probe axis is oversized or duplicated".into());
        }
        assay.probe_ids.push(probe);
        assay.signals.push(DetectionSignal {
            design: match row[2] {
                "Grn" => DetectionDesign::TypeIGreen,
                "Red" => DetectionDesign::TypeIRed,
                "II" => DetectionDesign::TypeII,
                _ => return Err("unrecognized native detection design".into()),
            },
            methylated: raw(row[3])?,
            unmethylated: raw(row[4])?,
        });
    }
    let parsed = elapsed();
    let controls = table_text(
        control_path,
        &["assay_id", "control_id", "green", "red"],
        MAX_BATCH_ASSAYS * MAX_NEGATIVE_CONTROLS,
    )?;
    let mut last_index = 0;
    let mut seen_controls = HashSet::new();
    for line in controls.lines().skip(1) {
        row.clear();
        row.extend(line.split('\t'));
        let index = assays
            .iter()
            .position(|assay| assay.id == row[0])
            .ok_or("control assay is absent from signal axis")?;
        if index != last_index {
            if index != last_index + 1 {
                return Err("negative-control assay order differs".into());
            }
            seen_controls.clear();
            last_index = index;
        }
        let control = identifier(row[1])?;
        let assay = &mut assays[index];
        if !seen_controls.insert(control) || assay.control_ids.len() >= MAX_NEGATIVE_CONTROLS {
            return Err("negative-control axis is oversized or duplicated".into());
        }
        assay.control_ids.push(control);
        assay.green.push(raw(row[2])?);
        assay.red.push(raw(row[3])?);
    }
    for assay in &assays {
        if assay.probe_ids != assays[0].probe_ids
            || assay.control_ids != assays[0].control_ids
            || assay.control_ids.is_empty()
        {
            return Err("full ordered assay feature/control axes disagree".into());
        }
    }
    let joined = elapsed();
    let results = assays
        .iter()
        .map(|assay| detect_native(&assay.signals, &assay.green, &assay.red))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let detected = elapsed();
    publish_outputs(output, |output| {
        let (mut detection, mut background) = detection_outputs(output)?;
        for (assay, result) in assays.iter().zip(&results) {
            write_detection(
                &mut detection,
                &mut background,
                assay.id,
                &assay.probe_ids,
                result,
            )?;
        }
        detection.flush()?;
        background.flush()?;
        Ok(())
    })?;
    if let Some(writer) = timing {
        let exported = elapsed();
        write_detection_times(
            writer,
            assays.len(),
            assays[0].probe_ids.len(),
            assays[0].control_ids.len(),
            [parsed, joined, detected, exported],
        )?;
    }
    Ok(())
}

fn main() -> Result<()> {
    let arguments: Vec<_> = std::env::args().skip(1).collect();
    match arguments.as_slice() {
        [mode, signals, controls, output] if mode == "detect" => {
            detect_mode(signals, controls, output, None)
        }
        [mode, signals, controls, output, flag] if mode == "detect" && flag == "--stage-times" => {
            detect_mode(signals, controls, output, Some(&mut std::io::stdout().lock()))
        }
        [mode, manifest, controls, pairs, output] if mode == "array" => {
            array_mode(manifest, controls, pairs, output)
        }
        _ => Err(
            "usage: array_fixture detect SIGNALS NEGATIVES OUT [--stage-times] | array_fixture array MANIFEST CONTROLS PAIRS OUT"
                .into(),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU64, Ordering};

    const SIGNAL_HEADER: &str = "assay_id\tprobe_id\tdesign\tmethylated\tunmethylated\n";
    const CONTROL_HEADER: &str = "assay_id\tcontrol_id\tgreen\tred\n";
    const INVALID_FIELD: &str = "invalid fixture field count, length or control character";

    struct FixtureDirectory(PathBuf);

    impl FixtureDirectory {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let name = format!(
                "meth-qc-array-fixture-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            );
            let path = std::env::temp_dir().join(name);
            fs::create_dir(&path).unwrap();
            Self(path)
        }

        fn write(&self, name: &str, bytes: impl AsRef<[u8]>) -> String {
            let path = self.0.join(name);
            fs::write(&path, bytes).unwrap();
            path.to_str().unwrap().to_owned()
        }

        fn output(&self) -> String {
            self.0.join("output").to_str().unwrap().to_owned()
        }
    }

    impl Drop for FixtureDirectory {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn late_failure_keeps_partial_outputs_out_of_view_and_allows_retry() {
        let directory = FixtureDirectory::new();
        let output = directory.output();
        let path = Path::new(&output);
        let error = publish_outputs(&output, |pending| {
            let (mut detection, mut background) = detection_outputs(pending)?;
            detection.flush()?;
            background.flush()?;
            assert!(!path.exists());
            Err("failed after writing both headers".into())
        })
        .unwrap_err();
        assert_eq!(error.to_string(), "failed after writing both headers");
        assert_eq!(fs::read_dir(&directory.0).unwrap().count(), 0);

        publish_outputs(&output, |pending| {
            fs::write(pending.join("complete"), b"ok")?;
            assert!(!path.exists());
            Ok(())
        })
        .unwrap();
        assert_eq!(fs::read(path.join("complete")).unwrap(), b"ok");
        assert_eq!(fs::read_dir(&directory.0).unwrap().count(), 1);
    }

    #[test]
    fn staging_does_not_extend_the_output_name_or_use_it_as_scratch() {
        let directory = FixtureDirectory::new();
        let long = directory.0.join("a".repeat(255));
        let pending = staging_path(&long);
        assert_eq!(pending.parent(), long.parent());
        assert!(pending.file_name().unwrap().len() < 255);
        assert_ne!(pending, staging_path(&pending));
        publish_outputs(pending.to_str().unwrap(), |temp| {
            assert!(!pending.exists());
            fs::write(temp.join("complete"), b"ok")?;
            Ok(())
        })
        .unwrap();
        assert_eq!(fs::read(pending.join("complete")).unwrap(), b"ok");
    }

    #[test]
    fn an_occupied_destination_or_staging_directory_is_never_cleaned_up() {
        let directory = FixtureDirectory::new();
        let output = directory.output();
        let path = Path::new(&output);
        let pending = staging_path(path);
        fs::create_dir(&pending).unwrap();
        fs::write(pending.join("previous"), b"keep").unwrap();
        assert!(publish_outputs(&output, |_| panic!("staging is occupied")).is_err());
        assert_eq!(fs::read(pending.join("previous")).unwrap(), b"keep");
        fs::remove_dir_all(&pending).unwrap();

        let result = publish_outputs(&output, |temp| {
            fs::write(temp.join("attempt"), b"unpublished")?;
            fs::create_dir(path)?;
            Ok(())
        });
        assert!(result.is_err());
        assert!(!pending.exists());
        assert_eq!(fs::read_dir(path).unwrap().count(), 0);
        assert!(publish_outputs(&output, |_| panic!("target is occupied")).is_err());
    }

    #[test]
    fn table_shape_bounds_and_line_endings_are_unchanged() {
        let directory = FixtureDirectory::new();
        let cases = [
            (
                "wrong\nleft\tvalue\n",
                1,
                "fixture header differs from the versioned contract",
            ),
            ("a\tb\n", 1, "fixture has no data rows"),
            ("a\tb\nleft\n", 1, INVALID_FIELD),
            ("a\tb\nleft\tvalue\textra\n", 1, INVALID_FIELD),
            ("a\tb\n\n", 1, INVALID_FIELD),
            ("a\tb\nleft\tva\u{7}lue\n", 1, INVALID_FIELD),
            ("a\tb\nleft\tvalue\n\n", 1, "fixture row bound exceeded"),
            ("a\tb\nmalformed\n", 0, "fixture row bound exceeded"),
        ];
        for (content, max_rows, expected) in cases {
            let path = directory.write("table.tsv", content);
            assert_eq!(
                table_text(&path, &["a", "b"], max_rows)
                    .unwrap_err()
                    .to_string(),
                expected
            );
            assert_eq!(
                table(&path, &["a", "b"], max_rows).unwrap_err().to_string(),
                expected
            );
        }
        let content = "a\tb\r\nleft\t\r\nright\tvalue";
        let path = directory.write("table.tsv", content);
        assert_eq!(table_text(&path, &["a", "b"], 2).unwrap(), content);
        assert_eq!(
            table(&path, &["a", "b"], 2).unwrap(),
            vec![
                vec!["left".to_owned(), String::new()],
                vec!["right".to_owned(), "value".to_owned()],
            ]
        );
        for length in [4096, 4097] {
            let path =
                directory.write("table.tsv", format!("a\tb\nleft\t{}\n", "x".repeat(length)));
            let result = table_text(&path, &["a", "b"], 1);
            if length == 4096 {
                assert!(result.is_ok());
            } else {
                assert_eq!(result.unwrap_err().to_string(), INVALID_FIELD);
            }
        }
        let path = directory.write("table.tsv", b"a\tb\nleft\t\xff\n");
        assert!(table_text(&path, &["a", "b"], 1).is_err());
        let path = directory.write("table.tsv", "1234");
        assert_eq!(
            bounded_read(&path, 3).unwrap_err().to_string(),
            "input file exceeds its byte bound or is not a regular file"
        );
        assert_eq!(identifier(&"x".repeat(256)).unwrap().len(), 256);
        assert_eq!(
            identifier(&"x".repeat(257)).unwrap_err().to_string(),
            "blank, oversized or unsafe fixture identifier"
        );
    }

    #[test]
    fn borrowed_rows_preserve_full_ordered_axes_zero_and_na_outputs() {
        let directory = FixtureDirectory::new();
        let signals = directory.write(
            "signals.tsv",
            format!(
                "{SIGNAL_HEADER}{}",
                concat!(
                    "sample-z\tcg-z\tGrn\t50\t50\n",
                    "sample-z\tcg-a\tRed\t300\t300\n",
                    "sample-z\tcg-m\tII\tNA\t300\n",
                    "sample-a\tcg-z\tGrn\t100\t100\n",
                    "sample-a\tcg-a\tRed\t0\t400\n",
                    "sample-a\tcg-m\tII\t100\t200\n",
                )
            ),
        );
        let controls = directory.write(
            "controls.tsv",
            format!(
                "{CONTROL_HEADER}{}",
                concat!(
                    "sample-z\tneg-z\t100\t200\n",
                    "sample-z\tneg-a\t100\t200\n",
                    "sample-a\tneg-z\t100\t200\n",
                    "sample-a\tneg-a\t100\t200\n",
                )
            ),
        );
        detect_mode(&signals, &controls, &directory.output(), None).unwrap();
        assert_eq!(
            fs::read_to_string(directory.0.join("output/detection.tsv")).unwrap(),
            concat!(
                "assay_id\tprobe_id\tp\tpassing\tmissing\n",
                "sample-z\tcg-z\t1.00000000000000000e0\tFALSE\tFALSE\n",
                "sample-z\tcg-a\t0.00000000000000000e0\tTRUE\tFALSE\n",
                "sample-z\tcg-m\tNA\tFALSE\tTRUE\n",
                "sample-a\tcg-z\t0.00000000000000000e0\tTRUE\tFALSE\n",
                "sample-a\tcg-a\tNA\tFALSE\tTRUE\n",
                "sample-a\tcg-m\t0.00000000000000000e0\tTRUE\tFALSE\n",
            )
        );
        assert_eq!(
            fs::read_to_string(directory.0.join("output/background.tsv")).unwrap(),
            concat!(
                "assay_id\tchannel\tlocation\tscale\tpresent\tmissing\n",
                "sample-z\tGrn\t1.00000000000000000e2\t0.00000000000000000e0\t2\t0\n",
                "sample-z\tRed\t2.00000000000000000e2\t0.00000000000000000e0\t2\t0\n",
                "sample-a\tGrn\t1.00000000000000000e2\t0.00000000000000000e0\t2\t0\n",
                "sample-a\tRed\t2.00000000000000000e2\t0.00000000000000000e0\t2\t0\n",
            )
        );
        let timed = directory.0.join("timed");
        let mut times = Vec::new();
        detect_mode(
            &signals,
            &controls,
            timed.to_str().unwrap(),
            Some(&mut times),
        )
        .unwrap();
        for name in ["detection.tsv", "background.tsv"] {
            assert_eq!(
                fs::read(directory.0.join("output").join(name)).unwrap(),
                fs::read(timed.join(name)).unwrap()
            );
        }
        let text = String::from_utf8(times).unwrap();
        let mut rows = text.lines();
        assert_eq!(
            rows.next(),
            Some("assays\tloci\tcontrols\tstage\telapsed_ns")
        );
        let mut previous = 0;
        for name in ["parse_signals", "join_controls", "detect", "export"] {
            let row = rows.next().unwrap();
            let ns = row
                .strip_prefix(&format!("2\t3\t2\t{name}\t"))
                .unwrap()
                .parse::<u128>()
                .unwrap();
            assert!(ns >= previous);
            previous = ns;
        }
        assert_eq!(rows.next(), None);
        let mut retry = Vec::new();
        assert!(
            detect_mode(
                &signals,
                &controls,
                timed.to_str().unwrap(),
                Some(&mut retry)
            )
            .is_err()
        );
        assert!(retry.is_empty());
    }

    #[test]
    fn timing_accepts_ties_but_rejects_reversals_and_failed_writes() {
        let mut bytes = Vec::new();
        assert!(write_detection_times(&mut bytes, 1, 3, 2, [1, 2, 1, 4]).is_err());
        assert!(bytes.is_empty());
        write_detection_times(&mut bytes, 1, 3, 2, [0, 1, 1, 4]).unwrap();
        assert!(bytes.ends_with(b"1\t3\t2\texport\t4\n"));
        let mut full = &mut [0_u8; 10][..];
        assert!(write_detection_times(&mut full, 1, 3, 2, [0, 1, 1, 4]).is_err());
    }

    #[test]
    fn timing_flush_failure_preserves_the_committed_output_pair() {
        struct FlushFailure;
        impl Write for FlushFailure {
            fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
                Ok(buf.len())
            }
            fn flush(&mut self) -> std::io::Result<()> {
                Err(std::io::Error::other("timing flush failed"))
            }
        }
        let directory = FixtureDirectory::new();
        let signals = directory.write("signals.tsv", format!("{SIGNAL_HEADER}a\tp\tGrn\t50\t50\n"));
        let controls = directory.write(
            "controls.tsv",
            format!("{CONTROL_HEADER}a\tc\t100\t200\na\td\t100\t200\n"),
        );
        let output = directory.output();
        let error = detect_mode(&signals, &controls, &output, Some(&mut FlushFailure)).unwrap_err();
        assert_eq!(error.to_string(), "timing flush failed");
        assert!(Path::new(&output).join("detection.tsv").is_file());
        assert!(Path::new(&output).join("background.tsv").is_file());
        assert!(!staging_path(Path::new(&output)).exists());
    }

    #[test]
    fn detection_rejections_keep_error_precedence_and_do_not_create_output() {
        let directory = FixtureDirectory::new();
        let signal = "sample-z\tcg-z\tGrn\t50\t50\n";
        let control = "sample-z\tneg-z\t100\t200\n";
        let cases = [
            (
                "sample-z\tcg-z\tinvalid\t50\t50\nsample-z\tshort\n",
                control,
                INVALID_FIELD,
            ),
            (
                "sample-z\tcg-z\tinvalid\t50\t50\n",
                control,
                "unrecognized native detection design",
            ),
            (
                "sample-z\tcg-z\tGrn\tNaN\t50\n",
                control,
                "invalid digit found in string",
            ),
            (
                "sample-z\tcg-z\tGrn\t65536\t50\n",
                control,
                "number too large to fit in target type",
            ),
            (
                "sample-z\tcg-z\tGrn\t50\t50\nsample-z\tcg-z\tinvalid\t50\t50\n",
                control,
                "probe axis is oversized or duplicated",
            ),
            (
                concat!(
                    "sample-z\tcg-z\tGrn\t50\t50\n",
                    "sample-a\tcg-z\tGrn\t50\t50\n",
                    "sample-z\tcg-z\tGrn\t50\t50\n",
                ),
                control,
                "assay axis is oversized, duplicated or noncontiguous",
            ),
            (
                "\tcg-z\tGrn\t50\t50\n",
                control,
                "blank, oversized or unsafe fixture identifier",
            ),
            (
                "sample-z\t\tGrn\t50\t50\n",
                control,
                "blank, oversized or unsafe fixture identifier",
            ),
            (signal, "unknown\tneg-z\t100\t200\nshort\n", INVALID_FIELD),
            (
                signal,
                "unknown\tneg-z\t100\t200\n",
                "control assay is absent from signal axis",
            ),
            (
                signal,
                "sample-z\tneg-z\t100\t200\nsample-z\tneg-z\t100\t200\n",
                "negative-control axis is oversized or duplicated",
            ),
            (
                "sample-z\tcg-z\tGrn\t50\t50\nsample-a\tcg-z\tGrn\t50\t50\n",
                "sample-a\tneg-z\t100\t200\nsample-z\tneg-z\t100\t200\n",
                "negative-control assay order differs",
            ),
            (
                "sample-z\tcg-z\tGrn\t50\t50\nsample-a\tcg-a\tGrn\t50\t50\n",
                "sample-z\tneg-z\t100\t200\nsample-a\tneg-z\t100\t200\n",
                "full ordered assay feature/control axes disagree",
            ),
        ];
        for (signal_rows, control_rows, expected) in cases {
            let signals = directory.write("signals.tsv", format!("{SIGNAL_HEADER}{signal_rows}"));
            let controls =
                directory.write("controls.tsv", format!("{CONTROL_HEADER}{control_rows}"));
            assert_eq!(
                detect_mode(&signals, &controls, &directory.output(), None)
                    .unwrap_err()
                    .to_string(),
                expected
            );
            let mut times = Vec::new();
            assert_eq!(
                detect_mode(&signals, &controls, &directory.output(), Some(&mut times))
                    .unwrap_err()
                    .to_string(),
                expected
            );
            assert!(times.is_empty());
            assert!(!Path::new(&directory.output()).exists());
        }
        let signals = directory.write(
            "signals.tsv",
            format!("{SIGNAL_HEADER}sample-z\tcg-z\tinvalid\t50\t50\n"),
        );
        assert_eq!(
            detect_mode(&signals, "absent-controls.tsv", &directory.output(), None)
                .unwrap_err()
                .to_string(),
            "unrecognized native detection design"
        );
    }
}
