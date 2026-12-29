// SPDX-License-Identifier: GPL-2.0-only
//! Fixed EN07 known-truth receiver. Original gsameth is the sole primary
//! statistical assessment; the Rust recurrence remains a secondary diagnostic.
use super::*;

const SCENARIOS: [&str; 9] = [
    "balanced-null-threshold",
    "density-null-threshold",
    "shared-null-threshold",
    "combined-null-threshold",
    "combined-null-top",
    "combined-weak-threshold",
    "combined-strong-threshold",
    "combined-weak-top",
    "combined-strong-top",
];
const SETS: [&str; 11] = [
    "block-01", "block-02", "block-03", "block-04", "block-05", "block-06", "block-07", "block-08",
    "overlap", "high", "low",
];
const NULL_CEILING: f64 = 0.075;
const POWER_FLOOR: f64 = 0.80;

#[derive(Default)]
struct Layout {
    probes: Vec<Probe>,
    pairs: Vec<AnnotationPair>,
}

struct NativeResult {
    request: Option<TailRequest>,
    probability: Option<f64>,
    adjusted: Option<f64>,
}

struct Case {
    scenario: usize,
    layout: usize,
    replicate: usize,
    selected: Vec<String>,
    genes: Vec<ExpectedGene>,
    native: Vec<NativeResult>,
    status: String,
    selected_count: usize,
}

#[derive(Clone, Copy, Debug)]
struct Interval {
    lower: f64,
    upper: f64,
}

type Intervals = BTreeMap<(String, usize, usize), Interval>;

#[derive(Clone, Copy, Default)]
struct Count {
    planned: usize,
    observed: usize,
    events: usize,
}

impl Count {
    fn record(&mut self, event: Option<bool>) {
        self.planned += 1;
        if let Some(event) = event {
            self.observed += 1;
            self.events += usize::from(event);
        }
    }

    fn interval(self, intervals: &Intervals, kind: &str) -> Result<Interval> {
        ensure(
            self.events <= self.observed && self.observed <= self.planned,
            "invalid known-truth denominator",
        )?;
        let lower = intervals
            .get(&(kind.to_owned(), self.planned, self.events))
            .ok_or_else(|| failure("missing lower exact-binomial interval"))?;
        let upper = intervals
            .get(&(
                kind.to_owned(),
                self.planned,
                self.events + self.planned - self.observed,
            ))
            .ok_or_else(|| failure("missing upper exact-binomial interval"))?;
        Ok(Interval {
            lower: lower.lower,
            upper: upper.upper,
        })
    }
}

fn primary_status(
    nulls: &[(Count, Interval)],
    powers: &[(Count, Interval)],
    all_native_cases_complete: bool,
) -> &'static str {
    if nulls
        .iter()
        .any(|(_, interval)| interval.lower > NULL_CEILING)
    {
        return "falsified_practical_null_risk";
    }
    if powers
        .iter()
        .any(|(_, interval)| interval.upper < POWER_FLOOR)
    {
        return "strong_target_power_below_floor";
    }
    let complete = nulls
        .iter()
        .chain(powers)
        .all(|(count, _)| count.observed == count.planned);
    if all_native_cases_complete
        && complete
        && nulls
            .iter()
            .all(|(_, interval)| interval.upper <= NULL_CEILING)
        && powers
            .iter()
            .all(|(_, interval)| interval.lower >= POWER_FLOOR)
    {
        "bounded_primary_checks_supported"
    } else {
        "inconclusive"
    }
}

fn selected_event(values: Option<&[f64]>, set: Option<usize>) -> Option<bool> {
    values.map(|values| match set {
        Some(index) => values[index] <= 0.05,
        None => values.iter().any(|value| *value <= 0.05),
    })
}

// P(X >= minimum) for X ~ Binomial(n, p). Reflect the count when p
// exceeds one half so the odds never exceed one. Relative to the first
// term, the weights sum to at most 2^n for the two supported sizes.
// Normalising them avoids raising a tiny probability to the power n.
fn binomial_upper_tail(n: usize, minimum: usize, p: f64) -> f64 {
    let reflect = p > 0.5;
    let odds = if reflect {
        (1.0 - p) / p
    } else {
        p / (1.0 - p)
    };
    let mut weight = 1.0;
    let mut total = 0.0;
    let mut tail = 0.0;
    for j in 0..=n {
        let successes = if reflect { n - j } else { j };
        total += weight;
        if successes >= minimum {
            tail += weight;
        }
        weight *= odds * (n - j) as f64 / (j + 1) as f64;
    }
    tail / total
}

fn checked_interval(
    kind: &str,
    n: usize,
    k: usize,
    declared_tail: f64,
    lower: f64,
    upper: f64,
) -> Result<Interval> {
    let tail: f64 = match kind {
        "primary" => 0.05 / 14.0,
        "pointwise" => 0.025,
        "paired" => 0.0125,
        _ => return Err(failure("unfrozen interval family")),
    };
    ensure(
        [128, 512].contains(&n)
            && k <= n
            && near(declared_tail, tail)
            && 0.0 <= lower
            && lower <= k as f64 / n as f64
            && k as f64 / n as f64 <= upper
            && upper <= 1.0,
        "invalid exact-binomial interval",
    )?;
    if k == 0 {
        ensure(
            lower == 0.0 && near(upper, 1.0 - tail.powf(1.0 / n as f64)),
            "wrong analytic zero-event interval",
        )?;
    }
    if k == n {
        ensure(
            upper == 1.0 && near(lower, tail.powf(1.0 / n as f64)),
            "wrong analytic all-event interval",
        )?;
    }
    // Invert the two Clopper-Pearson definitions at the supplied limits.
    // The upper limit uses the complementary count of failures.
    ensure(
        (k == 0 || near(binomial_upper_tail(n, k, lower), tail))
            && (k == n || near(binomial_upper_tail(n, n - k, 1.0 - upper), tail)),
        "incorrect binomial tail at a reported interval limit",
    )?;
    Ok(Interval { lower, upper })
}

fn interval_rows(directory: &Path) -> Result<Intervals> {
    let mut intervals = BTreeMap::new();
    rows(
        directory,
        "intervals.tsv",
        &["kind", "n", "k", "tail", "lower", "upper"],
        |_, row| {
            let n = integer(row[1])?;
            let k = integer(row[2])?;
            let interval = checked_interval(
                row[0],
                n,
                k,
                number(row[3])?,
                number(row[4])?,
                number(row[5])?,
            )?;
            ensure(
                intervals
                    .insert((row[0].to_owned(), n, k), interval)
                    .is_none(),
                "duplicate exact-binomial interval",
            )
        },
    )?;
    ensure(
        intervals.len() == 3 * (129 + 513),
        "incomplete interval lookup",
    )?;
    for kind in ["primary", "pointwise", "paired"] {
        for n in [128, 512] {
            for k in 1..=n {
                let previous = intervals
                    .get(&(kind.to_owned(), n, k - 1))
                    .ok_or_else(|| failure("missing interval endpoint"))?;
                let current = intervals
                    .get(&(kind.to_owned(), n, k))
                    .ok_or_else(|| failure("missing interval endpoint"))?;
                ensure(
                    previous.lower <= current.lower && previous.upper <= current.upper,
                    "nonmonotone interval lookup",
                )?;
            }
        }
    }
    Ok(intervals)
}

struct NativeRequestDiagnostics {
    probability: Vec<Option<f64>>,
    adjusted: Option<Vec<f64>>,
    status: Vec<String>,
    adjusted_status: String,
}

fn diagnose_native_requests(native: &[NativeResult]) -> NativeRequestDiagnostics {
    let mut probability = Vec::with_capacity(native.len());
    let mut status = Vec::with_capacity(native.len());
    for row in native {
        match row.request.as_ref() {
            Some(request) => match diagnostic_wallenius_tail(request, 2_000_000) {
                Ok(value) => {
                    probability.push(Some(value));
                    status.push("computed".to_owned());
                }
                Err(error) => {
                    probability.push(None);
                    status.push(format!("error:{error}").replace(['\t', '\r', '\n'], " "));
                }
            },
            None => {
                probability.push(None);
                status.push("native_unavailable".to_owned());
            }
        }
    }
    let complete: Option<Vec<f64>> = probability.iter().copied().collect();
    let (adjusted, adjusted_status) = match complete {
        Some(values) => match adjust_bh(&values) {
            Ok(values) => (Some(values), "computed".to_owned()),
            Err(error) => (
                None,
                format!("error:bh:{error}").replace(['\t', '\r', '\n'], " "),
            ),
        },
        None => (None, "error:incomplete_family".to_owned()),
    };
    NativeRequestDiagnostics {
        probability,
        adjusted,
        status,
        adjusted_status,
    }
}

struct ReceivedCase {
    native_fdr: Vec<f64>,
    diagnostic_fdr: Option<Vec<f64>>,
    diagnostic_p: Vec<Option<f64>>,
    diagnostic_status: Vec<String>,
    derived_requests: Vec<TailRequest>,
    native_request: NativeRequestDiagnostics,
}

// This additional export does not participate in the frozen primary assessment
// or existing result counters. Exact odds bits distinguish input rounding from
// recurrence error; absent results retain their complete planned family rows.
const NATIVE_REQUEST_HEADER: &str = concat!(
    "case_id\tset_id\tnative_red\tnative_white\tnative_draws\t",
    "native_fractional_de\tnative_reported_de\tnative_odds\tnative_odds_bits\t",
    "rust_red\trust_white\trust_draws\trust_fractional_de\trust_reported_de\t",
    "rust_odds\trust_odds_bits\tnative_raw_p\tnative_raw_fdr\t",
    "rust_request_p\trust_request_fdr\tnative_request_p\tnative_request_fdr\t",
    "receiver_status\trust_request_status\trust_request_fdr_status\t",
    "native_request_status\tnative_request_fdr_status"
);

fn request_fields(request: Option<&TailRequest>) -> [String; 7] {
    match request {
        Some(request) => [
            request.red.to_string(),
            request.white.to_string(),
            request.draws.to_string(),
            format!("{:.17e}", request.fractional_de),
            request.reported_de.to_string(),
            format!("{:.17e}", request.odds),
            format!("{:016x}", request.odds.to_bits()),
        ],
        None => std::array::from_fn(|_| "NA".to_owned()),
    }
}

fn write_native_request_row(
    output: &mut impl Write,
    id: &str,
    set: &str,
    index: usize,
    case: &Case,
    received: Option<&ReceivedCase>,
    receiver_status: &str,
) -> Result<()> {
    let native = &case.native[index];
    let format_value = |value: Option<f64>| {
        value
            .map(|x| format!("{x:.17e}"))
            .unwrap_or_else(|| "NA".to_owned())
    };
    let rust_fdr = received.and_then(|value| value.diagnostic_fdr.as_ref());
    let native_fdr = received.and_then(|value| value.native_request.adjusted.as_ref());
    let mut row = vec![id.to_owned(), set.to_owned()];
    row.extend(request_fields(native.request.as_ref()));
    row.extend(request_fields(
        received.map(|value| &value.derived_requests[index]),
    ));
    row.extend([
        format_value(native.probability),
        format_value(native.adjusted),
        format_value(received.and_then(|value| value.diagnostic_p[index])),
        format_value(rust_fdr.map(|values| values[index])),
        format_value(received.and_then(|value| value.native_request.probability[index])),
        format_value(native_fdr.map(|values| values[index])),
        receiver_status.to_owned(),
        received
            .map(|value| value.diagnostic_status[index].as_str())
            .unwrap_or("not_computed")
            .to_owned(),
        if rust_fdr.is_some() {
            "computed"
        } else {
            "error:incomplete_family"
        }
        .to_owned(),
        received
            .map(|value| value.native_request.status[index].as_str())
            .unwrap_or("not_computed")
            .to_owned(),
        received
            .map(|value| value.native_request.adjusted_status.as_str())
            .unwrap_or("error:incomplete_family")
            .to_owned(),
    ]);
    writeln!(output, "{}", row.join("\t"))?;
    Ok(())
}

fn receive_case(case: &Case, layout: &Layout, sets: &[GeneSet]) -> Result<ReceivedCase> {
    let mapping = map_probes(
        &layout.probes,
        &case.selected,
        &layout.pairs,
        AnnotationIdentity {
            platform: Platform::Hm450,
            genome_build: "hg19".to_owned(),
            release: "invented-known-truth-identifiers-only-v1".to_owned(),
        },
        &[Feature::All],
    )?;
    ensure(
        mapping.genes().len() == 128 && case.genes.len() == 128,
        "incomplete known-truth gene axis",
    )?;
    for (index, (actual, expected)) in mapping.genes().iter().zip(&case.genes).enumerate() {
        let frequency = if [1, 3].contains(&case.layout) {
            [2, 14][index % 2]
        } else {
            8
        };
        let equivalent = frequency as f64 - if case.layout >= 2 { 0.75 } else { 0.0 };
        ensure(
            actual.probe_frequency == frequency && actual.equivalent_cpg == equivalent,
            "native-resolved structural bias differs from frozen design",
        )?;
        ensure(
            actual.id == expected.id
                && actual.selected == expected.selected
                && actual.probe_frequency == expected.frequency
                && near(actual.equivalent_cpg, expected.equivalent)
                && near(actual.selected_fractional_count, expected.fractional),
            "known-truth mapping mismatch",
        )?;
    }
    let family = prepare_family(&mapping, sets)?;
    ensure(family.sets().len() == 11, "incomplete known-truth family")?;
    for (actual, expected) in family.pwf().iter().zip(&case.genes) {
        ensure(
            near(*actual, expected.pwf),
            "known-truth native PWF mismatch",
        )?;
    }
    let mut native = Vec::new();
    for (request, expected) in family.requests().zip(&case.native) {
        let source = expected
            .request
            .as_ref()
            .ok_or_else(|| failure("missing original native request"))?;
        ensure(
            request.set_id == source.set_id
                && request.red == source.red
                && request.white == source.white
                && request.draws == source.draws
                && request.reported_de == source.reported_de
                && near(request.fractional_de, source.fractional_de)
                && near(request.odds, source.odds),
            "known-truth native request mismatch",
        )?;
        native.push(NativeTail {
            request: request.clone(),
            raw_p: expected
                .probability
                .ok_or_else(|| failure("missing original native probability"))?,
            raw_fdr: expected
                .adjusted
                .ok_or_else(|| failure("missing original native BH"))?,
        });
    }
    ensure(native.len() == 11, "incomplete original native family")?;
    let received = receive_native_tails(&family, &native)?;
    let received_fdr: Vec<f64> = received.iter().map(|row| row.received_fdr).collect();
    let mut diagnostic_p = Vec::new();
    let mut diagnostic_status = Vec::new();
    for request in family.requests() {
        match diagnostic_wallenius_tail(request, 2_000_000) {
            Ok(value) => {
                diagnostic_p.push(Some(value));
                diagnostic_status.push("computed".to_owned());
            }
            Err(error) => {
                diagnostic_p.push(None);
                diagnostic_status.push(format!("error:{error}").replace(['\t', '\r', '\n'], " "));
            }
        }
    }
    let all: Option<Vec<f64>> = diagnostic_p.iter().copied().collect();
    let diagnostic_fdr = all.as_ref().map(|values| adjust_bh(values)).transpose()?;
    Ok(ReceivedCase {
        native_fdr: received_fdr,
        diagnostic_fdr,
        diagnostic_p,
        diagnostic_status,
        derived_requests: family.requests().cloned().collect(),
        native_request: diagnose_native_requests(&case.native),
    })
}

// A caller owns one fresh scratch exchange. The receipt is moved last, so
// interruptions during the seven renames cannot certify an incomplete set.
const REPORT_NAMES: [&str; 7] = [
    "rust-known-truth-results.tsv",
    "rust-known-truth-native-request.tsv",
    "known-truth-risks.tsv",
    "known-truth-primary.tsv",
    "known-truth-paired.tsv",
    "known-truth-summary.tsv",
    "rust-known-truth-receipt.tsv",
];

fn start_reports(directory: &Path) -> Result<[PathBuf; 7]> {
    // Keep pending diagnostics flat for the existing bounded upload step.
    let pending = REPORT_NAMES.map(|name| directory.join(format!("{name}.pending")));
    let outputs = REPORT_NAMES.map(|name| directory.join(name));
    for path in outputs.iter().chain(&pending) {
        match path.symlink_metadata() {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
            Ok(_) => return Err(failure("known-truth output already exists")),
        }
    }
    Ok(pending)
}

fn finish_reports(directory: &Path, pending: &[PathBuf; 7]) -> Result<()> {
    for (file, name) in pending.iter().zip(REPORT_NAMES) {
        fs::rename(file, directory.join(name))?;
    }
    Ok(())
}

pub(super) fn run(directory: &Path) -> Result<()> {
    let required_files = [
        "metadata.tsv",
        "packages.tsv",
        "identities.tsv",
        "probes.tsv",
        "pairs.tsv",
        "native-flat.tsv",
        "sets.tsv",
        "set-truth.tsv",
        "scenarios.tsv",
        "planned.tsv",
        "planned-results.tsv",
        "streams.tsv",
        "intervals.tsv",
        "selected.tsv",
        "truth-genes.tsv",
        "native-results.tsv",
        "case-status.tsv",
    ];
    let original_manifest = fs::read(directory.join("sha256sums.txt"))?;
    verify_named_hashes(directory, &required_files)?;
    let mut metadata = BTreeMap::new();
    rows(directory, "metadata.tsv", &["key", "value"], |_, row| {
        ensure(
            metadata
                .insert(row[0].to_owned(), row[1].to_owned())
                .is_none(),
            "duplicate known-truth metadata",
        )
    })?;
    for (key, expected) in [
        ("schema", "meth-enrichment-known-truth-v1"),
        ("primary_method", "original_gsameth_1.44.0"),
        (
            "secondary_method",
            "rust_weighted_sequential_urn_diagnostic_unqualified",
        ),
        ("scope", "invented_probe_selection_bias_falsification"),
        ("planned_cases", "3072"),
        ("planned_set_results", "33792"),
        ("family_sets", "11"),
        ("genes", "128"),
        ("null_replicates", "512"),
        ("effect_replicates", "128"),
        ("seed", "20261227"),
        ("soft_budget_seconds", "540"),
        ("outer_budget_seconds", "600"),
        ("primary_endpoints", "7"),
        ("bh_threshold", "0.05"),
        ("practical_null_risk_ceiling", "0.075"),
        ("strong_target_power_floor", "0.80"),
        ("missing_policy", "worst_case_and_completion_veto"),
        (
            "primary_family_coverage",
            "simultaneous_95_percent_original_native_only",
        ),
        ("standalone_qualification", "false"),
        ("replacement", "false"),
        ("scientific_admission", "false"),
        ("sample_admission", "false"),
        ("performance_acceptance", "false"),
        ("production_default_changed", "false"),
    ] {
        ensure(metadata.get(key).map(String::as_str) == Some(expected), key)?;
    }
    ensure(
        near(
            number(
                metadata
                    .get("primary_interval_tail")
                    .ok_or_else(|| failure("missing primary tail"))?,
            )?,
            0.05 / 14.0,
        ),
        "changed primary confidence allocation",
    )?;
    let mut packages = BTreeMap::new();
    rows(
        directory,
        "packages.tsv",
        &["package", "version"],
        |_, row| {
            ensure(
                packages
                    .insert(row[0].to_owned(), row[1].to_owned())
                    .is_none(),
                "duplicate package",
            )
        },
    )?;
    for (package, version) in [
        ("missMethyl", "1.44.0"),
        ("BiasedUrn", "2.0.12"),
        ("limma", "3.66.0"),
        ("org.Hs.eg.db", "3.22.0"),
    ] {
        ensure(
            packages.get(package).map(String::as_str) == Some(version),
            "native package drift",
        )?;
    }
    let mut genes = Vec::new();
    rows(
        directory,
        "identities.tsv",
        &["ordinal", "gene", "symbol"],
        |_, row| {
            ensure(integer(row[0])? == genes.len() + 1, "gene identity ordinal")?;
            ensure(
                row[1].bytes().all(|b| b.is_ascii_digit()) && !row[1].is_empty(),
                "invalid native Entrez identity",
            )?;
            genes.push(row[1].to_owned());
            Ok(())
        },
    )?;
    ensure(
        genes.len() == 128 && genes.windows(2).all(|pair| pair[0] < pair[1]),
        "noncanonical known-truth gene axis",
    )?;
    let mut layouts: Vec<Layout> = (0..4).map(|_| Layout::default()).collect();
    rows(
        directory,
        "probes.tsv",
        &["layout", "ordinal", "probe"],
        |_, row| {
            let layout = integer(row[0])?;
            ensure((1..=4).contains(&layout), "unknown probe layout")?;
            let fixture = &mut layouts[layout - 1];
            let ordinal = integer(row[1])?;
            ensure(
                ordinal == fixture.probes.len() + 1
                    && row[2] == format!("cg{:08}", 80_000_000 + ordinal),
                "invented probe axis mismatch",
            )?;
            fixture.probes.push(Probe {
                id: row[2].to_owned(),
                annotation_present: true,
            });
            Ok(())
        },
    )?;
    rows(
        directory,
        "pairs.tsv",
        &["layout", "probe", "gene", "group"],
        |_, row| {
            let layout = integer(row[0])?;
            ensure((1..=4).contains(&layout), "unknown mapping layout")?;
            layouts[layout - 1].pairs.push(AnnotationPair {
                probe: row[1].to_owned(),
                gene: row[2].to_owned(),
                group: row[3].to_owned(),
            });
            Ok(())
        },
    )?;
    let mut flat_counts = [0_usize; 4];
    rows(
        directory,
        "native-flat.tsv",
        &[
            "layout", "ordinal", "probe", "gene", "group", "symbol", "alias",
        ],
        |_, row| {
            let layout = integer(row[0])?;
            ensure((1..=4).contains(&layout), "unknown native-flat layout")?;
            let count = &mut flat_counts[layout - 1];
            let expected = layouts[layout - 1]
                .pairs
                .get(*count)
                .ok_or_else(|| failure("extra original flattened pair"))?;
            ensure(
                integer(row[1])? == *count + 1
                    && row[2] == expected.probe
                    && row[3] == expected.gene
                    && row[4] == expected.group
                    && row[5] == row[6],
                "original flattened relation differs from intended relation",
            )?;
            *count += 1;
            Ok(())
        },
    )?;
    for (index, fixture) in layouts.iter().enumerate() {
        let expected_probes = if index < 2 { 1024 } else { 928 };
        ensure(
            fixture.probes.len() == expected_probes
                && fixture.pairs.len() == 1024
                && flat_counts[index] == 1024,
            "probe/multigene layout cardinality",
        )?;
    }
    let mut sets: Vec<GeneSet> = SETS
        .iter()
        .map(|id| GeneSet {
            id: (*id).to_owned(),
            genes: Vec::new(),
        })
        .collect();
    rows(
        directory,
        "sets.tsv",
        &["ordinal", "set_id", "gene"],
        |_, row| {
            let ordinal = integer(row[0])?;
            ensure((1..=11).contains(&ordinal), "unknown family ordinal")?;
            ensure(row[1] == SETS[ordinal - 1], "changed known-truth family")?;
            sets[ordinal - 1].genes.push(row[2].to_owned());
            Ok(())
        },
    )?;
    for (index, set) in sets.iter().enumerate() {
        let ordinals: Vec<usize> = match index {
            0..=7 => (16 * index..16 * index + 16).collect(),
            8 => (8..24).collect(),
            9 => (1..128).step_by(2).collect(),
            _ => (0..128).step_by(2).collect(),
        };
        let expected: Vec<String> = ordinals.iter().map(|&i| genes[i].clone()).collect();
        ensure(set.genes == expected, "changed complete family membership")?;
    }
    let mut cases = BTreeMap::new();
    let mut scenario_counts = [0_usize; 9];
    rows(
        directory,
        "planned.tsv",
        &[
            "case_id",
            "scenario",
            "layout",
            "effect",
            "selection",
            "replicate",
        ],
        |_, row| {
            let scenario = SCENARIOS
                .iter()
                .position(|name| *name == row[1])
                .ok_or_else(|| failure("unknown scenario"))?;
            let layout = integer(row[2])?;
            let effect = integer(row[3])?;
            let replicate = integer(row[5])?;
            let expected_layout = [1, 2, 3, 4, 4, 4, 4, 4, 4][scenario];
            let expected_effect = [1, 1, 1, 1, 1, 2, 5, 2, 5][scenario];
            let expected_selection = if [4, 7, 8].contains(&scenario) {
                "top"
            } else {
                "threshold"
            };
            let n = if scenario < 5 { 512 } else { 128 };
            ensure(
                layout == expected_layout
                    && effect == expected_effect
                    && row[4] == expected_selection
                    && (1..=n).contains(&replicate)
                    && row[0] == format!("{}--{replicate:04}", SCENARIOS[scenario]),
                "changed prespecified scenario",
            )?;
            scenario_counts[scenario] += 1;
            ensure(
                cases
                    .insert(
                        row[0].to_owned(),
                        Case {
                            scenario,
                            layout: layout - 1,
                            replicate,
                            selected: Vec::new(),
                            genes: Vec::new(),
                            native: Vec::new(),
                            status: String::new(),
                            selected_count: 0,
                        },
                    )
                    .is_none(),
                "duplicate planned case",
            )
        },
    )?;
    ensure(
        cases.len() == 3072 && scenario_counts == [512, 512, 512, 512, 512, 128, 128, 128, 128],
        "incomplete planned denominator",
    )?;
    rows(
        directory,
        "case-status.tsv",
        &["case_id", "selected_probes", "status", "reason"],
        |_, row| {
            let case = cases
                .get_mut(row[0])
                .ok_or_else(|| failure("unplanned case status"))?;
            ensure(
                case.status.is_empty()
                    && [
                        "computed",
                        "native_error",
                        "undefined_native",
                        "budget_not_run",
                    ]
                    .contains(&row[2]),
                "duplicate or unknown case status",
            )?;
            case.status = row[2].to_owned();
            case.selected_count = integer(row[1])?;
            Ok(())
        },
    )?;
    ensure(
        cases.values().all(|case| !case.status.is_empty()),
        "missing planned case status",
    )?;
    rows(
        directory,
        "selected.tsv",
        &["case_id", "probe"],
        |_, row| {
            let case = cases
                .get_mut(row[0])
                .ok_or_else(|| failure("unplanned selected probe"))?;
            case.selected.push(row[1].to_owned());
            Ok(())
        },
    )?;
    for case in cases.values() {
        ensure(
            case.selected.len() == case.selected_count
                && case.selected.iter().collect::<BTreeSet<_>>().len() == case.selected.len(),
            "changed selected CpG axis",
        )?;
        if case.status != "budget_not_run" && [4, 7, 8].contains(&case.scenario) {
            ensure(
                case.selected.len() == layouts[case.layout].probes.len() / 20,
                "changed fixed top-five-percent selection",
            )?;
        }
    }
    rows(
        directory,
        "truth-genes.tsv",
        &[
            "case_id",
            "gene",
            "selected",
            "frequency",
            "equivalent",
            "fractional",
            "pwf",
        ],
        |_, row| {
            let case = cases
                .get_mut(row[0])
                .ok_or_else(|| failure("unplanned truth gene"))?;
            ensure(
                case.status != "budget_not_run",
                "gene outcome for unrun case",
            )?;
            if case.status == "computed" {
                let index = case.genes.len();
                ensure(
                    genes.get(index).map(String::as_str) == Some(row[1]),
                    "truth gene order",
                )?;
                case.genes.push(ExpectedGene {
                    id: row[1].to_owned(),
                    selected: boolean(row[2])?,
                    frequency: integer(row[3])?,
                    equivalent: number(row[4])?,
                    fractional: number(row[5])?,
                    pwf: number(row[6])?,
                });
            }
            Ok(())
        },
    )?;
    rows(
        directory,
        "native-results.tsv",
        &[
            "case_id",
            "set_id",
            "N",
            "fractional_DE",
            "DE",
            "draws",
            "odds",
            "raw_p",
            "raw_fdr",
            "status",
        ],
        |_, row| {
            let case = cases
                .get_mut(row[0])
                .ok_or_else(|| failure("unplanned native result"))?;
            let index = case.native.len();
            ensure(
                SETS.get(index).copied() == Some(row[1])
                    && row[9] == case.status
                    && integer(row[2])? == sets[index].genes.len(),
                "incomplete or reordered original native family",
            )?;
            let result = if case.status == "computed" {
                let adjusted = number(row[8])?;
                ensure(
                    (0.0..=1.0).contains(&adjusted),
                    "invalid original native BH",
                )?;
                NativeResult {
                    request: Some(TailRequest {
                        set_id: row[1].to_owned(),
                        red: integer(row[2])?,
                        white: 128 - integer(row[2])?,
                        fractional_de: number(row[3])?,
                        reported_de: integer(row[4])?,
                        draws: integer(row[5])?,
                        odds: number(row[6])?,
                    }),
                    probability: Some(number(row[7])?),
                    adjusted: Some(adjusted),
                }
            } else {
                NativeResult {
                    request: None,
                    probability: None,
                    adjusted: None,
                }
            };
            case.native.push(result);
            Ok(())
        },
    )?;
    ensure(
        cases.values().all(|case| case.native.len() == 11),
        "missing native set outcome",
    )?;
    let native_attempted = cases
        .values()
        .filter(|case| case.status != "budget_not_run")
        .count();
    ensure(
        integer(
            metadata
                .get("native_calls")
                .ok_or_else(|| failure("missing native call count"))?,
        )? == native_attempted,
        "native attempted count mismatch",
    )?;
    let intervals = interval_rows(directory)?;
    let mut native_counts = [[Count::default(); 12]; 9];
    let mut native_raw = [[Count::default(); 11]; 9];
    let mut receiver_counts = [[Count::default(); 12]; 9];
    let mut diagnostic_counts = [[Count::default(); 12]; 9];
    let mut diagnostic_raw = [[Count::default(); 11]; 9];
    let mut paired_native = BTreeMap::new();
    let mut native_computed = 0_usize;
    let mut receiver_failures = 0_usize;
    let mut recurrence_mismatches = 0_usize;
    let mut recurrence_failures = 0_usize;
    let mut receiver_completed = 0_usize;
    let pending = start_reports(directory)?;
    let [
        results,
        requests,
        risks,
        primary,
        paired,
        summary_path,
        receipt_path,
    ] = &pending;
    let mut result_file = File::create_new(results)?;
    writeln!(
        result_file,
        "case_id\tset_id\tnative_receiver_fdr\tdiagnostic_p\tdiagnostic_fdr\treceiver_status\tdiagnostic_status"
    )?;
    let mut native_request_file = File::create_new(requests)?;
    writeln!(native_request_file, "{NATIVE_REQUEST_HEADER}")?;
    for (id, case) in &cases {
        let native: Option<Vec<f64>> = case.native.iter().map(|row| row.adjusted).collect();
        if native.is_some() {
            native_computed += 1;
        }
        let mut received = None;
        let mut receiver_status = "native_unavailable".to_owned();
        if case.status == "computed" {
            match receive_case(case, &layouts[case.layout], &sets) {
                Ok(value) => {
                    let original = native
                        .as_ref()
                        .ok_or_else(|| failure("missing native family"))?;
                    ensure(
                        value
                            .native_fdr
                            .iter()
                            .zip(original)
                            .all(|(a, b)| near(*a, *b) && (*a <= 0.05) == (*b <= 0.05)),
                        "native receiver changed a complete-family decision",
                    )?;
                    receiver_completed += 1;
                    if value.diagnostic_fdr.is_none() {
                        recurrence_failures += 1;
                    }
                    receiver_status = "concordant".to_owned();
                    received = Some(value);
                }
                Err(error) => {
                    receiver_failures += 1;
                    receiver_status = format!("error:{error}").replace(['\t', '\r', '\n'], " ");
                }
            }
        }
        let native_values = native.as_deref();
        let receiver_values = received.as_ref().map(|value| value.native_fdr.as_slice());
        let diagnostic_values = received
            .as_ref()
            .and_then(|value| value.diagnostic_fdr.as_deref());
        paired_native.insert((case.scenario, case.replicate), native.clone());
        for index in 0..12 {
            let set = if index < 11 { Some(index) } else { None };
            native_counts[case.scenario][index].record(selected_event(native_values, set));
            receiver_counts[case.scenario][index].record(selected_event(receiver_values, set));
            diagnostic_counts[case.scenario][index].record(selected_event(diagnostic_values, set));
        }
        for (index, set) in SETS.iter().enumerate() {
            native_raw[case.scenario][index]
                .record(case.native[index].probability.map(|value| value <= 0.05));
            let diagnostic_p = received
                .as_ref()
                .and_then(|value| value.diagnostic_p[index]);
            diagnostic_raw[case.scenario][index].record(diagnostic_p.map(|value| value <= 0.05));
            let diagnostic_fdr = diagnostic_values.map(|values| values[index]);
            let native_receiver = receiver_values.map(|values| values[index]);
            let diagnostic_status = received
                .as_ref()
                .map(|value| {
                    if value.diagnostic_fdr.is_none() && value.diagnostic_p[index].is_some() {
                        "computed_p_incomplete_family"
                    } else {
                        value.diagnostic_status[index].as_str()
                    }
                })
                .unwrap_or("not_computed");
            if let (Some(p), Some(q), Some(original_p), Some(original_q)) = (
                diagnostic_p,
                diagnostic_fdr,
                case.native[index].probability,
                case.native[index].adjusted,
            ) && (!near(p, original_p)
                || !near(q, original_q)
                || (q <= 0.05) != (original_q <= 0.05))
            {
                recurrence_mismatches += 1;
            }
            let format_value = |value: Option<f64>| {
                value
                    .map(|x| format!("{x:.17e}"))
                    .unwrap_or_else(|| "NA".to_owned())
            };
            writeln!(
                result_file,
                "{id}\t{set}\t{}\t{}\t{}\t{receiver_status}\t{diagnostic_status}",
                format_value(native_receiver),
                format_value(diagnostic_p),
                format_value(diagnostic_fdr),
            )?;
            write_native_request_row(
                &mut native_request_file,
                id,
                set,
                index,
                case,
                received.as_ref(),
                &receiver_status,
            )?;
        }
    }
    ensure(
        integer(
            metadata
                .get("native_computed")
                .ok_or_else(|| failure("missing native count"))?,
        )? == native_computed,
        "native status count mismatch",
    )?;
    let mut risk_file = File::create_new(risks)?;
    writeln!(
        risk_file,
        "method\tscenario\tendpoint\tplanned\tobserved\tevents\tmissing\tlower\tupper\tcoverage"
    )?;
    let mut primary_file = File::create_new(primary)?;
    writeln!(
        primary_file,
        "scenario\tendpoint\tplanned\tobserved\tevents\tmissing\tlower\tupper\tpractical_limit"
    )?;
    let mut null_primary = Vec::new();
    let mut power_primary = Vec::new();
    for (method, counts) in [
        ("original_gsameth_primary", &native_counts),
        ("rust_native_receiver_concordance", &receiver_counts),
        ("rust_recurrence_secondary_unqualified", &diagnostic_counts),
    ] {
        for scenario in 0..9 {
            for index in 0..12 {
                let count = counts[scenario][index];
                let primary = method == "original_gsameth_primary"
                    && ((scenario < 5 && index == 11)
                        || ([6, 8].contains(&scenario) && index == 0));
                let kind = if primary { "primary" } else { "pointwise" };
                let interval = count.interval(&intervals, kind)?;
                let endpoint = if index < 11 {
                    format!("BH_rejection:{}", SETS[index])
                } else if scenario < 5 {
                    "global_null_family_FDR".to_owned()
                } else {
                    "any_discovery_descriptive".to_owned()
                };
                writeln!(
                    risk_file,
                    "{method}\t{}\t{endpoint}\t{}\t{}\t{}\t{}\t{:.17e}\t{:.17e}\t{kind}",
                    SCENARIOS[scenario],
                    count.planned,
                    count.observed,
                    count.events,
                    count.planned - count.observed,
                    interval.lower,
                    interval.upper,
                )?;
                if primary {
                    let limit = if scenario < 5 {
                        NULL_CEILING
                    } else {
                        POWER_FLOOR
                    };
                    writeln!(
                        primary_file,
                        "{}\t{endpoint}\t{}\t{}\t{}\t{}\t{:.17e}\t{:.17e}\t{limit}",
                        SCENARIOS[scenario],
                        count.planned,
                        count.observed,
                        count.events,
                        count.planned - count.observed,
                        interval.lower,
                        interval.upper,
                    )?;
                    if scenario < 5 {
                        null_primary.push((count, interval));
                    } else {
                        power_primary.push((count, interval));
                    }
                }
            }
        }
    }
    for (method, counts) in [
        ("original_gsameth_raw_descriptive", &native_raw),
        ("rust_recurrence_raw_secondary_unqualified", &diagnostic_raw),
    ] {
        for scenario in 0..9 {
            for index in 0..11 {
                let count = counts[scenario][index];
                let interval = count.interval(&intervals, "pointwise")?;
                writeln!(
                    risk_file,
                    "{method}\t{}\traw_rejection:{}\t{}\t{}\t{}\t{}\t{:.17e}\t{:.17e}\tpointwise",
                    SCENARIOS[scenario],
                    SETS[index],
                    count.planned,
                    count.observed,
                    count.events,
                    count.planned - count.observed,
                    interval.lower,
                    interval.upper,
                )?;
            }
        }
    }
    let mut paired_file = File::create_new(paired)?;
    writeln!(
        paired_file,
        "contrast\tset_id\tplanned\tobserved\tfirst_only\tsecond_only\tdifference\tlower\tupper\tcoverage"
    )?;
    for (first, second) in [(6, 5), (8, 7), (4, 3), (7, 5), (8, 6)] {
        let n = if first < 5 { 512 } else { 128 };
        for set in [0, 8] {
            let mut first_only = Count::default();
            let mut second_only = Count::default();
            for replicate in 1..=n {
                let a = paired_native
                    .get(&(first, replicate))
                    .and_then(|x| x.as_deref());
                let b = paired_native
                    .get(&(second, replicate))
                    .and_then(|x| x.as_deref());
                match (selected_event(a, Some(set)), selected_event(b, Some(set))) {
                    (Some(a), Some(b)) => {
                        first_only.record(Some(a && !b));
                        second_only.record(Some(b && !a));
                    }
                    _ => {
                        first_only.record(None);
                        second_only.record(None);
                    }
                }
            }
            let a = first_only.interval(&intervals, "paired")?;
            let b = second_only.interval(&intervals, "paired")?;
            let difference = if first_only.observed == n {
                format!(
                    "{:.17e}",
                    (first_only.events as f64 - second_only.events as f64) / n as f64
                )
            } else {
                "NA".to_owned()
            };
            writeln!(
                paired_file,
                "{}-minus-{}\t{}\t{n}\t{}\t{}\t{}\t{difference}\t{:.17e}\t{:.17e}\tpointwise_95_percent_paired",
                SCENARIOS[first],
                SCENARIOS[second],
                SETS[set],
                first_only.observed,
                first_only.events,
                second_only.events,
                a.lower - b.upper,
                a.upper - b.lower,
            )?;
        }
    }
    ensure(
        null_primary.len() == 5 && power_primary.len() == 2,
        "primary endpoint census",
    )?;
    let status = primary_status(&null_primary, &power_primary, native_computed == 3072);
    let mut summary = File::create_new(summary_path)?;
    writeln!(summary, "key\tvalue")?;
    for (key, value) in [
        (
            "schema",
            "meth-enrichment-known-truth-receiving-v1".to_owned(),
        ),
        ("primary_method", "original_gsameth_1.44.0".to_owned()),
        (
            "assessment_source",
            "rust_receiver_of_native_outcomes_and_R_exact_binomial_lookup".to_owned(),
        ),
        ("primary_status", status.to_owned()),
        ("planned_cases", "3072".to_owned()),
        ("native_computed", native_computed.to_string()),
        ("native_attempted", native_attempted.to_string()),
        (
            "native_missing_or_invalid",
            (3072 - native_computed).to_string(),
        ),
        ("native_receiver_failures", receiver_failures.to_string()),
        (
            "recurrence_native_mismatches",
            recurrence_mismatches.to_string(),
        ),
        ("primary_endpoints", "7".to_owned()),
        ("primary_interval_tail", format!("{:.17e}", 0.05 / 14.0)),
        ("practical_null_risk_ceiling", "0.075".to_owned()),
        ("strong_target_power_floor", "0.80".to_owned()),
        (
            "missing_policy",
            "worst_case_and_completion_veto".to_owned(),
        ),
        (
            "recurrence_assessment",
            "secondary_descriptive_unqualified".to_owned(),
        ),
        ("standalone_qualification", "false".to_owned()),
        ("replacement", "false".to_owned()),
        ("scientific_admission", "false".to_owned()),
        ("sample_admission", "false".to_owned()),
        ("performance_acceptance", "false".to_owned()),
        ("production_default_changed", "false".to_owned()),
    ] {
        writeln!(summary, "{key}\t{value}")?;
    }
    ensure(
        fs::read(directory.join("sha256sums.txt"))? == original_manifest,
        "native input manifest changed during Rust receiving",
    )?;
    verify_named_hashes(directory, &required_files)?;
    let mut receipt = File::create_new(receipt_path)?;
    writeln!(receipt, "key\tvalue")?;
    for (key, value) in [
        ("schema", "meth-enrichment-known-truth-rust-v1".to_owned()),
        ("planned_cases", "3072".to_owned()),
        ("native_available", native_computed.to_string()),
        (
            "native_input_hashes_reverified_after_receiving",
            "true".to_owned(),
        ),
        ("native_receiver_completed", receiver_completed.to_string()),
        ("native_receiver_failures", receiver_failures.to_string()),
        (
            "recurrence_failed_families",
            recurrence_failures.to_string(),
        ),
        (
            "recurrence_computed_families",
            (receiver_completed - recurrence_failures).to_string(),
        ),
        (
            "recurrence_not_evaluated_families",
            (3072 - receiver_completed).to_string(),
        ),
        (
            "recurrence_native_mismatched_terms",
            recurrence_mismatches.to_string(),
        ),
        (
            "native_mapping_and_PWF_tolerance",
            "1e-12_absolute_or_relative".to_owned(),
        ),
        (
            "recurrence_assessment",
            "secondary_descriptive_unqualified".to_owned(),
        ),
        ("replacement", "false".to_owned()),
        ("scientific_admission", "false".to_owned()),
        ("sample_admission", "false".to_owned()),
        ("performance_acceptance", "false".to_owned()),
        ("production_default_changed", "false".to_owned()),
    ] {
        writeln!(receipt, "{key}\t{value}")?;
    }
    drop((
        result_file,
        native_request_file,
        risk_file,
        primary_file,
        paired_file,
        summary,
        receipt,
    ));
    finish_reports(directory, &pending)?;
    println!(
        "known_truth_primary={status} native_computed={native_computed}/3072 \
         receiver_failures={receiver_failures} recurrence_mismatches={recurrence_mismatches} \
         standalone_qualification=false scientific_admission=false"
    );
    ensure(
        receiver_failures == 0,
        "known-truth native receiver regression",
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_truth_outputs_are_single_use_and_receipt_moves_last() {
        let root = std::env::temp_dir().join(format!("en07-reports-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let pending = start_reports(&root).unwrap();
        for path in REPORT_NAMES
            .map(|name| root.join(name))
            .iter()
            .chain(&pending)
        {
            fs::write(path, b"prior").unwrap();
            assert!(start_reports(&root).is_err());
            assert_eq!(fs::read(path).unwrap(), b"prior");
            fs::remove_file(path).unwrap();
        }
        for (path, name) in pending.iter().zip(REPORT_NAMES) {
            if name != "known-truth-summary.tsv" {
                fs::write(path, name).unwrap();
            }
        }
        assert!(finish_reports(&root, &pending).is_err());
        let receipt = "rust-known-truth-receipt.tsv";
        assert!(!root.join(receipt).exists());
        assert!(root.join(format!("{receipt}.pending")).is_file());
        assert!(start_reports(&root).is_err());
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn native_request_export_preserves_binary64_arguments_and_receiver_failures() {
        let odds = 1.0 + 2.0_f64.powi(-40);
        assert!(near(odds, 1.0));
        let request = TailRequest {
            set_id: "block-01".to_owned(),
            red: 1,
            white: 3,
            draws: 1,
            fractional_de: 1.0,
            reported_de: 1,
            odds,
        };
        let expected = odds / (odds + 3.0);
        let case = Case {
            scenario: 0,
            layout: 0,
            replicate: 1,
            selected: Vec::new(),
            genes: Vec::new(),
            native: vec![NativeResult {
                request: Some(request.clone()),
                probability: Some(expected),
                adjusted: Some(expected),
            }],
            status: "computed".to_owned(),
            selected_count: 0,
        };
        let native_request = diagnose_native_requests(&case.native);
        let probability = native_request.probability[0].unwrap();
        assert!((probability - expected).abs() < 1e-16);
        assert_ne!(probability, 0.25);
        let received = ReceivedCase {
            native_fdr: vec![expected],
            diagnostic_p: vec![Some(0.25)],
            diagnostic_fdr: Some(vec![0.25]),
            diagnostic_status: vec!["computed".to_owned()],
            derived_requests: vec![TailRequest {
                odds: 1.0,
                ..request
            }],
            native_request,
        };
        let mut output = Vec::new();
        write_native_request_row(
            &mut output,
            "case-1",
            "block-01",
            0,
            &case,
            Some(&received),
            "concordant",
        )
        .unwrap();
        let text = String::from_utf8(output).unwrap();
        let values: Vec<_> = text.trim_end().split('\t').collect();
        let headers: Vec<_> = NATIVE_REQUEST_HEADER.split('\t').collect();
        assert_eq!(headers.len(), 27);
        assert_eq!(values.len(), headers.len());
        let row: BTreeMap<_, _> = headers.into_iter().zip(values).collect();
        assert_eq!(row["case_id"], "case-1");
        assert_eq!(row["set_id"], "block-01");
        assert_eq!(row["native_odds_bits"], format!("{:016x}", odds.to_bits()));
        assert_eq!(row["rust_odds_bits"], format!("{:016x}", 1.0_f64.to_bits()));
        assert_eq!(number(row["native_raw_p"]).unwrap(), expected);
        assert_eq!(number(row["rust_request_p"]).unwrap(), 0.25);
        assert_eq!(number(row["native_request_p"]).unwrap(), probability);
        assert_eq!(row["rust_request_fdr_status"], "computed");
        assert_eq!(row["native_request_fdr_status"], "computed");

        let mut output = Vec::new();
        write_native_request_row(
            &mut output,
            "case-1",
            "block-01",
            0,
            &case,
            None,
            "error:mapping",
        )
        .unwrap();
        let text = String::from_utf8(output).unwrap();
        let row: BTreeMap<_, _> = NATIVE_REQUEST_HEADER
            .split('\t')
            .zip(text.trim_end().split('\t'))
            .collect();
        assert_eq!(row["native_odds_bits"], format!("{:016x}", odds.to_bits()));
        assert_eq!(row["rust_odds_bits"], "NA");
        assert_eq!(row["native_request_p"], "NA");
        assert_eq!(row["receiver_status"], "error:mapping");
        assert_eq!(row["native_request_status"], "not_computed");
        assert_eq!(row["native_request_fdr_status"], "error:incomplete_family");
    }

    #[test]
    fn incomplete_native_request_family_retains_computed_p_without_bh() {
        let native = [
            NativeResult {
                request: Some(TailRequest {
                    set_id: "block-01".to_owned(),
                    red: 1,
                    white: 3,
                    draws: 1,
                    fractional_de: 1.0,
                    reported_de: 1,
                    odds: 1.0,
                }),
                probability: Some(0.25),
                adjusted: None,
            },
            NativeResult {
                request: None,
                probability: None,
                adjusted: None,
            },
        ];
        let diagnostic = diagnose_native_requests(&native);
        assert_eq!(diagnostic.probability, [Some(0.25), None]);
        assert_eq!(diagnostic.status, ["computed", "native_unavailable"]);
        assert!(diagnostic.adjusted.is_none());
        assert_eq!(diagnostic.adjusted_status, "error:incomplete_family");
    }

    fn endpoint_intervals(n: usize) -> Intervals {
        let tail: f64 = 0.05 / 14.0;
        BTreeMap::from([
            (
                ("primary".to_owned(), n, 0),
                Interval {
                    lower: 0.0,
                    upper: 1.0 - tail.powf(1.0 / n as f64),
                },
            ),
            (
                ("primary".to_owned(), n, n),
                Interval {
                    lower: tail.powf(1.0 / n as f64),
                    upper: 1.0,
                },
            ),
        ])
    }

    fn constant_family_count(p: f64, n: usize) -> Count {
        let adjusted = adjust_bh(&[p; 11]).unwrap();
        let mut count = Count::default();
        for _ in 0..n {
            count.record(selected_event(Some(&adjusted), None));
        }
        count
    }

    #[test]
    fn changed_interval_alpha_dimensions_and_analytic_endpoints_are_rejected() {
        let tail: f64 = 0.05 / 14.0;
        let upper = 1.0 - tail.powf(1.0 / 512.0);
        assert!(checked_interval("primary", 512, 0, tail, 0.0, upper).is_ok());
        assert!(checked_interval("primary", 512, 0, 0.025, 0.0, upper).is_err());
        assert!(checked_interval("primary", 511, 0, tail, 0.0, upper).is_err());
        assert!(checked_interval("primary", 512, 0, tail, 0.0, 0.0).is_err());
        assert!(checked_interval("primary", 512, 0, tail, 0.001, upper).is_err());
        assert!(checked_interval("joint_methods", 512, 0, tail, 0.0, upper).is_err());
    }

    #[test]
    fn verify_both_tails_of_the_frozen_interior_intervals() {
        // From the complete R qbeta lookup. The changed values at 99/128
        // still bracket the estimate and lie between the adjacent rows.
        let tail = 0.05 / 14.0;
        let lower = 0.660_033_877_495_748_4;
        let upper = 0.864_114_204_384_268_9;
        assert!(checked_interval("primary", 128, 99, tail, lower, upper).is_ok());
        assert!(checked_interval("primary", 128, 99, tail, lower + 0.001, upper).is_err());
        assert!(checked_interval("primary", 128, 99, tail, lower, upper - 0.001).is_err());

        for (kind, alpha, count, low, high) in [
            (
                "primary",
                tail,
                2,
                0.000_170_059_662_096_650_5,
                0.018_781_813_972_575_28,
            ),
            (
                "pointwise",
                0.025,
                256,
                0.455_821_674_119_619_94,
                0.544_178_325_880_380_1,
            ),
            (
                "paired",
                0.0125,
                1,
                2.456_763_220_855_466e-5,
                0.012_397_457_103_173_082,
            ),
            (
                "paired",
                0.0125,
                511,
                0.987_602_542_896_826_9,
                0.999_975_432_367_791_4,
            ),
        ] {
            assert!(checked_interval(kind, 512, count, alpha, low, high).is_ok());
            assert!(checked_interval(kind, 512, count, alpha, 0.0, high).is_err());
            assert!(checked_interval(kind, 512, count, alpha, low, 1.0).is_err());
        }
    }

    #[test]
    fn all_small_probabilities_are_falsified_by_the_actual_primary_gate() {
        let null = constant_family_count(0.001, 512);
        let power = constant_family_count(0.001, 128);
        let null_interval = null.interval(&endpoint_intervals(512), "primary").unwrap();
        let power_interval = power.interval(&endpoint_intervals(128), "primary").unwrap();
        assert_eq!(
            primary_status(
                &[(null, null_interval); 5],
                &[(power, power_interval); 2],
                true
            ),
            "falsified_practical_null_risk",
        );
    }

    #[test]
    fn all_one_probabilities_cannot_pass_by_having_no_false_positives() {
        let null = constant_family_count(1.0, 512);
        let power = constant_family_count(1.0, 128);
        let null_interval = null.interval(&endpoint_intervals(512), "primary").unwrap();
        let power_interval = power.interval(&endpoint_intervals(128), "primary").unwrap();
        assert_eq!(
            primary_status(
                &[(null, null_interval); 5],
                &[(power, power_interval); 2],
                true
            ),
            "strong_target_power_below_floor",
        );
    }

    #[test]
    fn missing_results_are_worst_case_and_veto_otherwise_supported_endpoints() {
        let mut missing = Count::default();
        for _ in 0..512 {
            missing.record(None);
        }
        let bound = missing
            .interval(&endpoint_intervals(512), "primary")
            .unwrap();
        assert_eq!(bound.lower, 0.0);
        assert_eq!(bound.upper, 1.0);
        let null = constant_family_count(1.0, 512);
        let power = constant_family_count(0.001, 128);
        let null_interval = null.interval(&endpoint_intervals(512), "primary").unwrap();
        let power_interval = power.interval(&endpoint_intervals(128), "primary").unwrap();
        assert_eq!(
            primary_status(
                &[(null, null_interval); 5],
                &[(power, power_interval); 2],
                true
            ),
            "bounded_primary_checks_supported",
        );
        assert_eq!(
            primary_status(
                &[(null, null_interval); 5],
                &[(power, power_interval); 2],
                false
            ),
            "inconclusive",
        );
        assert_eq!(
            primary_status(&[(missing, bound); 5], &[(power, power_interval); 2], false),
            "inconclusive",
        );
    }
}
