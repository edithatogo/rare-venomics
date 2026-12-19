use clap::Parser;
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    fs::File,
    io::Read,
    path::PathBuf,
    process::ExitCode,
};

type ProcessResult =
    Result<(String, BTreeMap<String, (Row, DiplotypeKind)>, usize), Box<dyn std::error::Error>>;

#[derive(Parser)]
#[command(
    about = "Read-only reference replay and bounded CYP3A5 lookup; not clinical interpretation"
)]
struct Args {
    #[arg(long)]
    reference: Option<PathBuf>,
    #[arg(long)]
    sha256: Option<String>,
    #[arg(long)]
    source_version: Option<String>,
    #[arg(long, default_value = "CYP3A5")]
    gene: String,
    #[arg(long, required_unless_present_any = ["replay", "corpus_replay"], conflicts_with = "replay", conflicts_with = "corpus_replay")]
    diplotype: Option<String>,
    #[arg(long)]
    replay: bool,
    #[arg(long)]
    corpus_replay: Option<PathBuf>,
    #[arg(long)]
    corpus_manifest: Option<PathBuf>,
}

#[derive(Deserialize)]
struct Table {
    gene: String,
    version: String,
    diplotypes: Vec<Row>,
}

#[derive(Deserialize)]
struct Row {
    diplotype: String,
    diplotypekey: BTreeMap<String, u8>,
    phenotype: String,
    #[serde(default)]
    #[expect(dead_code)]
    phased: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum DiplotypeKind {
    Simple,
    Phased,
}

fn simple_pair(value: &str) -> Option<[&str; 2]> {
    let (left, right) = value.split_once('/')?;
    let valid = |allele: &str| {
        allele.strip_prefix('*').is_some_and(|number| {
            !number.is_empty() && number.bytes().all(|byte| byte.is_ascii_digit())
        })
    };
    if !valid(left) || !valid(right) {
        return None;
    }
    let mut pair = [left, right];
    pair.sort_unstable();
    Some(pair)
}

fn parse_phased(value: &str) -> Option<[&str; 2]> {
    let (left, right) = value.split_once('|')?;
    let valid = |allele: &str| {
        allele.strip_prefix('*').is_some_and(|number| {
            !number.is_empty() && number.bytes().all(|byte| byte.is_ascii_digit())
        })
    };
    if !valid(left) || !valid(right) {
        return None;
    }
    Some([left, right])
}

fn classify_diplotype(value: &str) -> Option<DiplotypeKind> {
    if parse_phased(value).is_some() {
        Some(DiplotypeKind::Phased)
    } else if simple_pair(value).is_some() {
        Some(DiplotypeKind::Simple)
    } else {
        None
    }
}

#[derive(Deserialize)]
struct ManifestEntry {
    gene: String,
    version: String,
    reference_path: PathBuf,
    expected_sha256: String,
}

#[derive(Deserialize)]
struct CorpusManifest {
    schema_version: u32,
    entries: Vec<ManifestEntry>,
}

fn resolve<'a>(
    rows: &'a BTreeMap<String, (Row, DiplotypeKind)>,
    query: &str,
) -> (&'static str, Option<&'a Row>) {
    let query_kind = classify_diplotype(query);
    match query_kind {
        Some(DiplotypeKind::Phased) => {
            let pair = parse_phased(query);
            let row = pair.and_then(|alleles| rows.get(&alleles.join("|")));
            let status = match (pair, row) {
                (None, _) => "unsupported",
                (Some(_), None) => {
                    // Check if simple version exists (phase mismatch)
                    if let Some(pair) = pair {
                        let mut unphased = pair;
                        unphased.sort_unstable();
                        if rows.contains_key(&unphased.join("/")) {
                            "unsupported"
                        } else {
                            "unmapped"
                        }
                    } else {
                        "unmapped"
                    }
                }
                (Some(_), Some((_row, DiplotypeKind::Phased))) => "phased_match",
                (Some(_), Some(_)) => "unsupported", // kind mismatch
            };
            (status, row.map(|(r, _)| r))
        }
        Some(DiplotypeKind::Simple) => {
            let pair = simple_pair(query);
            let row = pair.and_then(|alleles| rows.get(&alleles.join("/")));
            let status = match (pair, row) {
                (None, _) => "unsupported",
                (Some(_), None) => {
                    // Check if phased version exists (phase mismatch)
                    if let Some(pair) = pair {
                        let reversed = [pair[1], pair[0]];
                        if rows.contains_key(&pair.join("|"))
                            || rows.contains_key(&reversed.join("|"))
                        {
                            "unsupported"
                        } else {
                            "unmapped"
                        }
                    } else {
                        "unmapped"
                    }
                }
                (Some(_), Some((_row, DiplotypeKind::Simple))) => "reference_match",
                (Some(_), Some(_)) => "unsupported", // kind mismatch
            };
            (status, row.map(|(r, _)| r))
        }
        None => ("unsupported", None),
    }
}

fn phased_replay_matches(rows: &BTreeMap<String, (Row, DiplotypeKind)>, row: &Row) -> usize {
    let Some(pair) = parse_phased(&row.diplotype) else {
        return 0;
    };
    let reversed = [pair[1], pair[0]].join("|");
    let (status, found) = resolve(rows, &row.diplotype);
    let exact = status == "phased_match" && found.is_some_and(|found| std::ptr::eq(found, row));
    let (status, found) = resolve(rows, &reversed);
    let reverse = if let Some((expected, DiplotypeKind::Phased)) = rows.get(&reversed) {
        status == "phased_match" && found.is_some_and(|found| std::ptr::eq(found, expected))
    } else {
        let mut unphased = pair;
        unphased.sort_unstable();
        let expected_status = if rows.contains_key(&unphased.join("/")) {
            "unsupported"
        } else {
            "unmapped"
        };
        status == expected_status && found.is_none()
    };
    usize::from(exact) + usize::from(reverse)
}

fn process_single_reference(
    path: &PathBuf,
    expected_sha256: &str,
    gene: &str,
    version: &str,
) -> ProcessResult {
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut bytes = Vec::new();
    File::open(path)?.take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err("reference exceeds 16 MiB".into());
    }
    let digest: String = Sha256::digest(&bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    if digest != expected_sha256 {
        return Err("reference SHA-256 mismatch".into());
    }
    let table: Table = serde_json::from_slice(&bytes)?;
    let gene_bytes = gene.as_bytes();
    if gene_bytes.len() > 20
        || !gene_bytes.first().is_some_and(u8::is_ascii_uppercase)
        || !gene_bytes
            .iter()
            .all(|byte| byte.is_ascii_uppercase() || byte.is_ascii_digit())
        || table.gene != gene
        || version.is_empty()
        || table.version != version
    {
        return Err("reference gene or version mismatch".into());
    }
    if table.diplotypes.is_empty() {
        return Err("empty reference table".into());
    }
    let mut rows = BTreeMap::new();
    let total_rows = table.diplotypes.len();
    for row in table.diplotypes {
        let kind = match classify_diplotype(&row.diplotype) {
            Some(k) => k,
            None => continue, // Skip non-simple/non-phased rows; they are held, not errors
        };
        let key = match kind {
            DiplotypeKind::Simple => {
                let pair = simple_pair(&row.diplotype).ok_or("unsupported reference diplotype")?;
                pair.join("/")
            }
            DiplotypeKind::Phased => {
                let pair = parse_phased(&row.diplotype).ok_or("unsupported reference diplotype")?;
                pair.join("|")
            }
        };
        let mut counts = BTreeMap::new();
        let alleles = match kind {
            DiplotypeKind::Simple => {
                simple_pair(&row.diplotype).ok_or("unsupported reference diplotype")?
            }
            DiplotypeKind::Phased => {
                parse_phased(&row.diplotype).ok_or("unsupported reference diplotype")?
            }
        };
        for allele in alleles {
            *counts.entry(allele.to_owned()).or_insert(0u8) += 1;
        }
        if counts != row.diplotypekey || row.phenotype.trim().is_empty() {
            return Err("invalid reference row".into());
        }
        if rows.insert(key, (row, kind)).is_some() {
            return Err("duplicate reference diplotype".into());
        }
    }
    Ok((digest, rows, total_rows))
}

fn corpus_replay(manifest_path: &PathBuf) -> Result<Value, Box<dyn std::error::Error>> {
    let manifest_bytes = fs::read(manifest_path)?;
    let manifest: CorpusManifest = serde_json::from_slice(&manifest_bytes)?;
    if manifest.schema_version != 1 {
        return Err("unsupported manifest schema version".into());
    }
    if manifest.entries.is_empty() {
        return Err("manifest has no entries".into());
    }

    let mut total_simple_rows = 0usize;
    let mut total_phased_rows = 0usize;
    let mut total_reference_rows = 0usize;
    let mut total_expected_lookups = 0usize;
    let mut total_matching_lookups = 0usize;
    let mut tables_with_simple = 0usize;
    let mut tables_without_simple = 0usize;
    let mut per_gene_results = Vec::new();
    let mut seen_genes = BTreeSet::new();

    for entry in &manifest.entries {
        if !seen_genes.insert(entry.gene.as_str()) {
            return Err("duplicate manifest gene entry".into());
        }
        let (digest, rows, ref_rows) = process_single_reference(
            &entry.reference_path,
            &entry.expected_sha256,
            &entry.gene,
            &entry.version,
        )?;

        total_reference_rows += ref_rows;

        let simple_rows: Vec<_> = rows
            .values()
            .filter(|(row, kind)| {
                *kind == DiplotypeKind::Simple && simple_pair(&row.diplotype).is_some()
            })
            .collect();
        let phased_rows: Vec<_> = rows
            .values()
            .filter(|(row, kind)| {
                *kind == DiplotypeKind::Phased && parse_phased(&row.diplotype).is_some()
            })
            .collect();

        if simple_rows.is_empty() && phased_rows.is_empty() {
            tables_without_simple += 1;
            per_gene_results.push(json!({
                "gene": entry.gene,
                "version": entry.version,
                "input_sha256": digest,
                "reference_rows": ref_rows,
                "simple_rows": 0,
                "phased_rows": 0,
                "expected_lookups": 0,
                "matching_lookups": 0,
                "mismatches": 0,
                "status": "no_simple_rows_held"
            }));
            continue;
        }

        tables_with_simple += 1;
        let gene_simple_rows = simple_rows.len();
        let gene_phased_rows = phased_rows.len();
        total_simple_rows += gene_simple_rows;
        total_phased_rows += gene_phased_rows;
        let gene_expected_lookups = gene_simple_rows * 2 + gene_phased_rows * 2;
        total_expected_lookups += gene_expected_lookups;

        let gene_matching_lookups: usize = simple_rows
            .iter()
            .map(|(row, _)| {
                let reversed = row.diplotype.split('/').rev().collect::<Vec<_>>().join("/");
                [row.diplotype.as_str(), reversed.as_str()]
                    .into_iter()
                    .filter(|query| {
                        resolve(&rows, query)
                            .1
                            .is_some_and(|found| std::ptr::eq(found, row))
                    })
                    .count()
            })
            .sum::<usize>()
            + phased_rows
                .iter()
                .map(|(row, _)| phased_replay_matches(&rows, row))
                .sum::<usize>();
        total_matching_lookups += gene_matching_lookups;

        per_gene_results.push(json!({
            "gene": entry.gene,
            "version": entry.version,
            "input_sha256": digest,
            "reference_rows": ref_rows,
            "simple_rows": gene_simple_rows,
            "phased_rows": gene_phased_rows,
            "expected_lookups": gene_expected_lookups,
            "matching_lookups": gene_matching_lookups,
            "mismatches": gene_expected_lookups - gene_matching_lookups,
            "status": "replay_observed"
        }));
    }

    Ok(json!({
        "schema_version": 1,
        "status": "corpus_replay_observed",
        "total_genes": manifest.entries.len(),
        "tables_with_simple_rows": tables_with_simple,
        "tables_without_simple_rows_held": tables_without_simple,
        "total_reference_rows": total_reference_rows,
        "total_simple_rows": total_simple_rows,
        "total_phased_rows": total_phased_rows,
        "total_expected_lookups": total_expected_lookups,
        "total_matching_lookups": total_matching_lookups,
        "total_mismatches": total_expected_lookups - total_matching_lookups,
        "per_gene": per_gene_results,
        "source_claims_verified": false,
        "analysis_admitted": false
    }))
}

fn lookup(args: Args) -> Result<Value, Box<dyn std::error::Error>> {
    if let Some(manifest_path) = args.corpus_replay {
        return corpus_replay(&manifest_path);
    }

    let reference = args.reference.ok_or("reference path required")?;
    let sha256 = args.sha256.ok_or("sha256 required")?;
    let source_version = args.source_version.ok_or("source_version required")?;
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut bytes = Vec::new();
    File::open(&reference)?
        .take(LIMIT + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err("reference exceeds 16 MiB".into());
    }
    let digest: String = Sha256::digest(&bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    if digest != sha256 {
        return Err("reference SHA-256 mismatch".into());
    }
    let table: Table = serde_json::from_slice(&bytes)?;
    let gene = args.gene.as_bytes();
    if gene.len() > 20
        || !gene.first().is_some_and(u8::is_ascii_uppercase)
        || !gene
            .iter()
            .all(|byte| byte.is_ascii_uppercase() || byte.is_ascii_digit())
        || table.gene != args.gene
        || source_version.is_empty()
        || table.version != source_version
    {
        return Err("reference gene or version mismatch".into());
    }
    if table.diplotypes.is_empty() {
        return Err("empty reference table".into());
    }
    let mut rows = BTreeMap::new();
    for row in table.diplotypes {
        let kind = classify_diplotype(&row.diplotype).ok_or("unsupported reference diplotype")?;
        let key = match kind {
            DiplotypeKind::Simple => {
                let pair = simple_pair(&row.diplotype).ok_or("unsupported reference diplotype")?;
                pair.join("/")
            }
            DiplotypeKind::Phased => {
                let pair = parse_phased(&row.diplotype).ok_or("unsupported reference diplotype")?;
                pair.join("|")
            }
        };
        let mut counts = BTreeMap::new();
        let alleles = match kind {
            DiplotypeKind::Simple => {
                simple_pair(&row.diplotype).ok_or("unsupported reference diplotype")?
            }
            DiplotypeKind::Phased => {
                parse_phased(&row.diplotype).ok_or("unsupported reference diplotype")?
            }
        };
        for allele in alleles {
            *counts.entry(allele.to_owned()).or_insert(0u8) += 1;
        }
        if counts != row.diplotypekey || row.phenotype.trim().is_empty() {
            return Err("invalid reference row".into());
        }
        if rows.insert(key, (row, kind)).is_some() {
            return Err("duplicate reference diplotype".into());
        }
    }
    if args.replay {
        let simple_rows: Vec<_> = rows
            .values()
            .filter(|(_, k)| *k == DiplotypeKind::Simple)
            .collect();
        let phased_rows: Vec<_> = rows
            .values()
            .filter(|(_, k)| *k == DiplotypeKind::Phased)
            .collect();
        let matching_lookups: usize = simple_rows
            .iter()
            .map(|(row, _)| {
                let reversed = row.diplotype.split('/').rev().collect::<Vec<_>>().join("/");
                [row.diplotype.as_str(), reversed.as_str()]
                    .into_iter()
                    .filter(|query| {
                        resolve(&rows, query)
                            .1
                            .is_some_and(|found| std::ptr::eq(found, row))
                    })
                    .count()
            })
            .sum::<usize>()
            + phased_rows
                .iter()
                .map(|(row, _)| phased_replay_matches(&rows, row))
                .sum::<usize>();
        let expected_lookups = simple_rows.len() * 2 + phased_rows.len() * 2;
        return Ok(json!({
            "schema_version": 1,
            "gene": table.gene,
            "source_version": table.version,
            "input_sha256": digest,
            "reference_rows": rows.len(),
            "simple_rows": simple_rows.len(),
            "phased_rows": phased_rows.len(),
            "status": "reference_replay_observed",
            "expected_lookups": expected_lookups,
            "matching_lookups": matching_lookups,
            "mismatches": expected_lookups - matching_lookups,
            "source_claims_verified": false,
            "analysis_admitted": false
        }));
    }
    let query = args.diplotype.as_deref().unwrap_or_default();
    let (status, row) = resolve(&rows, query);
    Ok(json!({
        "schema_version": 1,
        "gene": table.gene,
        "source_version": table.version,
        "input_sha256": digest,
        "reference_rows": rows.len(),
        "query_diplotype": query,
        "status": status,
        "source_diplotype": row.map(|r| &r.diplotype),
        "phenotype": row.map(|r| &r.phenotype),
        "source_claims_verified": false,
        "analysis_admitted": false
    }))
}

fn main() -> ExitCode {
    match lookup(Args::parse()) {
        Ok(report) => {
            println!("{report}");
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("PGx reference lookup failed: {error}");
            ExitCode::FAILURE
        }
    }
}
