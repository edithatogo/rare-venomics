use clap::Parser;
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, fs::File, io::Read, path::PathBuf, process::ExitCode};

#[derive(Parser)]
#[command(
    about = "Read-only reference replay and bounded CYP3A5 lookup; not clinical interpretation"
)]
struct Args {
    #[arg(long)]
    reference: PathBuf,
    #[arg(long)]
    sha256: String,
    #[arg(long)]
    source_version: String,
    #[arg(long, default_value = "CYP3A5")]
    gene: String,
    #[arg(long, required_unless_present = "replay", conflicts_with = "replay")]
    diplotype: Option<String>,
    #[arg(long)]
    replay: bool,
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

fn resolve<'a>(rows: &'a BTreeMap<String, Row>, query: &str) -> (&'static str, Option<&'a Row>) {
    let pair = simple_pair(query);
    let row = pair.and_then(|alleles| rows.get(&alleles.join("/")));
    let status = match (pair, row) {
        (None, _) => "unsupported",
        (Some(_), None) => "unmapped",
        (Some(_), Some(_)) => "reference_match",
    };
    (status, row)
}

fn lookup(args: Args) -> Result<Value, Box<dyn std::error::Error>> {
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut bytes = Vec::new();
    File::open(&args.reference)?
        .take(LIMIT + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err("reference exceeds 16 MiB".into());
    }
    let digest: String = Sha256::digest(&bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    if digest != args.sha256 {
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
        || (!args.replay && table.gene != "CYP3A5")
        || args.source_version.is_empty()
        || table.version != args.source_version
    {
        return Err("reference gene or version mismatch".into());
    }
    if table.diplotypes.is_empty() {
        return Err("empty reference table".into());
    }
    let mut rows = BTreeMap::new();
    for row in table.diplotypes {
        let pair = simple_pair(&row.diplotype).ok_or("unsupported reference diplotype")?;
        let mut counts = BTreeMap::new();
        for allele in pair {
            *counts.entry(allele.to_owned()).or_insert(0u8) += 1;
        }
        if counts != row.diplotypekey || row.phenotype.trim().is_empty() {
            return Err("invalid reference row".into());
        }
        if rows.insert(pair.join("/"), row).is_some() {
            return Err("duplicate reference diplotype".into());
        }
    }
    if args.replay {
        let matching_lookups: usize = rows
            .values()
            .map(|row| {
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
            .sum();
        let expected_lookups = rows.len() * 2;
        return Ok(json!({
            "schema_version": 1,
            "gene": table.gene,
            "source_version": table.version,
            "input_sha256": digest,
            "reference_rows": rows.len(),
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
