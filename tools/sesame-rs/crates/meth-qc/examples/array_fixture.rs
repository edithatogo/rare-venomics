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

fn table(path: &str, header: &[&str], max_rows: usize) -> Result<Vec<Vec<String>>> {
    let content = String::from_utf8(bounded_read(path, TEXT_LIMIT)?)?;
    let mut lines = content.lines();
    if lines.next() != Some(header.join("\t").as_str()) {
        return Err("fixture header differs from the versioned contract".into());
    }
    let mut rows = Vec::new();
    for line in lines {
        if rows.len() >= max_rows {
            return Err("fixture row bound exceeded".into());
        }
        let fields: Vec<String> = line.split('\t').map(str::to_owned).collect();
        if fields.len() != header.len()
            || fields
                .iter()
                .any(|field| field.len() > 4096 || field.chars().any(char::is_control))
        {
            return Err("invalid fixture field count, length or control character".into());
        }
        rows.push(fields);
    }
    if rows.is_empty() {
        return Err("fixture has no data rows".into());
    }
    Ok(rows)
}

fn identifier(value: &str) -> Result<String> {
    if value.trim().is_empty() || value.len() > 256 || value.chars().any(char::is_control) {
        return Err("blank, oversized or unsafe fixture identifier".into());
    }
    Ok(value.to_owned())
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

fn output_file(directory: &str, name: &str) -> Result<BufWriter<File>> {
    Ok(BufWriter::new(File::create_new(
        Path::new(directory).join(name),
    )?))
}

fn write_detection(
    probabilities: &mut impl Write,
    backgrounds: &mut impl Write,
    assay: &str,
    probes: &[String],
    result: &NativeDetection,
) -> Result<()> {
    if probes.len() != result.probabilities().len() {
        return Err("output detection axis mismatch".into());
    }
    for (probe, &value) in probes.iter().zip(result.probabilities()) {
        writeln!(
            probabilities,
            "{assay}\t{probe}\t{}\t{}\t{}",
            number(value),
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

fn detection_outputs(directory: &str) -> Result<(BufWriter<File>, BufWriter<File>)> {
    fs::create_dir(directory)?;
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
            probe_id: identifier(&row[0])?,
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
            kind: identifier(&row[1])?,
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
        .map(|row| identifier(&row[0]))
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
}

#[derive(Default)]
struct DetectionAssay {
    id: String,
    probe_ids: Vec<String>,
    signals: Vec<DetectionSignal>,
    control_ids: Vec<String>,
    green: Vec<Option<u16>>,
    red: Vec<Option<u16>>,
}

fn detect_mode(signal_path: &str, control_path: &str, output: &str) -> Result<()> {
    let rows = table(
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
    let mut assays: Vec<DetectionAssay> = Vec::new();
    let mut seen_assays = HashSet::new();
    let mut seen_probes = HashSet::new();
    for row in rows {
        if assays.last().is_none_or(|assay| assay.id != row[0]) {
            if assays.len() >= MAX_BATCH_ASSAYS || !seen_assays.insert(identifier(&row[0])?) {
                return Err("assay axis is oversized, duplicated or noncontiguous".into());
            }
            assays.push(DetectionAssay {
                id: row[0].clone(),
                ..DetectionAssay::default()
            });
            seen_probes.clear();
        }
        let assay = assays.last_mut().ok_or("missing assay")?;
        let probe = identifier(&row[1])?;
        if !seen_probes.insert(probe.clone()) || assay.probe_ids.len() >= MAX_DETECTION_LOCI {
            return Err("probe axis is oversized or duplicated".into());
        }
        assay.probe_ids.push(probe);
        assay.signals.push(DetectionSignal {
            design: match row[2].as_str() {
                "Grn" => DetectionDesign::TypeIGreen,
                "Red" => DetectionDesign::TypeIRed,
                "II" => DetectionDesign::TypeII,
                _ => return Err("unrecognized native detection design".into()),
            },
            methylated: raw(&row[3])?,
            unmethylated: raw(&row[4])?,
        });
    }
    let controls = table(
        control_path,
        &["assay_id", "control_id", "green", "red"],
        MAX_BATCH_ASSAYS * MAX_NEGATIVE_CONTROLS,
    )?;
    let mut last_index = 0;
    let mut seen_controls = HashSet::new();
    for row in controls {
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
        let control = identifier(&row[1])?;
        let assay = &mut assays[index];
        if !seen_controls.insert(control.clone())
            || assay.control_ids.len() >= MAX_NEGATIVE_CONTROLS
        {
            return Err("negative-control axis is oversized or duplicated".into());
        }
        assay.control_ids.push(control);
        assay.green.push(raw(&row[2])?);
        assay.red.push(raw(&row[3])?);
    }
    for assay in &assays {
        if assay.probe_ids != assays[0].probe_ids
            || assay.control_ids != assays[0].control_ids
            || assay.control_ids.is_empty()
        {
            return Err("full ordered assay feature/control axes disagree".into());
        }
    }
    let results = assays
        .iter()
        .map(|assay| detect_native(&assay.signals, &assay.green, &assay.red))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let (mut detection, mut background) = detection_outputs(output)?;
    for (assay, result) in assays.iter().zip(&results) {
        write_detection(
            &mut detection,
            &mut background,
            &assay.id,
            &assay.probe_ids,
            result,
        )?;
    }
    detection.flush()?;
    background.flush()?;
    Ok(())
}

fn main() -> Result<()> {
    let arguments: Vec<_> = std::env::args().skip(1).collect();
    match arguments.as_slice() {
        [mode, signals, controls, output] if mode == "detect" => {
            detect_mode(signals, controls, output)
        }
        [mode, manifest, controls, pairs, output] if mode == "array" => {
            array_mode(manifest, controls, pairs, output)
        }
        _ => Err(
            "usage: array_fixture detect SIGNALS NEGATIVES OUT | array_fixture array MANIFEST CONTROLS PAIRS OUT"
                .into(),
        ),
    }
}
