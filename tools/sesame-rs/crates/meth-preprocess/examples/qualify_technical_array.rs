//! Diagnostic stage exports through the existing IDAT and preprocessing APIs.
//! Usage: qualify_technical_array PLATFORM ORDERING Q BACKGROUND GREEN RED BARCODE NEW_DIR [--stage-times]
//! Optional aggregate stage clocks go to stdout only after all exports have finished.
//! PLATFORM is EPIC, EPICv2 or HM450. IDATs and ordering may be plain or gzip encoded.
//! Q is a complete ordered TSV with header `Probe_ID\tQ` and literal 0/1 bits.
//! Outputs contain technical-array observations and must remain private.
//!
//! BACKGROUND has complete ordered Probe_ID, background_excluded and
//! negative_control columns with literal 0/1 bits.
//! Export success is not C/R parity. D/P/B execute the reviewed repair
//! candidate against explicit background metadata. The receiving comparator
//! must still qualify every stage and retain any numerical or masking hold.

use meth_io::{
    Idat, Limits, ProbeChannel, ProbeManifest, ProbeSpec, decode_input, extract_raw_signals,
};
use meth_preprocess::{ChannelInferenceOptions, PreprocessedAssay, QcdpbOptions};
use std::fs::{self, File};
use std::io::{self, BufWriter, Read, Write};
use std::path::{Path, PathBuf};

const MAX_BYTES: usize = 128 * 1024 * 1024;
const MAX_LINE_BYTES: usize = 512;
const MAX_PROBES: usize = 1_000_000;
const STAGE_HEADER: &str =
    "probe_id\tchannel\tmethylated\tunmethylated\tbeta\tunmasked_beta\tdetection_p\tmask\tflags";

fn invalid(error: impl std::fmt::Debug) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, format!("{error:?}"))
}

fn read_bounded(path: &Path, limit: usize) -> io::Result<Vec<u8>> {
    let metadata = fs::symlink_metadata(path)?;
    if !metadata.file_type().is_file() || metadata.len() > limit as u64 {
        return Err(invalid("expected a regular file within the byte bound"));
    }
    let mut bytes = Vec::new();
    File::open(path)?
        .take(limit as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit || bytes.len() as u64 != metadata.len() {
        return Err(invalid("input size changed or exceeds the byte bound"));
    }
    Ok(bytes)
}

fn table_lines<'a>(
    bytes: &'a [u8],
    expected_header: &str,
) -> io::Result<impl Iterator<Item = &'a str>> {
    if bytes.len() > MAX_BYTES || !bytes.is_ascii() || !bytes.ends_with(b"\n") {
        return Err(invalid("expected bounded ASCII TSV with a final newline"));
    }
    let text = std::str::from_utf8(bytes).map_err(invalid)?;
    let mut lines = text.lines();
    if lines.next() != Some(expected_header) {
        return Err(invalid("table header differs"));
    }
    Ok(lines)
}

fn address(value: &str) -> io::Result<Option<u32>> {
    if value == "NA" {
        return Ok(None);
    }
    if value.is_empty() || !value.bytes().all(|byte| byte.is_ascii_digit()) {
        return Err(invalid("invalid literal bead address"));
    }
    value.parse().map(Some).map_err(invalid)
}

fn parse_manifest(bytes: &[u8], expected_rows: usize) -> io::Result<ProbeManifest> {
    if expected_rows == 0 || expected_rows > MAX_PROBES {
        return Err(invalid("invalid manifest row bound"));
    }
    let mut probes = Vec::with_capacity(expected_rows);
    for line in table_lines(bytes, "Probe_ID\tM\tU\tcol")? {
        if line.len() > MAX_LINE_BYTES || probes.len() >= expected_rows {
            return Err(invalid("manifest line or row bound exceeded"));
        }
        let fields: Vec<_> = line.split('\t').collect();
        let [id, m, u, channel] = fields.as_slice() else {
            return Err(invalid("manifest width differs"));
        };
        probes.push(ProbeSpec {
            probe_id: (*id).to_owned(),
            m_address: address(m)?,
            u_address: address(u)?,
            channel: match *channel {
                "G" => ProbeChannel::Green,
                "R" => ProbeChannel::Red,
                "2" => ProbeChannel::TypeII,
                _ => return Err(invalid("invalid manifest channel")),
            },
        });
    }
    if probes.len() != expected_rows {
        return Err(invalid("manifest row count differs"));
    }
    ProbeManifest::try_new(probes).map_err(invalid)
}

fn parse_quality_mask(bytes: &[u8], manifest: &ProbeManifest) -> io::Result<Vec<bool>> {
    let mut mask = Vec::with_capacity(manifest.len());
    for line in table_lines(bytes, "Probe_ID\tQ")? {
        if line.len() > MAX_LINE_BYTES || mask.len() >= manifest.len() {
            return Err(invalid("Q line or row bound exceeded"));
        }
        let fields: Vec<_> = line.split('\t').collect();
        let [id, bit] = fields.as_slice() else {
            return Err(invalid("Q table width differs"));
        };
        if *id != manifest.probe_ids()[mask.len()] {
            return Err(invalid("Q full identity or order differs"));
        }
        mask.push(match *bit {
            "0" => false,
            "1" => true,
            _ => return Err(invalid("Q must contain literal 0/1 bits")),
        });
    }
    if mask.len() != manifest.len() {
        return Err(invalid("Q row count differs"));
    }
    Ok(mask)
}

fn parse_background(bytes: &[u8], manifest: &ProbeManifest) -> io::Result<(Vec<bool>, Vec<bool>)> {
    let mut excluded = Vec::with_capacity(manifest.len());
    let mut negative = Vec::with_capacity(manifest.len());
    for line in table_lines(bytes, "Probe_ID\tbackground_excluded\tnegative_control")? {
        if line.len() > MAX_LINE_BYTES || excluded.len() >= manifest.len() {
            return Err(invalid("background line or row bound exceeded"));
        }
        let fields: Vec<_> = line.split('\t').collect();
        let [id, background_bit, negative_bit] = fields.as_slice() else {
            return Err(invalid("background table width differs"));
        };
        if *id != manifest.probe_ids()[excluded.len()] {
            return Err(invalid("background full identity or order differs"));
        }
        let bit = |value| match value {
            "0" => Ok(false),
            "1" => Ok(true),
            _ => Err(invalid("background tracks require literal 0/1 bits")),
        };
        excluded.push(bit(*background_bit)?);
        negative.push(bit(*negative_bit)?);
    }
    if excluded.len() != manifest.len() {
        return Err(invalid("background row count differs"));
    }
    Ok((excluded, negative))
}

fn validate_pair(green: &Idat<'_>, red: &Idat<'_>, barcode: &str) -> io::Result<()> {
    if barcode.is_empty()
        || barcode.len() > 64
        || !barcode.bytes().all(|byte| byte.is_ascii_graphic())
        || green.barcode() != Some(barcode.as_bytes())
        || red.barcode() != Some(barcode.as_bytes())
    {
        return Err(invalid(
            "both internal IDAT barcodes must match the declared barcode",
        ));
    }
    green.require_same_addresses(red).map_err(invalid)
}

fn number(value: f64) -> io::Result<String> {
    if value.is_nan() {
        Ok("NA".to_owned())
    } else if value.is_finite() {
        // Rust Display emits a shortest decimal that round-trips to this f64.
        Ok(value.to_string())
    } else {
        Err(invalid("infinite value in stage export"))
    }
}

fn write_stage(writer: &mut impl Write, assay: &PreprocessedAssay) -> io::Result<()> {
    writeln!(writer, "{STAGE_HEADER}")?;
    for (row, id) in assay.probe_ids().iter().enumerate() {
        let probe = &assay.probes()[row];
        let channel = match probe.active_channel {
            Some(ProbeChannel::Green) => "G",
            Some(ProbeChannel::Red) => "R",
            Some(ProbeChannel::TypeII) => "2",
            None => "NA",
        };
        let (methylated, unmethylated) = assay.corrected_in_band(row).unwrap();
        writeln!(
            writer,
            "{id}\t{channel}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            number(methylated.unwrap_or(f64::NAN))?,
            number(unmethylated.unwrap_or(f64::NAN))?,
            number(assay.betas()[row])?,
            number(assay.unmasked_betas()[row])?,
            number(assay.detection_pvals()[row])?,
            u8::from(probe.masked),
            assay.flags()[row].bits(),
        )?;
    }
    Ok(())
}

fn export_stage(directory: &Path, stage: &str, assay: &PreprocessedAssay) -> io::Result<()> {
    let mut writer = BufWriter::new(File::create_new(directory.join(format!("{stage}.tsv")))?);
    write_stage(&mut writer, assay)?;
    writer.flush()
}

fn stage_times(args: &[std::ffi::OsString]) -> io::Result<bool> {
    match args.len() {
        8 => Ok(false),
        9 if args[8] == "--stage-times" => Ok(true),
        _ => Err(invalid(
            "expected PLATFORM ORDERING Q BACKGROUND GREEN RED EXPECTED_BARCODE NEW_OUTPUT_DIR [--stage-times]",
        )),
    }
}

fn write_times(
    writer: &mut impl Write,
    platform: &str,
    rows: usize,
    samples: &[(&str, u128)],
) -> io::Result<()> {
    writeln!(writer, "platform\trows\tstage\telapsed_ns")?;
    for (name, ns) in samples {
        writeln!(writer, "{platform}\t{rows}\t{name}\t{ns}")?;
    }
    writer.flush()
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let profile = stage_times(&args)?;
    let platform = args[0]
        .to_str()
        .ok_or_else(|| invalid("invalid platform"))?;
    let expected_rows = match platform {
        "HM450" => 486_427,
        "EPIC" => 866_553,
        "EPICv2" => 937_690,
        _ => return Err(invalid("supported platforms are HM450, EPIC and EPICv2")),
    };
    let barcode = args[6].to_str().ok_or_else(|| invalid("invalid barcode"))?;
    let limits = Limits {
        max_bytes: MAX_BYTES,
        max_entries: 1_500_000,
        ..Limits::default()
    };
    // Record cumulative offsets. Formatting stays outside every measured interval.
    let mut samples = Vec::new();
    let start = profile.then(std::time::Instant::now);
    let mut mark = |name| {
        if let Some(origin) = start {
            samples.push((name, origin.elapsed().as_nanos()));
        }
    };
    let ordering_source = read_bounded(Path::new(&args[1]), MAX_BYTES)?;
    mark("read_ordering");
    let ordering = decode_input(&ordering_source, limits).map_err(invalid)?;
    let manifest = parse_manifest(&ordering, expected_rows)?;
    mark("parse_manifest");
    let q_bytes = read_bounded(Path::new(&args[2]), MAX_BYTES)?;
    let quality_mask = parse_quality_mask(&q_bytes, &manifest)?;
    mark("read_quality_mask");
    let background_bytes = read_bounded(Path::new(&args[3]), MAX_BYTES)?;
    let (excluded, negative) = parse_background(&background_bytes, &manifest)?;
    mark("read_background");
    let green_source = read_bounded(Path::new(&args[4]), MAX_BYTES)?;
    let red_source = read_bounded(Path::new(&args[5]), MAX_BYTES)?;
    mark("read_channels");
    let green_bytes = decode_input(&green_source, limits).map_err(invalid)?;
    let red_bytes = decode_input(&red_source, limits).map_err(invalid)?;
    mark("decode_channels");
    let green = Idat::parse(&green_bytes, limits).map_err(invalid)?;
    let red = Idat::parse(&red_bytes, limits).map_err(invalid)?;
    mark("parse_idats");
    validate_pair(&green, &red, barcode)?;
    mark("validate_pair");
    let raw = extract_raw_signals(&green, &red, &manifest, 0).map_err(invalid)?;
    mark("extract_signals");
    let mut assay = PreprocessedAssay::from_raw(&raw);
    assay
        .configure_background(manifest.probe_ids(), &excluded, &negative)
        .map_err(invalid)?;
    let options = QcdpbOptions::default();
    mark("prepare_assay");
    let output = PathBuf::from(&args[7]);
    fs::create_dir(&output)?;
    let mut metadata = BufWriter::new(File::create_new(output.join("metadata.tsv"))?);
    writeln!(metadata, "field\tvalue")?;
    writeln!(metadata, "platform\t{platform}")?;
    writeln!(metadata, "verified_internal_barcode\t{barcode}")?;
    writeln!(metadata, "green_idat_rows\t{}", green.len())?;
    writeln!(metadata, "red_idat_rows\t{}", red.len())?;
    writeln!(metadata, "green_source_bytes\t{}", green_source.len())?;
    writeln!(metadata, "red_source_bytes\t{}", red_source.len())?;
    writeln!(metadata, "green_decoded_bytes\t{}", green_bytes.len())?;
    writeln!(metadata, "red_decoded_bytes\t{}", red_bytes.len())?;
    writeln!(metadata, "ordered_address_pairing\tidentical")?;
    writeln!(metadata, "manifest_rows\t{}", manifest.len())?;
    writeln!(
        metadata,
        "quality_mask_set_rows\t{}",
        quality_mask.iter().filter(|&&value| value).count()
    )?;
    writeln!(metadata, "minimum_beads\t0")?;
    writeln!(metadata, "stages\traw,Q,QC,QCD,QCDP,QCDPB")?;
    writeln!(metadata, "dye_bias\tsymmetric_type_i_midpoint_candidate")?;
    writeln!(metadata, "detection_threshold\t{}", options.pval_threshold)?;
    writeln!(metadata, "noob_offset\t{}", options.noob_offset)?;
    writeln!(metadata, "scope\tmethod_repair_candidate_exports")?;
    writeln!(
        metadata,
        "background_excluded_rows\t{}",
        excluded.iter().filter(|&&v| v).count()
    )?;
    writeln!(
        metadata,
        "negative_control_rows\t{}",
        negative.iter().filter(|&&v| v).count()
    )?;
    writeln!(metadata, "parity_accepted\tfalse")?;
    metadata.flush()?;
    mark("metadata");

    // Public stage calls preserve intermediate values. The adapter supplies
    // metadata selections, with no numerical algorithm or fitted parameters.
    export_stage(&output, "raw", &assay)?;
    mark("export_raw");
    assay.apply_quality_mask(&quality_mask).map_err(invalid)?;
    mark("quality_mask");
    export_stage(&output, "Q", &assay)?;
    mark("export_Q");
    assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    mark("infer_channel");
    export_stage(&output, "QC", &assay)?;
    mark("export_QC");
    assay.dye_bias_corr_nonlinear().map_err(invalid)?;
    mark("dye_bias");
    export_stage(&output, "QCD", &assay)?;
    mark("export_QCD");
    assay
        .detection_poobah(options.pval_threshold)
        .map_err(invalid)?;
    mark("detection");
    export_stage(&output, "QCDP", &assay)?;
    mark("export_QCDP");
    assay
        .background_noob(options.noob_offset)
        .map_err(invalid)?;
    mark("background");
    export_stage(&output, "QCDPB", &assay)?;
    mark("export_QCDPB");
    if profile {
        write_times(&mut io::stdout().lock(), platform, expected_rows, &samples)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    const ORDERING: &str =
        "Probe_ID\tM\tU\tcol\ncg00000001_TC21\t101\t102\tG\nch.1.1\tNA\t101\t2\n";

    fn idat_bytes(addresses: [u32; 2], means: [u16; 2], barcode: &str) -> Vec<u8> {
        let fields = [
            (1000_u16, 2_u32.to_le_bytes().to_vec()),
            (
                102,
                addresses.into_iter().flat_map(u32::to_le_bytes).collect(),
            ),
            (103, vec![0; 4]),
            (104, means.into_iter().flat_map(u16::to_le_bytes).collect()),
            (107, vec![5; 2]),
            (
                402,
                [vec![barcode.len() as u8], barcode.as_bytes().to_vec()].concat(),
            ),
        ];
        let mut output = b"IDAT".to_vec();
        output.extend(3_u64.to_le_bytes());
        output.extend((fields.len() as u32).to_le_bytes());
        let mut offset = 16 + fields.len() as u64 * 10;
        for (code, bytes) in &fields {
            output.extend(code.to_le_bytes());
            output.extend(offset.to_le_bytes());
            offset += bytes.len() as u64;
        }
        for (_, bytes) in fields {
            output.extend(bytes);
        }
        output
    }

    #[test]
    fn stage_option_preserves_the_original_arguments() {
        let mut args = vec![std::ffi::OsString::from("fixed"); 8];
        assert!(!stage_times(&args).unwrap());
        args.push("--stage-times".into());
        assert!(stage_times(&args).unwrap());
        args.push("--stage-times".into());
        assert!(stage_times(&args).is_err());
        assert!(stage_times(&args[..7]).is_err());
        args[8] = "--other".into();
        assert!(stage_times(&args[..9]).is_err());
    }

    #[test]
    fn stage_profile_preserves_order_and_equal_ticks() {
        let rows = [
            ("read_ordering", 0),
            ("parse_manifest", 35),
            ("read_quality_mask", 35),
        ];
        let mut bytes = Vec::new();
        write_times(&mut bytes, "EPICv2", 937690, &rows).unwrap();
        assert_eq!(
            bytes,
            b"platform\trows\tstage\telapsed_ns\nEPICv2\t937690\tread_ordering\t0\nEPICv2\t937690\tparse_manifest\t35\nEPICv2\t937690\tread_quality_mask\t35\n"
        );
    }

    #[test]
    fn stage_profile_propagates_incomplete_output() {
        let mut bytes = [0_u8; 42];
        let rows = [("read_ordering", 2)];
        let failure = write_times(&mut &mut bytes[..], "EPIC", 866553, &rows).unwrap_err();
        assert_eq!(failure.kind(), io::ErrorKind::WriteZero);
    }

    #[test]
    fn background_selection_rejects_bad_order_bits_and_width() {
        let manifest = parse_manifest(ORDERING.as_bytes(), 2).unwrap();
        let header = "Probe_ID\tbackground_excluded\tnegative_control\n";
        let ids = manifest.probe_ids();
        let valid = format!("{header}{}\t1\t0\n{}\t0\t1\n", ids[0], ids[1]);
        assert_eq!(
            parse_background(valid.as_bytes(), &manifest).unwrap(),
            (vec![true, false], vec![false, true])
        );
        let swapped = format!("{header}{}\t1\t0\n{}\t0\t1\n", ids[1], ids[0]);
        assert!(parse_background(swapped.as_bytes(), &manifest).is_err());
        assert!(parse_background(valid.replace("\t1\t0", "\t2\t0").as_bytes(), &manifest).is_err());
        assert!(parse_background(valid.replace("\t0\t1", "\t0").as_bytes(), &manifest).is_err());
        assert!(parse_background(header.as_bytes(), &manifest).is_err());
    }

    fn example_assay() -> PreprocessedAssay {
        let manifest = parse_manifest(ORDERING.as_bytes(), 2).unwrap();
        let green_bytes = idat_bytes([101, 102], [6, 2], "1234");
        let red_bytes = idat_bytes([101, 102], [1, 1], "1234");
        let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
        let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
        let raw = extract_raw_signals(&green, &red, &manifest, 0).unwrap();
        PreprocessedAssay::from_raw(&raw)
    }

    struct TemporaryDirectory(PathBuf);

    impl TemporaryDirectory {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let path = std::env::temp_dir().join(format!(
                "technical-array-adapter-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }

    impl Drop for TemporaryDirectory {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn manifest_keeps_full_identity_and_rejects_malformed_or_incomplete_rows() {
        let manifest = parse_manifest(ORDERING.as_bytes(), 2).unwrap();
        assert_eq!(manifest.probe_ids(), ["cg00000001_TC21", "ch.1.1"]);
        assert_eq!(manifest.probes()[1].m_address, None);
        assert_eq!(manifest.probes()[1].u_address, Some(101));
        assert_eq!(manifest.probes()[1].channel, ProbeChannel::TypeII);
        for changed in [
            ORDERING.replace("Probe_ID", "probe_id"),
            ORDERING.replace("ch.1.1", "cg00000001_TC21"),
            ORDERING.replace("101", "+101"),
            ORDERING.replace("101", "0"),
            ORDERING.replace("\tG\n", "\tX\n"),
            ORDERING.replace("\tNA\t", "\t102\t"),
            ORDERING.replace("cg00000001_TC21", &"x".repeat(MAX_LINE_BYTES)),
            ORDERING.trim_end().to_owned(),
            format!("{ORDERING}extra\tNA\t101\t2\n"),
        ] {
            assert!(parse_manifest(changed.as_bytes(), 2).is_err());
        }
        assert!(parse_manifest(ORDERING.as_bytes(), 3).is_err());
        assert!(parse_manifest(ORDERING.as_bytes(), 0).is_err());
        assert!(parse_manifest(ORDERING.as_bytes(), MAX_PROBES + 1).is_err());
    }

    #[test]
    fn q_mask_requires_every_ordered_full_id_and_binary_bit() {
        let manifest = parse_manifest(ORDERING.as_bytes(), 2).unwrap();
        let valid = "Probe_ID\tQ\ncg00000001_TC21\t1\nch.1.1\t0\n";
        assert_eq!(
            parse_quality_mask(valid.as_bytes(), &manifest).unwrap(),
            [true, false]
        );
        for changed in [
            valid.replace("cg00000001_TC21", "cg00000001"),
            valid.replace("\t1\n", "\t2\n"),
            valid.replace("\t1\n", "\ttrue\n"),
            valid.replace("\t1\n", "\t1\textra\n"),
            "Probe_ID\tQ\nch.1.1\t0\ncg00000001_TC21\t1\n".to_owned(),
            "Probe_ID\tQ\ncg00000001_TC21\t1\n".to_owned(),
            format!("{valid}extra\t0\n"),
        ] {
            assert!(parse_quality_mask(changed.as_bytes(), &manifest).is_err());
        }
    }

    #[test]
    fn barcode_and_ordered_address_checks_are_independent() {
        let green_bytes = idat_bytes([101, 102], [6, 2], "1234");
        let green = Idat::parse(&green_bytes, Limits::default()).unwrap();
        for (addresses, barcode, accepted) in [
            ([101, 102], "1234", true),
            ([101, 102], "5678", false),
            ([102, 101], "1234", false),
        ] {
            let red_bytes = idat_bytes(addresses, [1, 1], barcode);
            let red = Idat::parse(&red_bytes, Limits::default()).unwrap();
            assert_eq!(validate_pair(&green, &red, "1234").is_ok(), accepted);
        }
        assert!(validate_pair(&green, &green, "").is_err());
        assert!(validate_pair(&green, &green, "other").is_err());
    }

    #[test]
    fn stage_export_keeps_held_rows_and_original_numeric_observations() {
        let mut assay = example_assay();
        assay.apply_quality_mask(&[true, false]).unwrap();
        let mut bytes = Vec::new();
        write_stage(&mut bytes, &assay).unwrap();
        let text = String::from_utf8(bytes).unwrap();
        let rows: Vec<_> = text.lines().collect();
        assert_eq!(rows.len(), 3);
        assert_eq!(rows[0], STAGE_HEADER);
        assert_eq!(rows[1], "cg00000001_TC21\tG\t6\t2\tNA\t0.75\tNA\t1\t3");
        let unheld: Vec<_> = rows[2].split('\t').collect();
        assert_eq!(&unheld[..4], &["ch.1.1", "2", "6", "1"]);
        assert_eq!(unheld[4].parse::<f64>().unwrap(), 6.0 / 7.0);
        assert_eq!(&unheld[6..], &["NA", "0", "1"]);
    }

    #[test]
    fn input_byte_bound_and_exclusive_stage_files_fail_closed() {
        let directory = TemporaryDirectory::new();
        let input = directory.0.join("input");
        fs::write(&input, b"1234").unwrap();
        assert_eq!(read_bounded(&input, 4).unwrap(), b"1234");
        assert!(read_bounded(&input, 3).is_err());
        assert!(read_bounded(&directory.0, 100).is_err());
        let stage = directory.0.join("raw.tsv");
        fs::write(&stage, b"preserved").unwrap();
        assert!(export_stage(&directory.0, "raw", &example_assay()).is_err());
        assert_eq!(fs::read(stage).unwrap(), b"preserved");
    }

    #[test]
    fn finite_numbers_round_trip_and_infinities_cannot_be_exported() {
        for value in [f64::MIN_POSITIVE, f64::MAX, 1.0 / 3.0, -0.0] {
            assert_eq!(
                number(value).unwrap().parse::<f64>().unwrap().to_bits(),
                value.to_bits()
            );
        }
        assert_eq!(number(f64::NAN).unwrap(), "NA");
        assert!(number(f64::INFINITY).is_err());
        assert!(number(f64::NEG_INFINITY).is_err());
    }
}
