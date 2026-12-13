//! Diagnostic stage exports through the existing IDAT and preprocessing APIs.
//! Usage: qualify_technical_array PLATFORM ORDERING Q GREEN RED BARCODE NEW_DIR
//! PLATFORM is EPIC or EPICv2. IDATs and ordering may be plain or gzip encoded.
//! Q is a complete ordered TSV with header `Probe_ID\tQ` and literal 0/1 bits.
//! Outputs contain technical-array observations and must remain private.
//!
//! Export success is not C/R parity. Existing D/P/B methods are unchanged:
//! Rust D currently uses Type-I/II pools and a Red-to-Green transform; Rust P/B
//! have no external background-mask input. Their behavior differs from the
//! pinned C implementation. The beta formula after D/P/B also remains the
//! existing Rust formula. The receiving comparator must report those results.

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

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 7 {
        return Err(invalid(
            "expected PLATFORM ORDERING Q GREEN RED EXPECTED_BARCODE NEW_OUTPUT_DIR",
        ));
    }
    let platform = args[0]
        .to_str()
        .ok_or_else(|| invalid("invalid platform"))?;
    let expected_rows = match platform {
        "EPIC" => 866_553,
        "EPICv2" => 937_690,
        _ => return Err(invalid("supported platforms are EPIC and EPICv2")),
    };
    let barcode = args[5].to_str().ok_or_else(|| invalid("invalid barcode"))?;
    let limits = Limits {
        max_bytes: MAX_BYTES,
        max_entries: 1_500_000,
        ..Limits::default()
    };
    let ordering_source = read_bounded(Path::new(&args[1]), MAX_BYTES)?;
    let ordering = decode_input(&ordering_source, limits).map_err(invalid)?;
    let manifest = parse_manifest(&ordering, expected_rows)?;
    let q_bytes = read_bounded(Path::new(&args[2]), MAX_BYTES)?;
    let quality_mask = parse_quality_mask(&q_bytes, &manifest)?;
    let green_source = read_bounded(Path::new(&args[3]), MAX_BYTES)?;
    let red_source = read_bounded(Path::new(&args[4]), MAX_BYTES)?;
    let green_bytes = decode_input(&green_source, limits).map_err(invalid)?;
    let red_bytes = decode_input(&red_source, limits).map_err(invalid)?;
    let green = Idat::parse(&green_bytes, limits).map_err(invalid)?;
    let red = Idat::parse(&red_bytes, limits).map_err(invalid)?;
    validate_pair(&green, &red, barcode)?;
    let raw = extract_raw_signals(&green, &red, &manifest, 0).map_err(invalid)?;
    let mut assay = PreprocessedAssay::from_raw(&raw);
    let options = QcdpbOptions::default();
    let output = PathBuf::from(&args[6]);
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
    writeln!(metadata, "dye_bias\texisting_nonlinear")?;
    writeln!(metadata, "detection_threshold\t{}", options.pval_threshold)?;
    writeln!(metadata, "noob_offset\t{}", options.noob_offset)?;
    writeln!(metadata, "scope\texisting_method_diagnostic_exports_only")?;
    writeln!(metadata, "parity_accepted\tfalse")?;
    metadata.flush()?;

    // Public stage calls preserve intermediate values. No algorithm, mask
    // policy, p-value, beta formula or parameter is supplied by this adapter.
    export_stage(&output, "raw", &assay)?;
    assay.apply_quality_mask(&quality_mask).map_err(invalid)?;
    export_stage(&output, "Q", &assay)?;
    assay.infer_infinium_i_channel(ChannelInferenceOptions::default());
    export_stage(&output, "QC", &assay)?;
    assay.dye_bias_corr_nonlinear().map_err(invalid)?;
    export_stage(&output, "QCD", &assay)?;
    assay
        .detection_poobah(options.pval_threshold)
        .map_err(invalid)?;
    export_stage(&output, "QCDP", &assay)?;
    assay
        .background_noob(options.noob_offset)
        .map_err(invalid)?;
    export_stage(&output, "QCDPB", &assay)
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
