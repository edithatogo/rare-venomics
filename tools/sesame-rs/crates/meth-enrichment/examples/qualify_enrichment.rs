// SPDX-License-Identifier: GPL-2.0-only
//! Receive the independent, hash-checked original-R exchange on a hosted runner.
//! No native result is generated from this executable.
use meth_enrichment::{
    AnnotationIdentity, AnnotationPair, Feature, GeneSet, NativeTail, Platform, Probe,
    ProbeDisposition, SetDisposition, TailRequest, adjust_bh, diagnostic_wallenius_tail,
    estimate_probability_weights, map_probes, prepare_family, receive_native_tails,
};
use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode};
use std::time::Instant;

#[path = "qualify_enrichment/known_truth.rs"]
mod known_truth;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const TOLERANCE: f64 = 1e-12;
const MAX_FILE_BYTES: u64 = 512 * 1024 * 1024;
const MAX_LINE_BYTES: usize = 4096;
const MAX_ROWS: usize = 10_000_000;

#[derive(Clone, Copy)]
enum ExchangeProfile {
    Synthetic,
    KabukiPrimary,
    KabukiSensitivity,
}

impl ExchangeProfile {
    fn kabuki(family: &str) -> Result<Self> {
        match family {
            "primary" => Ok(Self::KabukiPrimary),
            "sensitivity" => Ok(Self::KabukiSensitivity),
            _ => Err(failure("unknown frozen Kabuki family")),
        }
    }

    fn family(self) -> Option<&'static str> {
        match self {
            Self::Synthetic => None,
            Self::KabukiPrimary => Some("primary"),
            Self::KabukiSensitivity => Some("sensitivity"),
        }
    }

    fn counts(self) -> (usize, usize) {
        match self {
            Self::Synthetic => (4000, 200),
            Self::KabukiPrimary => (385_605, 283),
            Self::KabukiSensitivity => (401_271, 272),
        }
    }

    fn label(self) -> &'static str {
        match self {
            Self::Synthetic => "HM450_4000_CpGs_200_selected_GO_Reactome_v98",
            Self::KabukiPrimary => "Kabuki_primary",
            Self::KabukiSensitivity => "Kabuki_sensitivity",
        }
    }

    fn validate_counts(self, probes: usize, selected: usize) -> Result<()> {
        ensure(
            (probes, selected) == self.counts(),
            "frozen input axis drift",
        )
    }

    fn validate_metadata(self, metadata: &BTreeMap<String, String>) -> Result<()> {
        let expected = if let Some(family) = self.family() {
            vec![
                ("schema", "kabuki-enrichment-exchange-v1"),
                ("input_family", family),
                ("reference_origin", "current_pinned_native"),
                ("original_source_qualified", "not_applicable"),
                ("native_family_received", "true"),
                ("container_digest", "not_asserted"),
            ]
        } else {
            vec![
                ("schema", "meth-enrichment-exchange-v1"),
                ("original_source_qualified", "true"),
            ]
        };
        for (key, value) in expected {
            ensure(
                metadata.get(key).map(String::as_str) == Some(value),
                format!("unqualified profile metadata: {key}"),
            )?;
        }
        if self.family().is_some() {
            ensure(
                metadata
                    .get("runtime_R")
                    .and_then(|value| value.strip_prefix("4.5."))
                    .and_then(|value| value.parse::<u64>().ok())
                    .is_some(),
                "missing or incompatible native R runtime",
            )?;
            ensure(
                metadata.get("runtime_platform").is_some_and(|value| {
                    !value.is_empty()
                        && value
                            .bytes()
                            .all(|byte| byte.is_ascii_alphanumeric() || b"-_.".contains(&byte))
                }),
                "missing native platform identity",
            )?;
        }
        Ok(())
    }
}

const QUALIFICATION_METRICS: [&str; 19] = [
    "native_mapping_pwf_family_receiver",
    "qualified_fixture",
    "numeric_comparisons",
    "maximum_absolute_error",
    "tested_sets",
    "empty_sets_retained",
    "diagnostic_terms",
    "diagnostic_errors",
    "native_tail_mismatches",
    "precise_tail_mismatches",
    "diagnostic_bh_mismatches",
    "diagnostic_decision_changes",
    "native_exact_zero_fallbacks",
    "native_urn_cases",
    "native_urn_mismatches",
    "native_urn_errors",
    "diagnostic_native_tail_parity",
    "standalone_native_replacement_qualified",
    "scientific_admission",
];

fn write_kabuki_summary(
    output: &mut impl Write,
    profile: ExchangeProfile,
    metrics: &[(&str, String)],
) -> Result<()> {
    let family = profile
        .family()
        .ok_or_else(|| failure("synthetic exchange cannot issue a Kabuki summary"))?;
    ensure(
        metrics
            .iter()
            .map(|(key, _)| *key)
            .eq(QUALIFICATION_METRICS),
        "incomplete aggregate summary",
    )?;
    let mut fields = Vec::new();
    for (key, value) in metrics {
        let encoded = match *key {
            "native_mapping_pwf_family_receiver" => {
                ensure(value == "passed", "incomplete native-input comparison")?;
                format!("\"{value}\"")
            }
            "qualified_fixture" => {
                ensure(value == profile.label(), "aggregate profile drift")?;
                format!("\"{value}\"")
            }
            "maximum_absolute_error" => {
                let error = number(value)?;
                ensure(error >= 0.0, "invalid aggregate error")?;
                format!("{error:.17e}")
            }
            "diagnostic_native_tail_parity" => {
                ensure(
                    matches!(value.as_str(), "true" | "false"),
                    "invalid aggregate decision",
                )?;
                value.clone()
            }
            "standalone_native_replacement_qualified" | "scientific_admission" => {
                ensure(value == "false", "empirical profile cannot issue admission")?;
                value.clone()
            }
            _ => {
                let count = integer(value)?;
                ensure(count.to_string() == *value, "noncanonical aggregate count")?;
                value.clone()
            }
        };
        fields.push(format!("  \"{key}\": {encoded}"));
    }
    writeln!(
        output,
        "{{\n  \"schema\": \"kabuki-enrichment-comparison-summary-v1\",\n  \
         \"input_family\": \"{family}\",\n{}\n}}",
        fields.join(",\n")
    )?;
    Ok(())
}

fn failure(message: impl Into<String>) -> Box<dyn Error> {
    std::io::Error::other(message.into()).into()
}

fn ensure(condition: bool, message: impl Into<String>) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(failure(message))
    }
}

fn integer(value: &str) -> Result<usize> {
    Ok(value.parse()?)
}

fn number(value: &str) -> Result<f64> {
    let parsed: f64 = value.parse()?;
    ensure(parsed.is_finite(), "nonfinite exchange number")?;
    Ok(parsed)
}

fn boolean(value: &str) -> Result<bool> {
    match value {
        "TRUE" => Ok(true),
        "FALSE" => Ok(false),
        _ => Err(failure("noncanonical exchange boolean")),
    }
}

fn near(a: f64, b: f64) -> bool {
    a.is_finite()
        && b.is_finite()
        && ((a - b).abs() <= TOLERANCE || (a - b).abs() <= TOLERANCE * a.abs().max(b.abs()))
}

#[derive(Default)]
struct Comparisons {
    count: usize,
    maximum_absolute_error: f64,
}

impl Comparisons {
    fn compare(&mut self, context: &str, actual: f64, expected: f64) -> Result<()> {
        ensure(
            near(actual, expected),
            format!("{context}: actual={actual:.17e}, native={expected:.17e}"),
        )?;
        self.count += 1;
        self.maximum_absolute_error = self.maximum_absolute_error.max((actual - expected).abs());
        Ok(())
    }
}

fn rows(
    directory: &Path,
    name: &str,
    header: &[&str],
    mut consume: impl FnMut(usize, &[&str]) -> Result<()>,
) -> Result<usize> {
    let path = directory.join(name);
    ensure(
        fs::metadata(&path)?.len() <= MAX_FILE_BYTES,
        format!("{name}: input byte budget exceeded"),
    )?;
    let reader = BufReader::new(File::open(&path)?);
    let mut lines = reader.lines();
    let first = lines
        .next()
        .ok_or_else(|| failure("missing TSV header"))??;
    ensure(
        first.split('\t').collect::<Vec<_>>() == header,
        format!("{name}: schema mismatch"),
    )?;
    let mut count = 0;
    for line in lines {
        let line = line?;
        ensure(
            line.len() <= MAX_LINE_BYTES && count < MAX_ROWS,
            format!("{name}: row or line budget exceeded"),
        )?;
        let fields: Vec<&str> = line.split('\t').collect();
        ensure(fields.len() == header.len(), format!("{name}: ragged row"))?;
        count += 1;
        consume(count, &fields)?;
    }
    Ok(count)
}

fn verify_hashes(directory: &Path) -> Result<()> {
    verify_named_hashes(
        directory,
        &[
            "metadata.tsv",
            "packages.tsv",
            "cpg-universe.tsv",
            "cpg-gene-pairs.tsv",
            "gene-universe.tsv",
            "set-index.tsv",
            "set-membership.tsv",
            "set-intermediates.tsv",
            "native-tail-audit.tsv",
            "native-tail-convergence.tsv",
            "pwf-cases.tsv",
            "urn-cases.tsv",
        ],
    )
}

fn verify_named_hashes(directory: &Path, required_files: &[&str]) -> Result<()> {
    let manifest = fs::read_to_string(directory.join("sha256sums.txt"))?;
    let mut files = BTreeSet::new();
    for line in manifest.lines() {
        let (hash, name) = line
            .split_once("  ")
            .ok_or_else(|| failure("invalid hash manifest"))?;
        ensure(
            hash.len() == 64
                && hash.bytes().all(|c| c.is_ascii_hexdigit())
                && !name.is_empty()
                && !name.contains(['/', '\\'])
                && name != "."
                && name != ".."
                && files.insert(name),
            "invalid or duplicate manifest entry",
        )?;
    }
    for required in required_files {
        ensure(
            files.contains(*required),
            format!("missing hash: {required}"),
        )?;
    }
    let status = Command::new("sha256sum")
        .args(["--check", "--strict", "sha256sums.txt"])
        .current_dir(directory)
        .status()?;
    ensure(status.success(), "native exchange checksum failure")
}

#[derive(Default)]
struct PwfCase {
    selected: Vec<bool>,
    bias: Vec<f64>,
    expected: Vec<f64>,
}

struct ExpectedGene {
    id: String,
    selected: bool,
    frequency: usize,
    equivalent: f64,
    fractional: f64,
    pwf: f64,
}

struct ExpectedSet {
    source: usize,
    eligible: usize,
    tested: bool,
    inside: Option<f64>,
    outside: Option<f64>,
}

struct TailAudit {
    original_sum: f64,
    fallback: bool,
    precise: f64,
}

// A missing diagnostic value remains explicit; it is never a zero probability.
fn native_diagnostic(value: &str, status: &str) -> Result<Option<f64>> {
    if status == "computed" {
        return number(value).map(Some);
    }
    ensure(
        value == "NA" && status.starts_with("error:"),
        "invalid native convergence status/value",
    )?;
    Ok(None)
}

#[derive(Default)]
struct DiagnosticComparison {
    terms: usize,
    unavailable: usize,
    mismatches: usize,
    maximum_absolute_error: f64,
    maximum_error_set: String,
}

impl DiagnosticComparison {
    fn maximum_error(&self) -> Option<f64> {
        (self.terms > self.unavailable).then_some(self.maximum_absolute_error)
    }

    fn record(&mut self, set_id: &str, actual: Option<f64>, expected: Option<f64>) {
        self.terms += 1;
        if let (Some(actual), Some(expected)) = (actual, expected) {
            self.mismatches += usize::from(!near(actual, expected));
            let error = (actual - expected).abs();
            if error > self.maximum_absolute_error {
                self.maximum_absolute_error = error;
                self.maximum_error_set = set_id.to_owned();
            }
        } else {
            self.unavailable += 1;
        }
    }
}

#[derive(Default)]
struct Collection {
    sets: Vec<GeneSet>,
    index: BTreeMap<String, usize>,
    expected: Vec<ExpectedSet>,
    intermediates: usize,
    native: Vec<NativeTail>,
    received: Vec<(f64, f64)>,
    audits: BTreeMap<String, TailAudit>,
    convergence: Vec<[Option<f64>; 4]>,
}

impl Collection {
    fn receive_convergence(&mut self, set_id: &str, values: &[&str]) -> Result<()> {
        ensure(values.len() == 8, "invalid native convergence columns")?;
        let expected = self
            .native
            .get(self.convergence.len())
            .ok_or_else(|| failure("extra native convergence row"))?;
        ensure(
            expected.request.set_id == set_id,
            "native convergence family/order drift",
        )?;
        self.convergence.push([
            native_diagnostic(values[0], values[1])?,
            native_diagnostic(values[2], values[3])?,
            native_diagnostic(values[4], values[5])?,
            native_diagnostic(values[6], values[7])?,
        ]);
        Ok(())
    }

    fn complete_convergence(&self) -> Result<()> {
        ensure(
            self.convergence.len() == self.native.len() && !self.native.is_empty(),
            "incomplete native convergence family",
        )
    }
}

fn run(directory: &Path, strict_tail: bool, profile: ExchangeProfile) -> Result<()> {
    let started = Instant::now();
    verify_hashes(directory)?;
    let mut checks = Comparisons::default();
    let mut metadata = BTreeMap::new();
    rows(directory, "metadata.tsv", &["key", "value"], |_, row| {
        ensure(
            metadata
                .insert(row[0].to_owned(), row[1].to_owned())
                .is_none(),
            "duplicate metadata key",
        )
    })?;
    profile.validate_metadata(&metadata)?;
    for (key, value) in [
        ("platform", "450K"),
        ("build", "hg19"),
        (
            "annotation_release",
            "IlluminaHumanMethylation450kanno.ilmn12.hg19@0.6.1",
        ),
        (
            "native_revision",
            "3ca88f7dada1aece92cf3f9776eaf50ac010471e",
        ),
        ("scientific_admission", "false"),
        (
            "tail_convergence_requested_precisions",
            "default=1e-7;precise=1e-12;tighter=1e-14;finest=1e-16",
        ),
    ] {
        ensure(
            metadata.get(key).map(String::as_str) == Some(value),
            format!("unqualified metadata: {key}"),
        )?;
    }
    let mut packages = BTreeMap::new();
    rows(
        directory,
        "packages.tsv",
        &["package", "version", "license"],
        |_, row| {
            ensure(
                packages
                    .insert(row[0].to_owned(), row[1].to_owned())
                    .is_none(),
                "duplicate native package",
            )
        },
    )?;
    for (package, version) in [
        ("missMethyl", "1.44.0"),
        ("BiasedUrn", "2.0.12"),
        ("limma", "3.66.0"),
        ("minfi", "1.56.0"),
        ("GO.db", "3.22.0"),
        ("org.Hs.eg.db", "3.22.0"),
        ("IlluminaHumanMethylation450kanno.ilmn12.hg19", "0.6.1"),
    ] {
        ensure(
            packages.get(package).map(String::as_str) == Some(version),
            format!("native package drift: {package}"),
        )?;
    }
    let mut probes = Vec::new();
    let mut selected = Vec::new();
    let mut probe_states = Vec::new();
    rows(
        directory,
        "cpg-universe.tsv",
        &[
            "ordinal",
            "cpg",
            "selected",
            "annotation_present",
            "gene_mapped",
            "disposition",
        ],
        |ordinal, row| {
            ensure(integer(row[0])? == ordinal, "CpG order drift")?;
            let is_selected = boolean(row[2])?;
            if is_selected {
                selected.push(row[1].to_owned());
            }
            probes.push(Probe {
                id: row[1].to_owned(),
                annotation_present: boolean(row[3])?,
            });
            probe_states.push((is_selected, boolean(row[4])?, row[5].to_owned()));
            Ok(())
        },
    )?;
    profile.validate_counts(probes.len(), selected.len())?;
    for (key, expected) in [
        ("tested_probes", probes.len()),
        ("selected_probes", selected.len()),
    ] {
        ensure(
            metadata.get(key).map(String::as_str) == Some(expected.to_string().as_str()),
            format!("frozen input count metadata drift: {key}"),
        )?;
    }
    let mut pairs = Vec::new();
    let mut pair_weights = Vec::new();
    rows(
        directory,
        "cpg-gene-pairs.tsv",
        &[
            "native_ordinal",
            "cpg",
            "entrez_id",
            "genomic_group",
            "multimap_count",
            "inverse_multimap_weight",
        ],
        |ordinal, row| {
            ensure(integer(row[0])? == ordinal, "native pair order drift")?;
            pairs.push(AnnotationPair {
                probe: row[1].to_owned(),
                gene: row[2].to_owned(),
                group: row[3].to_owned(),
            });
            pair_weights.push((integer(row[4])?, number(row[5])?));
            Ok(())
        },
    )?;
    let mapping_started = Instant::now();
    let mapping = map_probes(
        &probes,
        &selected,
        &pairs,
        AnnotationIdentity {
            platform: Platform::Hm450,
            genome_build: "hg19".to_owned(),
            release: metadata["annotation_release"].clone(),
        },
        &[Feature::All],
    )?;
    let mapping_seconds = mapping_started.elapsed().as_secs_f64();
    let mut multiplicity = BTreeMap::new();
    for (probe, expected) in mapping.probes().iter().zip(&probe_states) {
        let disposition = match probe.disposition {
            ProbeDisposition::AnnotationAbsent => "absent_from_hg19_annotation",
            ProbeDisposition::Unmapped => "present_no_native_gene_mapping",
            ProbeDisposition::OneGene => "one_native_gene",
            ProbeDisposition::MultipleGenes => "multiple_native_genes",
        };
        ensure(
            probe.selected == expected.0
                && (probe.genes > 0) == expected.1
                && disposition == expected.2,
            format!("probe disposition drift: {}", probe.id),
        )?;
        multiplicity.insert(probe.id.as_str(), probe.genes);
    }
    for (pair, &(count, weight)) in pairs.iter().zip(&pair_weights) {
        ensure(
            multiplicity.get(pair.probe.as_str()) == Some(&count),
            "native multimap multiplicity mismatch",
        )?;
        checks.compare("inverse multimap weight", 1.0 / count as f64, weight)?;
    }
    let mut genes = Vec::new();
    rows(
        directory,
        "gene-universe.tsv",
        &[
            "native_ordinal",
            "entrez_id",
            "selected",
            "probe_frequency",
            "equivalent_cpg",
            "selected_fractional_count",
            "pwf",
        ],
        |ordinal, row| {
            ensure(integer(row[0])? == ordinal, "gene order drift")?;
            genes.push(ExpectedGene {
                id: row[1].to_owned(),
                selected: boolean(row[2])?,
                frequency: integer(row[3])?,
                equivalent: number(row[4])?,
                fractional: number(row[5])?,
                pwf: number(row[6])?,
            });
            Ok(())
        },
    )?;
    ensure(
        genes.len() == mapping.genes().len(),
        "gene universe length drift",
    )?;
    for (actual, native) in mapping.genes().iter().zip(&genes) {
        ensure(
            actual.id == native.id
                && actual.selected == native.selected
                && actual.probe_frequency == native.frequency,
            format!("gene identity/selection/frequency drift: {}", native.id),
        )?;
        checks.compare("equivalent CpGs", actual.equivalent_cpg, native.equivalent)?;
        checks.compare(
            "fractional selected count",
            actual.selected_fractional_count,
            native.fractional,
        )?;
    }
    let mut pwf_cases: BTreeMap<String, PwfCase> = BTreeMap::new();
    rows(
        directory,
        "pwf-cases.tsv",
        &["case", "ordinal", "selected", "equivalent_cpg", "pwf"],
        |_, row| {
            let case = pwf_cases.entry(row[0].to_owned()).or_default();
            ensure(
                integer(row[1])? == case.selected.len() + 1,
                "PWF case order drift",
            )?;
            case.selected.push(boolean(row[2])?);
            case.bias.push(number(row[3])?);
            case.expected.push(number(row[4])?);
            Ok(())
        },
    )?;
    ensure(
        pwf_cases.len() == 56,
        "missing independent native PWF cases",
    )?;
    for (name, case) in pwf_cases {
        let actual = estimate_probability_weights(&case.selected, &case.bias)?;
        for (value, native) in actual.into_iter().zip(case.expected) {
            checks.compare(&format!("native PWF case {name}"), value, native)?;
        }
    }
    let mut collections: BTreeMap<String, Collection> = BTreeMap::new();
    rows(
        directory,
        "set-index.tsv",
        &[
            "collection",
            "set_id",
            "source_genes",
            "eligible_genes",
            "disposition",
        ],
        |_, row| {
            ensure(matches!(row[0], "GO" | "Reactome"), "unknown collection")?;
            let collection = collections.entry(row[0].to_owned()).or_default();
            ensure(
                collection
                    .index
                    .insert(row[1].to_owned(), collection.sets.len())
                    .is_none(),
                "duplicate set identity",
            )?;
            let eligible = integer(row[3])?;
            ensure(
                row[4]
                    == if eligible > 0 {
                        "tested"
                    } else {
                        "no_gene_in_tested_universe"
                    },
                "inconsistent set disposition",
            )?;
            collection.sets.push(GeneSet {
                id: row[1].to_owned(),
                genes: Vec::new(),
            });
            collection.expected.push(ExpectedSet {
                source: integer(row[2])?,
                eligible,
                tested: eligible > 0,
                inside: None,
                outside: None,
            });
            Ok(())
        },
    )?;
    ensure(
        collections.len() == 2,
        "both prespecified families are required",
    )?;
    let gene_ids: BTreeSet<&str> = genes.iter().map(|gene| gene.id.as_str()).collect();
    rows(
        directory,
        "set-membership.tsv",
        &["collection", "set_id", "entrez_id", "in_native_universe"],
        |_, row| {
            let collection = collections
                .get_mut(row[0])
                .ok_or_else(|| failure("membership has unknown collection"))?;
            let &index = collection
                .index
                .get(row[1])
                .ok_or_else(|| failure("membership has unknown set"))?;
            ensure(
                boolean(row[3])? == gene_ids.contains(row[2]),
                "membership universe drift",
            )?;
            collection.sets[index].genes.push(row[2].to_owned());
            Ok(())
        },
    )?;
    let draws = mapping.genes().iter().filter(|gene| gene.selected).count();
    rows(
        directory,
        "set-intermediates.tsv",
        &[
            "collection",
            "set_id",
            "disposition",
            "N",
            "fractional_DE",
            "native_integer_DE",
            "draws",
            "pwf_inside",
            "pwf_outside",
            "odds",
            "raw_p",
            "received_p",
            "raw_fdr",
            "received_fdr",
        ],
        |_, row| {
            let collection = collections
                .get_mut(row[0])
                .ok_or_else(|| failure("intermediate has unknown collection"))?;
            let index = collection.intermediates;
            ensure(
                collection.sets.get(index).map(|set| set.id.as_str()) == Some(row[1]),
                "intermediate family order drift",
            )?;
            collection.intermediates += 1;
            let expected = &mut collection.expected[index];
            ensure(
                integer(row[3])? == expected.eligible && integer(row[6])? == draws,
                "intermediate N or draws drift",
            )?;
            if !expected.tested {
                ensure(
                    row[2] == "no_gene_in_tested_universe"
                        && [4, 5, 7, 8, 9, 10, 11, 12, 13]
                            .iter()
                            .all(|&column| row[column] == "NA"),
                    "empty set carries a manufactured test result",
                )?;
                return Ok(());
            }
            ensure(row[2] == "tested", "tested disposition drift")?;
            let red = integer(row[3])?;
            ensure(red < genes.len(), "undefined whole-universe set")?;
            expected.inside = Some(number(row[7])?);
            expected.outside = Some(number(row[8])?);
            collection.native.push(NativeTail {
                request: TailRequest {
                    set_id: row[1].to_owned(),
                    red,
                    white: genes.len() - red,
                    draws,
                    fractional_de: number(row[4])?,
                    reported_de: integer(row[5])?,
                    odds: number(row[9])?,
                },
                raw_p: number(row[10])?,
                raw_fdr: number(row[12])?,
            });
            collection
                .received
                .push((number(row[11])?, number(row[13])?));
            Ok(())
        },
    )?;
    rows(
        directory,
        "native-tail-audit.tsv",
        &[
            "collection",
            "set_id",
            "original_tail_sum",
            "native_zero_fallback",
            "precise_inclusive_tail",
        ],
        |_, row| {
            let collection = collections
                .get_mut(row[0])
                .ok_or_else(|| failure("tail audit has unknown collection"))?;
            ensure(
                collection.index.contains_key(row[1])
                    && collection
                        .audits
                        .insert(
                            row[1].to_owned(),
                            TailAudit {
                                original_sum: number(row[2])?,
                                fallback: boolean(row[3])?,
                                precise: number(row[4])?,
                            },
                        )
                        .is_none(),
                "unknown or duplicate native tail audit",
            )
        },
    )?;
    rows(
        directory,
        "native-tail-convergence.tsv",
        &[
            "collection",
            "set_id",
            "default_direct",
            "default_status",
            "precise_sum",
            "precise_sum_status",
            "tighter_direct",
            "tighter_status",
            "finest_direct",
            "finest_status",
        ],
        |_, row| {
            collections
                .get_mut(row[0])
                .ok_or_else(|| failure("convergence has unknown collection"))?
                .receive_convergence(row[1], &row[2..])
        },
    )?;
    for collection in collections.values() {
        collection.complete_convergence()?;
    }
    let mut convergence_checks: BTreeMap<(String, &str), DiagnosticComparison> = BTreeMap::new();
    let mut resource = File::create(directory.join("rust-resource-observations.tsv"))?;
    writeln!(resource, "metric\tseconds")?;
    writeln!(resource, "mapping\t{mapping_seconds:.17e}")?;
    let mut diagnostic = File::create(directory.join("rust-tail-diagnostics.tsv"))?;
    writeln!(
        diagnostic,
        "collection\tset_id\tnative_raw_p\tnative_received_p\trecurrence_p\tprecise_native_p\tnative_fallback\trecurrence_status"
    )?;
    let mut family_diagnostic = File::create(directory.join("rust-recurrence-family.tsv"))?;
    writeln!(
        family_diagnostic,
        "collection\tset_id\trecurrence_fdr\tstatus"
    )?;
    let mut diagnostic_total = 0;
    let mut diagnostic_errors = 0;
    let mut native_tail_mismatches = 0;
    let mut precise_tail_mismatches = 0;
    let mut bh_mismatches = 0;
    let mut decision_changes = 0;
    let mut fallback_count = 0;
    let mut tested_sets = 0;
    let mut empty_sets = 0;
    for (name, collection) in &collections {
        ensure(
            collection.intermediates == collection.sets.len(),
            "incomplete set intermediate family",
        )?;
        let family_started = Instant::now();
        let family = prepare_family(&mapping, &collection.sets)?;
        writeln!(
            resource,
            "{name}_pwf_and_sets\t{:.17e}",
            family_started.elapsed().as_secs_f64()
        )?;
        for (actual, native) in family.pwf().iter().zip(&genes) {
            checks.compare("full-universe native PWF", *actual, native.pwf)?;
        }
        for (actual, expected) in family.sets().iter().zip(&collection.expected) {
            ensure(
                actual.source_genes == expected.source
                    && actual.eligible_genes == expected.eligible
                    && (actual.disposition == SetDisposition::Tested) == expected.tested,
                format!("{name} set family/membership drift: {}", actual.id),
            )?;
            if expected.tested {
                checks.compare(
                    "PWF inside",
                    actual
                        .pwf_inside
                        .ok_or_else(|| failure("missing inside PWF"))?,
                    expected
                        .inside
                        .ok_or_else(|| failure("missing native inside PWF"))?,
                )?;
                checks.compare(
                    "PWF outside",
                    actual
                        .pwf_outside
                        .ok_or_else(|| failure("missing outside PWF"))?,
                    expected
                        .outside
                        .ok_or_else(|| failure("missing native outside PWF"))?,
                )?;
            } else {
                empty_sets += 1;
            }
        }
        let receive_started = Instant::now();
        let received = receive_native_tails(&family, &collection.native)?;
        writeln!(
            resource,
            "{name}_receive_and_bh\t{:.17e}",
            receive_started.elapsed().as_secs_f64()
        )?;
        ensure(
            received.len() == collection.received.len()
                && collection.audits.len() == received.len(),
            "incomplete native tail evidence",
        )?;
        tested_sets += received.len();
        let tail_started = Instant::now();
        let mut recurrence = Vec::with_capacity(received.len());
        let mut recurrence_complete = true;
        for ((row, &(native_p, native_fdr)), native_convergence) in received
            .iter()
            .zip(&collection.received)
            .zip(&collection.convergence)
        {
            checks.compare("received p", row.received_p, native_p)?;
            checks.compare("received full-family BH", row.received_fdr, native_fdr)?;
            ensure(
                (row.received_fdr <= 0.05) == (native_fdr <= 0.05),
                "received significance decision changed",
            )?;
            let audit = collection
                .audits
                .get(&row.request.set_id)
                .ok_or_else(|| failure("missing tested tail audit"))?;
            ensure(
                audit.fallback == (audit.original_sum == 0.0),
                "fallback predicate drift",
            )?;
            if !audit.fallback {
                checks.compare("original native tail sum", row.raw_p, audit.original_sum)?;
            }
            if row.request.reported_de == 0 {
                ensure(
                    audit.precise == 1.0,
                    "uncorroborated native zero-count boundary",
                )?;
            }
            fallback_count += usize::from(audit.fallback);
            diagnostic_total += 1;
            let recurrence_value = match diagnostic_wallenius_tail(&row.request, 2_000_000) {
                Ok(value) => {
                    native_tail_mismatches += usize::from(!near(value, row.received_p));
                    precise_tail_mismatches += usize::from(!near(value, audit.precise));
                    recurrence.push(value);
                    writeln!(
                        diagnostic,
                        "{name}\t{}\t{:.17e}\t{:.17e}\t{value:.17e}\t{:.17e}\t{}\tcomputed",
                        row.request.set_id,
                        row.raw_p,
                        row.received_p,
                        audit.precise,
                        audit.fallback,
                    )?;
                    Some(value)
                }
                Err(error) => {
                    recurrence_complete = false;
                    diagnostic_errors += 1;
                    writeln!(
                        diagnostic,
                        "{name}\t{}\t{:.17e}\t{:.17e}\tNA\t{:.17e}\t{}\t{error}",
                        row.request.set_id,
                        row.raw_p,
                        row.received_p,
                        audit.precise,
                        audit.fallback,
                    )?;
                    None
                }
            };
            let [default_direct, precise_sum, tighter_direct, finest_direct] = *native_convergence;
            for (comparison, actual, expected) in [
                (
                    "recurrence_vs_native_received",
                    recurrence_value,
                    Some(row.received_p),
                ),
                (
                    "recurrence_vs_native_precise",
                    recurrence_value,
                    Some(audit.precise),
                ),
                (
                    "recurrence_vs_default_direct",
                    recurrence_value,
                    default_direct,
                ),
                ("recurrence_vs_precise_sum", recurrence_value, precise_sum),
                (
                    "recurrence_vs_tighter_direct",
                    recurrence_value,
                    tighter_direct,
                ),
                (
                    "recurrence_vs_finest_direct",
                    recurrence_value,
                    finest_direct,
                ),
                (
                    "native_default_sum_vs_direct",
                    Some(audit.original_sum),
                    default_direct,
                ),
                (
                    "native_precise_direct_vs_sum",
                    Some(audit.precise),
                    precise_sum,
                ),
                (
                    "native_precise_vs_tighter_direct",
                    Some(audit.precise),
                    tighter_direct,
                ),
                (
                    "native_tighter_vs_finest_direct",
                    tighter_direct,
                    finest_direct,
                ),
            ] {
                convergence_checks
                    .entry((name.clone(), comparison))
                    .or_default()
                    .record(&row.request.set_id, actual, expected);
            }
        }
        // A failed tail invalidates the whole alternative BH family. It is
        // never deleted, filled, clipped, or used to shrink the denominator.
        if recurrence_complete {
            let adjusted = adjust_bh(&recurrence)?;
            for (value, expected) in adjusted.iter().zip(&collection.received) {
                bh_mismatches += usize::from(!near(*value, expected.1));
                decision_changes += usize::from((*value <= 0.05) != (expected.1 <= 0.05));
            }
            write_recurrence_family(
                &mut family_diagnostic,
                name,
                &collection.native,
                Some(&adjusted),
            )?;
        } else {
            write_recurrence_family(&mut family_diagnostic, name, &collection.native, None)?;
        }
        writeln!(
            resource,
            "{name}_diagnostic_recurrence\t{:.17e}",
            tail_started.elapsed().as_secs_f64()
        )?;
    }
    let mut convergence_report = File::create(directory.join("rust-tail-convergence-summary.tsv"))?;
    writeln!(
        convergence_report,
        "collection\tcomparison\tterms\tcompared\tunavailable\tmismatches\tmaximum_absolute_error\tmaximum_error_set"
    )?;
    for ((collection, comparison), summary) in &convergence_checks {
        writeln!(
            convergence_report,
            "{collection}\t{comparison}\t{}\t{}\t{}\t{}\t{}\t{}",
            summary.terms,
            summary.terms - summary.unavailable,
            summary.unavailable,
            summary.mismatches,
            summary
                .maximum_error()
                .map_or_else(|| "NA".to_owned(), |value| format!("{value:.17e}")),
            if summary.maximum_error_set.is_empty() {
                "NA"
            } else {
                &summary.maximum_error_set
            },
        )?;
    }
    // Precision convergence is additional evidence. It never overrides the
    // frozen default-native or precision=1e-12 qualification below.
    let mut urn_mismatches = 0;
    let mut urn_errors = 0;
    let urn_count = rows(
        directory,
        "urn-cases.tsv",
        &[
            "red",
            "white",
            "draws",
            "odds",
            "fractional_DE",
            "native_integer_DE",
            "raw_sum",
            "precise_inclusive_tail",
        ],
        |ordinal, row| {
            let request = TailRequest {
                set_id: format!("native-urn-{ordinal}"),
                red: integer(row[0])?,
                white: integer(row[1])?,
                draws: integer(row[2])?,
                odds: number(row[3])?,
                fractional_de: number(row[4])?,
                reported_de: integer(row[5])?,
            };
            let precise = number(row[7])?;
            match diagnostic_wallenius_tail(&request, 2_000_000) {
                Ok(value) => urn_mismatches += usize::from(!near(value, precise)),
                Err(_) => urn_errors += 1,
            }
            Ok(())
        },
    )?;
    ensure(urn_count > 1000, "native urn grid is incomplete")?;
    let tail_parity = diagnostic_errors == 0
        && native_tail_mismatches == 0
        && precise_tail_mismatches == 0
        && bh_mismatches == 0
        && decision_changes == 0
        && fallback_count == 0
        && urn_mismatches == 0
        && urn_errors == 0;
    let mut report = File::create(directory.join("rust-qualification.tsv"))?;
    writeln!(report, "metric\tvalue")?;
    let metrics = [
        ("native_mapping_pwf_family_receiver", "passed".to_owned()),
        ("qualified_fixture", profile.label().to_owned()),
        ("numeric_comparisons", checks.count.to_string()),
        (
            "maximum_absolute_error",
            format!("{:.17e}", checks.maximum_absolute_error),
        ),
        ("tested_sets", tested_sets.to_string()),
        ("empty_sets_retained", empty_sets.to_string()),
        ("diagnostic_terms", diagnostic_total.to_string()),
        ("diagnostic_errors", diagnostic_errors.to_string()),
        ("native_tail_mismatches", native_tail_mismatches.to_string()),
        (
            "precise_tail_mismatches",
            precise_tail_mismatches.to_string(),
        ),
        ("diagnostic_bh_mismatches", bh_mismatches.to_string()),
        ("diagnostic_decision_changes", decision_changes.to_string()),
        ("native_exact_zero_fallbacks", fallback_count.to_string()),
        ("native_urn_cases", urn_count.to_string()),
        ("native_urn_mismatches", urn_mismatches.to_string()),
        ("native_urn_errors", urn_errors.to_string()),
        ("diagnostic_native_tail_parity", tail_parity.to_string()),
        (
            "standalone_native_replacement_qualified",
            "false".to_owned(),
        ),
        ("scientific_admission", "false".to_owned()),
    ];
    for (key, value) in &metrics {
        writeln!(report, "{key}\t{value}")?;
    }
    writeln!(
        resource,
        "total_exchange_and_checks\t{:.17e}",
        started.elapsed().as_secs_f64()
    )?;
    println!(
        "Native-input Rust slice passed for {tested_sets} complete-family terms; \
         bounded recurrence parity={tail_parity}. Standalone replacement remains unqualified."
    );
    if strict_tail {
        ensure(
            tail_parity,
            "full-family native tail parity failed; see unfiltered diagnostics",
        )?;
    }
    if profile.family().is_some() {
        write_kabuki_summary(
            &mut File::create(directory.join("summary.json"))?,
            profile,
            &metrics,
        )?;
    }
    Ok(())
}

// This deterministic profile fixture is invented and cannot create an oracle
// receipt. It exercises the same kernels without requiring public data downloads.
fn synthetic_benchmark(iterations: usize) -> Result<()> {
    ensure(
        (1..=1000).contains(&iterations),
        "benchmark iterations must be 1..1000",
    )?;
    let probes: Vec<Probe> = (0..1024)
        .map(|index| Probe {
            id: format!("cg{index:08}"),
            annotation_present: true,
        })
        .collect();
    let selected: Vec<String> = probes.iter().step_by(31).map(|p| p.id.clone()).collect();
    let mut pairs = Vec::new();
    for (index, probe) in probes.iter().enumerate() {
        for gene in [index % 256 + 1, (index * 17 + 31) % 256 + 1] {
            pairs.push(AnnotationPair {
                probe: probe.id.clone(),
                gene: gene.to_string(),
                group: "Body".to_owned(),
            });
        }
    }
    let sets: Vec<GeneSet> = (0..32)
        .map(|set| GeneSet {
            id: format!("invented-set-{set}"),
            genes: (1..=256)
                .filter(|gene| (gene + set) % 17 == 0)
                .map(|gene| gene.to_string())
                .collect(),
        })
        .collect();
    let started = Instant::now();
    let mut checksum = 0.0;
    for _ in 0..iterations {
        let mapping = map_probes(
            &probes,
            &selected,
            &pairs,
            AnnotationIdentity {
                platform: Platform::Hm450,
                genome_build: "hg19".to_owned(),
                release: "invented-profile-only".to_owned(),
            },
            &[Feature::All],
        )?;
        let family = prepare_family(&mapping, &sets)?;
        let probabilities: Vec<f64> = family
            .requests()
            .map(|request| diagnostic_wallenius_tail(request, 2_000_000))
            .collect::<std::result::Result<_, _>>()?;
        let adjusted = adjust_bh(&probabilities)?;
        // These are deliberately invented receiver inputs for profiling.
        // They never leave this function as native/golden evidence.
        let tails: Vec<NativeTail> = family
            .requests()
            .zip(probabilities)
            .zip(adjusted)
            .map(|((request, raw_p), raw_fdr)| NativeTail {
                request: request.clone(),
                raw_p,
                raw_fdr,
            })
            .collect();
        let received = receive_native_tails(&family, &tails)?;
        checksum += received.iter().map(|row| row.received_fdr).sum::<f64>();
        std::hint::black_box(&received);
    }
    println!(
        "scope=invented_profile_only iterations={iterations} checksum={checksum:.17e} \
         qualification=false scientific_admission=false"
    );
    eprintln!(
        "invented_profile_elapsed_seconds={:.9}",
        started.elapsed().as_secs_f64()
    );
    Ok(())
}

fn write_recurrence_family(
    output: &mut impl Write,
    name: &str,
    rows: &[NativeTail],
    adjusted: Option<&[f64]>,
) -> Result<()> {
    if let Some(values) = adjusted {
        ensure(
            values.len() == rows.len(),
            "incomplete recurrence BH export",
        )?;
    }
    for (index, row) in rows.iter().enumerate() {
        if let Some(values) = adjusted {
            writeln!(
                output,
                "{name}\t{}\t{:.17e}\tcomputed",
                row.request.set_id, values[index]
            )?;
        } else {
            writeln!(
                output,
                "{name}\t{}\tNA\terror:incomplete_family",
                row.request.set_id
            )?;
        }
    }
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    if args.len() == 3 && args[1] == "--known-truth" {
        return match known_truth::run(Path::new(&args[2])) {
            Ok(()) => ExitCode::SUCCESS,
            Err(error) => {
                eprintln!("Known-truth receiving failed: {error}");
                ExitCode::FAILURE
            }
        };
    }
    if args.len() == 3 && args[1] == "--synthetic-benchmark" {
        return match integer(&args[2]).and_then(synthetic_benchmark) {
            Ok(()) => ExitCode::SUCCESS,
            Err(error) => {
                eprintln!("Synthetic profiling failed: {error}");
                ExitCode::FAILURE
            }
        };
    }
    let empirical = args.len() == 4 && args[1] == "--kabuki-family";
    if !(args.len() == 2
        || (args.len() == 3 && args[2] == "--require-native-tail-parity")
        || empirical)
    {
        eprintln!("usage: qualify_enrichment EXCHANGE_DIR [--require-native-tail-parity]");
        eprintln!("   or: qualify_enrichment --synthetic-benchmark ITERATIONS");
        eprintln!("   or: qualify_enrichment --known-truth EXCHANGE_DIR");
        eprintln!("   or: qualify_enrichment --kabuki-family FAMILY EXCHANGE_DIR");
        return ExitCode::FAILURE;
    }
    let profile = if empirical {
        match ExchangeProfile::kabuki(&args[2]) {
            Ok(profile) => profile,
            Err(_) => {
                eprintln!("Unknown frozen Kabuki family");
                return ExitCode::FAILURE;
            }
        }
    } else {
        ExchangeProfile::Synthetic
    };
    let directory = PathBuf::from(&args[if empirical { 3 } else { 1 }]);
    match run(&directory, args.len() == 3, profile) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            let message = error.to_string().replace(['\t', '\r', '\n'], " ");
            let _ = fs::write(
                directory.join("rust-qualification-failure.tsv"),
                format!("status\treason\nfailed\t{message}\n"),
            );
            eprintln!("Enrichment qualification failed: {message}");
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kabuki_profiles_keep_the_two_frozen_axes_separate() {
        for (name, probes, selected) in [("primary", 385_605, 283), ("sensitivity", 401_271, 272)] {
            let profile = ExchangeProfile::kabuki(name).unwrap();
            assert_eq!(profile.counts(), (probes, selected));
            profile.validate_counts(probes, selected).unwrap();
            assert!(profile.validate_counts(probes - 1, selected).is_err());
            assert!(profile.validate_counts(probes, selected - 1).is_err());
            assert!(profile.validate_counts(4000, 200).is_err());
        }
        for name in ["synthetic", "Primary", "", "primary\tsensitivity"] {
            assert!(ExchangeProfile::kabuki(name).is_err());
        }
        ExchangeProfile::Synthetic
            .validate_counts(4000, 200)
            .unwrap();
        assert!(
            ExchangeProfile::Synthetic
                .validate_counts(385_605, 283)
                .is_err()
        );
    }

    #[test]
    fn kabuki_metadata_cannot_relabel_a_synthetic_or_other_family_exchange() {
        let mut metadata: BTreeMap<String, String> = [
            ("schema", "kabuki-enrichment-exchange-v1"),
            ("input_family", "primary"),
            ("reference_origin", "current_pinned_native"),
            ("original_source_qualified", "not_applicable"),
            ("native_family_received", "true"),
            ("container_digest", "not_asserted"),
            ("runtime_R", "4.5.2"),
            ("runtime_platform", "x86_64-pc-linux-gnu"),
        ]
        .into_iter()
        .map(|(key, value)| (key.to_owned(), value.to_owned()))
        .collect();
        let primary = ExchangeProfile::kabuki("primary").unwrap();
        primary.validate_metadata(&metadata).unwrap();
        assert!(
            ExchangeProfile::Synthetic
                .validate_metadata(&metadata)
                .is_err()
        );
        assert!(
            ExchangeProfile::kabuki("sensitivity")
                .unwrap()
                .validate_metadata(&metadata)
                .is_err()
        );
        for (key, value) in [
            ("schema", "meth-enrichment-exchange-v1"),
            ("reference_origin", "historical_synthetic"),
            ("original_source_qualified", "true"),
            ("native_family_received", "false"),
            ("container_digest", "sha256:historical-reference-image"),
            ("runtime_R", ""),
            ("runtime_platform", ""),
        ] {
            let original = metadata.insert(key.to_owned(), value.to_owned()).unwrap();
            assert!(primary.validate_metadata(&metadata).is_err(), "{key}");
            metadata.insert(key.to_owned(), original);
        }
        let synthetic: BTreeMap<String, String> = [
            ("schema", "meth-enrichment-exchange-v1"),
            ("original_source_qualified", "true"),
        ]
        .into_iter()
        .map(|(key, value)| (key.to_owned(), value.to_owned()))
        .collect();
        ExchangeProfile::Synthetic
            .validate_metadata(&synthetic)
            .unwrap();
        assert!(primary.validate_metadata(&synthetic).is_err());
    }

    #[test]
    fn kabuki_summary_is_complete_aggregate_only_and_never_admits_replacement() {
        let profile = ExchangeProfile::kabuki("primary").unwrap();
        let mut metrics: Vec<(&str, String)> = QUALIFICATION_METRICS
            .iter()
            .map(|&key| {
                let value = match key {
                    "native_mapping_pwf_family_receiver" => "passed",
                    "qualified_fixture" => "Kabuki_primary",
                    "diagnostic_native_tail_parity"
                    | "standalone_native_replacement_qualified"
                    | "scientific_admission" => "false",
                    _ => "0",
                };
                (key, value.to_owned())
            })
            .collect();
        let mut output = Vec::new();
        write_kabuki_summary(&mut output, profile, &metrics).unwrap();
        let summary = String::from_utf8(output).unwrap();
        assert!(summary.contains("\"input_family\": \"primary\""));
        assert!(summary.contains("\"standalone_native_replacement_qualified\": false"));
        assert!(summary.contains("\"scientific_admission\": false"));
        for (key, invalid) in [
            ("qualified_fixture", "cg12345678"),
            ("maximum_absolute_error", "NaN"),
            ("tested_sets", "-1"),
            ("standalone_native_replacement_qualified", "true"),
            ("scientific_admission", "true"),
        ] {
            let item = metrics.iter_mut().find(|item| item.0 == key).unwrap();
            let original = std::mem::replace(&mut item.1, invalid.to_owned());
            let mut failed = Vec::new();
            assert!(write_kabuki_summary(&mut failed, profile, &metrics).is_err());
            assert!(failed.is_empty());
            metrics.iter_mut().find(|item| item.0 == key).unwrap().1 = original;
        }
        assert!(write_kabuki_summary(&mut Vec::new(), profile, &metrics[..18]).is_err());
        assert!(
            write_kabuki_summary(&mut Vec::new(), ExchangeProfile::Synthetic, &metrics).is_err()
        );
    }

    fn collection() -> Collection {
        Collection {
            native: ["first", "second"]
                .into_iter()
                .map(|id| NativeTail {
                    request: TailRequest {
                        set_id: id.to_owned(),
                        red: 2,
                        white: 2,
                        draws: 2,
                        fractional_de: 1.0,
                        reported_de: 1,
                        odds: 1.0,
                    },
                    raw_p: 5.0 / 6.0,
                    raw_fdr: 5.0 / 6.0,
                })
                .collect(),
            ..Collection::default()
        }
    }

    #[test]
    fn recurrence_family_export_retains_all_rows_and_whole_family_failures() {
        let family = collection();
        let mut output = Vec::new();
        write_recurrence_family(&mut output, "GO", &family.native, Some(&[0.25, 0.5])).unwrap();
        let text = String::from_utf8(output).unwrap();
        let lines: Vec<_> = text.lines().collect();
        assert_eq!(lines.len(), 2);
        assert_eq!(lines[0], "GO\tfirst\t2.50000000000000000e-1\tcomputed");
        assert_eq!(lines[1], "GO\tsecond\t5.00000000000000000e-1\tcomputed");
        let mut held = Vec::new();
        write_recurrence_family(&mut held, "GO", &family.native, None).unwrap();
        assert_eq!(
            String::from_utf8(held).unwrap(),
            "GO\tfirst\tNA\terror:incomplete_family\nGO\tsecond\tNA\terror:incomplete_family\n"
        );
        let mut invalid = Vec::new();
        assert!(write_recurrence_family(&mut invalid, "GO", &family.native, Some(&[0.5])).is_err());
        assert!(invalid.is_empty());
    }

    #[test]
    fn recurrence_family_export_uses_actual_bh_for_separate_nontrivial_families() {
        let family = collection();
        let controls = [
            ("GO", [0.01, 0.4], [0.02, 0.4]),
            ("Reactome", [0.025, 0.5], [0.05, 0.5]),
        ];
        let mut output = Vec::new();
        for (name, probabilities, expected) in &controls {
            let adjusted = adjust_bh(probabilities).unwrap();
            assert_eq!(adjusted.as_slice(), expected);
            write_recurrence_family(&mut output, name, &family.native, Some(&adjusted)).unwrap();
        }
        let text = String::from_utf8(output).unwrap();
        let lines: Vec<_> = text.lines().collect();
        assert_eq!(lines.len(), 4);
        for (family_index, (name, _, expected)) in controls.iter().enumerate() {
            for (index, expected) in expected.iter().enumerate() {
                let fields: Vec<_> = lines[2 * family_index + index].split('\t').collect();
                assert_eq!(fields.len(), 4);
                assert_eq!(fields[0], *name);
                assert_eq!(fields[1], family.native[index].request.set_id);
                assert_eq!(fields[3], "computed");
                let received = fields[2].parse::<f64>().unwrap();
                assert_eq!(received, *expected);
                assert_eq!(received <= 0.05, index == 0);
            }
        }
    }

    #[test]
    fn native_convergence_retains_errors_and_rejects_ambiguous_values() {
        assert_eq!(native_diagnostic("0.5", "computed").unwrap(), Some(0.5));
        assert_eq!(
            native_diagnostic("NA", "error:native precision failed").unwrap(),
            None
        );
        // Raw diagnostics preserve finite approximation overshoot; they do
        // not silently clip values to make a precision comparison pass.
        let overshoot = 1.0 + 5e-15;
        assert_eq!(
            native_diagnostic(&format!("{overshoot:.17e}"), "computed").unwrap(),
            Some(overshoot)
        );
        for (value, status) in [
            ("NA", "computed"),
            ("NaN", "computed"),
            ("inf", "computed"),
            ("0", "error:native precision failed"),
            ("NA", "unknown"),
        ] {
            assert!(native_diagnostic(value, status).is_err());
        }
    }

    #[test]
    fn native_convergence_requires_each_original_family_row_once_in_order() {
        let values = [
            "0.5",
            "computed",
            "0.5",
            "computed",
            "0.5",
            "computed",
            "NA",
            "error:native precision failed",
        ];
        let mut family = collection();
        assert!(family.complete_convergence().is_err());
        assert!(family.receive_convergence("second", &values).is_err());
        assert!(family.receive_convergence("first", &values[..7]).is_err());
        assert!(family.convergence.is_empty());
        family.receive_convergence("first", &values).unwrap();
        assert!(family.complete_convergence().is_err());
        assert!(family.receive_convergence("first", &values).is_err());
        assert_eq!(family.convergence.len(), 1);
        family.receive_convergence("second", &values).unwrap();
        family.complete_convergence().unwrap();
        assert_eq!(family.convergence[1][3], None);
        assert!(family.receive_convergence("second", &values).is_err());
        assert!(Collection::default().complete_convergence().is_err());
    }

    #[test]
    fn convergence_summary_keeps_missing_terms_and_the_fixed_tolerance() {
        let mut missing = DiagnosticComparison::default();
        assert_eq!(missing.maximum_error(), None);
        missing.record("unavailable", None, None);
        assert_eq!(missing.maximum_error(), None);
        let mut summary = DiagnosticComparison::default();
        summary.record("boundary", Some(0.0), Some(1e-12));
        summary.record("mismatch", Some(0.0), Some(2e-12));
        summary.record("native-error", Some(0.5), None);
        summary.record("recurrence-error", None, Some(0.5));
        assert_eq!(summary.terms, 4);
        assert_eq!(summary.unavailable, 2);
        assert_eq!(summary.mismatches, 1);
        assert_eq!(summary.maximum_absolute_error, 2e-12);
        assert_eq!(summary.maximum_error(), Some(2e-12));
        assert_eq!(summary.maximum_error_set, "mismatch");
    }
}
