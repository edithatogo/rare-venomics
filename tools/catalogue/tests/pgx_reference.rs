use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    fs,
    process::{Command, Output},
    time::{SystemTime, UNIX_EPOCH},
};

fn hash(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

fn fixture() -> Value {
    json!({
        "gene": "CYP3A5",
        "version": "invented-test-v1",
        "diplotypes": [
            {"diplotype":"*1/*1","diplotypekey":{"*1":2},"phenotype":"Invented A"},
            {"diplotype":"*1/*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"Indeterminate"}
        ]
    })
}

fn fixture_no_simple() -> Value {
    json!({
        "gene": "DPYD",
        "version": "invented-test-v1",
        "diplotypes": [
            {"diplotype":"*1/*2/*3","diplotypekey":{"*1":1,"*2":1,"*3":1},"phenotype":"Complex A"},
            {"diplotype":"*2/*4/*5","diplotypekey":{"*2":1,"*4":1,"*5":1},"phenotype":"Complex B"}
        ]
    })
}

#[test]
fn lookup_retains_unknowns_and_rejects_invalid_tables() {
    let root = std::env::temp_dir().join(format!(
        "pgx-reference-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();
    let path = root.join("reference.json");
    let call = |digest: &str, diplotype: &str, version: &str| -> Output {
        Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
            .arg("--reference")
            .arg(&path)
            .args(["--sha256", digest, "--source-version", version])
            .arg("--diplotype")
            .arg(diplotype)
            .output()
            .unwrap()
    };
    let bytes = serde_json::to_vec(&fixture()).unwrap();
    let digest = hash(&bytes);
    fs::write(&path, &bytes).unwrap();
    for (query, status, phenotype) in [
        ("*1/*1", "reference_match", json!("Invented A")),
        ("*3/*1", "reference_match", json!("Indeterminate")),
        ("*1/*99", "unmapped", Value::Null),
        ("*1/.", "unsupported", Value::Null),
        ("", "unsupported", Value::Null),
        ("*1/*3/*3", "unsupported", Value::Null),
        ("*1x2/*3", "unsupported", Value::Null),
    ] {
        let output = call(&digest, query, "invented-test-v1");
        assert!(output.status.success(), "{query}");
        let report: Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(report["status"], status);
        assert_eq!(report["phenotype"], phenotype);
        assert_eq!(report["input_sha256"], digest);
        assert_eq!(report["analysis_admitted"], false);
        assert_eq!(report["source_claims_verified"], false);
        assert_eq!(report["query_diplotype"], query);
        if query == "*3/*1" {
            assert_eq!(report["source_diplotype"], "*1/*3");
        }
        assert_eq!(fs::read(&path).unwrap(), bytes);
    }
    let rejected = |output: Output| {
        assert_eq!(output.status.code(), Some(1));
        assert!(output.stdout.is_empty());
    };
    rejected(call(&"0".repeat(64), "*1/*1", "invented-test-v1"));
    rejected(call(&digest, "*1/*1", "other-version"));
    rejected(call(&digest, "*1/*1", ""));
    for (field, replacement) in [
        ("gene", json!("OTHER")),
        ("diplotypes", json!([])),
        (
            "diplotypes",
            json!([{"diplotype":"*1/.", "diplotypekey":{"*1":1,".":1},"phenotype":"A"}]),
        ),
        (
            "diplotypes",
            json!([{"diplotype":"*1/*1", "diplotypekey":{"*1":1},"phenotype":"A"}]),
        ),
        (
            "diplotypes",
            json!([{"diplotype":"*1/*1", "diplotypekey":{"*1":2},"phenotype":""}]),
        ),
        (
            "diplotypes",
            json!([
                {"diplotype":"*1/*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"A"},
                {"diplotype":"*3/*1","diplotypekey":{"*1":1,"*3":1},"phenotype":"B"}
            ]),
        ),
    ] {
        let mut invalid = fixture();
        invalid[field] = replacement;
        let data = serde_json::to_vec(&invalid).unwrap();
        fs::write(&path, &data).unwrap();
        rejected(call(&hash(&data), "*1/*1", "invented-test-v1"));
    }
    fs::write(&path, b"{").unwrap();
    rejected(call(&hash(b"{"), "*1/*1", "invented-test-v1"));
    fs::write(&path, vec![b' '; 16 * 1024 * 1024 + 1]).unwrap();
    rejected(call(&digest, "*1/*1", "invented-test-v1"));
    fs::remove_file(&path).unwrap();
    rejected(call(&digest, "*1/*1", "invented-test-v1"));
    fs::remove_dir_all(root).unwrap();
}

#[test]
fn phased_diplotype_parsing_and_resolution() {
    let root = std::env::temp_dir().join(format!(
        "pgx-phased-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();
    let path = root.join("reference.json");

    let phased_fixture = json!({
        "gene": "CYP2D6",
        "version": "invented-phased-v1",
        "diplotypes": [
            {"diplotype":"*1|*2","diplotypekey":{"*1":1,"*2":1},"phenotype":"Normal Metabolizer","phased":true},
            {"diplotype":"*2|*1","diplotypekey":{"*1":1,"*2":1},"phenotype":"Normal Metabolizer","phased":true},
            {"diplotype":"*1/*4","diplotypekey":{"*1":1,"*4":1},"phenotype":"Intermediate Metabolizer","phased":false},
            {"diplotype":"*4/*4","diplotypekey":{"*4":2},"phenotype":"Poor Metabolizer","phased":false}
        ]
    });
    let bytes = serde_json::to_vec(&phased_fixture).unwrap();
    let digest = hash(&bytes);
    fs::write(&path, &bytes).unwrap();

    let call = |digest: &str, diplotype: &str, version: &str| -> Output {
        Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
            .arg("--reference")
            .arg(&path)
            .args([
                "--sha256",
                digest,
                "--source-version",
                version,
                "--gene",
                "CYP2D6",
            ])
            .arg("--diplotype")
            .arg(diplotype)
            .output()
            .unwrap()
    };

    // Test phased query matches phased reference (exact phase)
    let output = call(&digest, "*1|*2", "invented-phased-v1");
    assert!(output.status.success(), "phased exact match");
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["status"], "phased_match");
    assert_eq!(report["phenotype"], "Normal Metabolizer");

    // Test phased query with reversed phase should be distinct
    let output = call(&digest, "*2|*1", "invented-phased-v1");
    assert!(output.status.success(), "phased reversed match");
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["status"], "phased_match");
    assert_eq!(report["phenotype"], "Normal Metabolizer");

    // Test unphased query against phased reference should be unsupported (phase matters)
    let output = call(&digest, "*1/*2", "invented-phased-v1");
    assert!(output.status.success(), "unphased vs phased");
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["status"], "unsupported");

    // Test unphased query matches unphased reference
    let output = call(&digest, "*1/*4", "invented-phased-v1");
    assert!(output.status.success(), "unphased match");
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["status"], "reference_match");
    assert_eq!(report["phenotype"], "Intermediate Metabolizer");

    // Test unphased reversed matches (order-independent for unphased)
    let output = call(&digest, "*4/*1", "invented-phased-v1");
    assert!(output.status.success(), "unphased reversed");
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report["status"], "reference_match");

    fs::remove_dir_all(root).unwrap();
}

#[test]
fn phased_replay_checks_exact_and_reversed_expected_results() {
    let root = std::env::temp_dir().join(format!(
        "pgx-phase-replay-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();
    let path = root.join("reference.json");
    let manifest_path = root.join("manifest.json");
    let mut table = json!({
        "gene": "CYP2D6",
        "version": "invented-test-v1",
        "diplotypes": [
            {"diplotype":"*1|*2","diplotypekey":{"*1":1,"*2":1},"phenotype":"Phase A"},
            {"diplotype":"*2|*1","diplotypekey":{"*1":1,"*2":1},"phenotype":"Phase B"},
            {"diplotype":"*1|*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"Phase C"},
            {"diplotype":"*1|*4","diplotypekey":{"*1":1,"*4":1},"phenotype":"Phase D"},
            {"diplotype":"*1/*4","diplotypekey":{"*1":1,"*4":1},"phenotype":"Unphased"}
        ]
    });
    for omit_reverse in [false, true] {
        if omit_reverse {
            table["diplotypes"].as_array_mut().unwrap().remove(1);
        }
        let data = serde_json::to_vec(&table).unwrap();
        fs::write(&path, &data).unwrap();
        let digest = hash(&data);
        let expected = if omit_reverse { 8 } else { 10 };
        let output = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
            .arg("--reference")
            .arg(&path)
            .args([
                "--sha256",
                &digest,
                "--source-version",
                "invented-test-v1",
                "--gene",
                "CYP2D6",
                "--replay",
            ])
            .output()
            .unwrap();
        assert!(output.status.success());
        let report: Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(report["expected_lookups"], expected);
        assert_eq!(report["matching_lookups"], expected);
        assert_eq!(report["mismatches"], 0);
        let manifest = json!({
            "schema_version": 1,
            "entries": [
                {"gene":"CYP2D6","version":"invented-test-v1",
                 "reference_path":path,"expected_sha256":digest}
            ]
        });
        fs::write(&manifest_path, serde_json::to_vec(&manifest).unwrap()).unwrap();
        let output = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
            .arg("--corpus-replay")
            .arg(&manifest_path)
            .output()
            .unwrap();
        assert!(output.status.success());
        let report: Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(report["total_expected_lookups"], expected);
        assert_eq!(report["total_matching_lookups"], expected);
        assert_eq!(report["total_mismatches"], 0);
        assert_eq!(report["analysis_admitted"], false);
    }
    fs::remove_dir_all(root).unwrap();
}

#[test]
fn replay_checks_complete_simple_tables_without_extending_single_call_scope() {
    let root = std::env::temp_dir().join(format!(
        "pgx-replay-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();
    let path = root.join("reference.json");
    let call = |gene: &str, mode: &[&str], table: &Value| -> Output {
        let data = serde_json::to_vec(table).unwrap();
        fs::write(&path, &data).unwrap();
        let digest = hash(&data);
        Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
            .arg("--reference")
            .arg(&path)
            .args(["--sha256", &digest, "--source-version", "invented-test-v1"])
            .args(["--gene", gene])
            .args(mode)
            .output()
            .unwrap()
    };
    let mut table = fixture();
    for gene in ["CYP3A5", "SYNTHETIC", "SYNTHETIC2"] {
        table["gene"] = json!(gene);
        let output = call(gene, &["--replay"], &table);
        assert!(output.status.success());
        let receipt: Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(receipt["status"], "reference_replay_observed");
        assert_eq!(receipt["gene"], gene);
        assert_eq!(receipt["reference_rows"], 2);
        assert_eq!(receipt["expected_lookups"], 4);
        assert_eq!(receipt["matching_lookups"], 4);
        assert_eq!(receipt["mismatches"], 0);
        assert_eq!(receipt["analysis_admitted"], false);
        assert_eq!(receipt["source_claims_verified"], false);
        assert!(receipt.get("phenotype").is_none());
        assert!(receipt.get("query_diplotype").is_none());
    }
    table["gene"] = json!("SYNTHETIC");
    for (gene, mode, should_succeed) in [
        ("SYNTHETIC", &["--diplotype", "*1/*1"][..], true),
        ("OTHER", &["--replay"][..], false),
        (
            "SYNTHETIC",
            &["--replay", "--diplotype", "*1/*1"][..],
            false,
        ),
        ("SYNTHETIC", &[][..], false),
    ] {
        let success = call(gene, mode, &table).status.success();
        assert_eq!(success, should_succeed, "gene={gene}, mode={:?}", mode);
    }
    for gene in ["", "lowercase", "2BAD", "A-B", "ABCDEFGHIJKLMNOPQRSTU"] {
        table["gene"] = json!(gene);
        assert!(!call(gene, &["--replay"], &table).status.success());
    }
    table["gene"] = json!("SYNTHETIC");
    table["diplotypes"][0]["diplotype"] = json!("other/literal");
    assert!(!call("SYNTHETIC", &["--replay"], &table).status.success());
    fs::remove_dir_all(root).unwrap();
}

#[test]
fn corpus_replay_aggregates_across_genes_and_holds_non_simple_tables() {
    let root = std::env::temp_dir().join(format!(
        "pgx-corpus-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();

    let cyp3a5 = fixture();
    let cyp3a5_bytes = serde_json::to_vec(&cyp3a5).unwrap();
    let cyp3a5_digest = hash(&cyp3a5_bytes);
    fs::write(root.join("CYP3A5.json"), &cyp3a5_bytes).unwrap();

    let nudt15 = json!({
        "gene": "NUDT15",
        "version": "invented-test-v1",
        "diplotypes": [
            {"diplotype":"*1/*1","diplotypekey":{"*1":2},"phenotype":"Normal"},
            {"diplotype":"*1/*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"Intermediate"},
            {"diplotype":"*3/*3","diplotypekey":{"*3":2},"phenotype":"Poor"}
        ]
    });
    let nudt15_bytes = serde_json::to_vec(&nudt15).unwrap();
    let nudt15_digest = hash(&nudt15_bytes);
    fs::write(root.join("NUDT15.json"), &nudt15_bytes).unwrap();

    let tpmt = json!({
        "gene": "TPMT",
        "version": "invented-test-v1",
        "diplotypes": [
            {"diplotype":"*1/*1","diplotypekey":{"*1":2},"phenotype":"Normal"},
            {"diplotype":"*1/*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"Intermediate"},
            {"diplotype":"*3/*3","diplotypekey":{"*3":2},"phenotype":"Poor"},
            {"diplotype":"*1/*2","diplotypekey":{"*1":1,"*2":1},"phenotype":"Other"}
        ]
    });
    let tpmt_bytes = serde_json::to_vec(&tpmt).unwrap();
    let tpmt_digest = hash(&tpmt_bytes);
    fs::write(root.join("TPMT.json"), &tpmt_bytes).unwrap();

    let dpyd = fixture_no_simple();
    let dpyd_bytes = serde_json::to_vec(&dpyd).unwrap();
    let dpyd_digest = hash(&dpyd_bytes);
    fs::write(root.join("DPYD.json"), &dpyd_bytes).unwrap();

    let manifest = json!({
        "schema_version": 1,
        "entries": [
            {"gene": "CYP3A5", "version": "invented-test-v1", "reference_path": root.join("CYP3A5.json").to_string_lossy().to_string(), "expected_sha256": cyp3a5_digest},
            {"gene": "NUDT15", "version": "invented-test-v1", "reference_path": root.join("NUDT15.json").to_string_lossy().to_string(), "expected_sha256": nudt15_digest},
            {"gene": "TPMT", "version": "invented-test-v1", "reference_path": root.join("TPMT.json").to_string_lossy().to_string(), "expected_sha256": tpmt_digest},
            {"gene": "DPYD", "version": "invented-test-v1", "reference_path": root.join("DPYD.json").to_string_lossy().to_string(), "expected_sha256": dpyd_digest}
        ]
    });
    let manifest_path = root.join("manifest.json");
    fs::write(&manifest_path, serde_json::to_vec(&manifest).unwrap()).unwrap();

    let output = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
        .arg("--corpus-replay")
        .arg(&manifest_path)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "stdout: {}",
        String::from_utf8_lossy(&output.stdout)
    );
    let report: Value = serde_json::from_slice(&output.stdout).unwrap();

    assert_eq!(report["schema_version"], 1);
    assert_eq!(report["status"], "corpus_replay_observed");
    assert_eq!(report["total_genes"], 4);
    assert_eq!(report["tables_with_simple_rows"], 3);
    assert_eq!(report["tables_without_simple_rows_held"], 1);
    assert_eq!(report["total_reference_rows"], 11);
    assert_eq!(report["total_simple_rows"], 9);
    assert_eq!(report["total_expected_lookups"], 18);
    assert_eq!(report["total_matching_lookups"], 18);
    assert_eq!(report["total_mismatches"], 0);
    assert_eq!(report["analysis_admitted"], false);
    assert_eq!(report["source_claims_verified"], false);

    let per_gene = report["per_gene"].as_array().unwrap();
    assert_eq!(per_gene.len(), 4);

    let cyp3a5_result = per_gene.iter().find(|g| g["gene"] == "CYP3A5").unwrap();
    assert_eq!(cyp3a5_result["simple_rows"], 2);
    assert_eq!(cyp3a5_result["expected_lookups"], 4);
    assert_eq!(cyp3a5_result["matching_lookups"], 4);
    assert_eq!(cyp3a5_result["mismatches"], 0);
    assert_eq!(cyp3a5_result["status"], "replay_observed");

    let nudt15_result = per_gene.iter().find(|g| g["gene"] == "NUDT15").unwrap();
    assert_eq!(nudt15_result["simple_rows"], 3);
    assert_eq!(nudt15_result["expected_lookups"], 6);
    assert_eq!(nudt15_result["matching_lookups"], 6);
    assert_eq!(nudt15_result["mismatches"], 0);
    assert_eq!(nudt15_result["status"], "replay_observed");

    let tpmt_result = per_gene.iter().find(|g| g["gene"] == "TPMT").unwrap();
    assert_eq!(tpmt_result["simple_rows"], 4);
    assert_eq!(tpmt_result["expected_lookups"], 8);
    assert_eq!(tpmt_result["matching_lookups"], 8);
    assert_eq!(tpmt_result["mismatches"], 0);
    assert_eq!(tpmt_result["status"], "replay_observed");

    let dpyd_result = per_gene.iter().find(|g| g["gene"] == "DPYD").unwrap();
    assert_eq!(dpyd_result["simple_rows"], 0);
    assert_eq!(dpyd_result["expected_lookups"], 0);
    assert_eq!(dpyd_result["matching_lookups"], 0);
    assert_eq!(dpyd_result["mismatches"], 0);
    assert_eq!(dpyd_result["status"], "no_simple_rows_held");

    fs::remove_dir_all(root).unwrap();
}

#[test]
fn corpus_replay_rejects_invalid_manifest_and_mismatched_hashes() {
    let root = std::env::temp_dir().join(format!(
        "pgx-corpus-bad-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root).unwrap();

    let cyp3a5 = fixture();
    let cyp3a5_bytes = serde_json::to_vec(&cyp3a5).unwrap();
    let cyp3a5_digest = hash(&cyp3a5_bytes);
    fs::write(root.join("CYP3A5.json"), &cyp3a5_bytes).unwrap();

    let bad_manifest = json!({
        "schema_version": 2,
        "entries": [
            {"gene": "CYP3A5", "version": "invented-test-v1", "reference_path": root.join("CYP3A5.json").to_string_lossy().to_string(), "expected_sha256": cyp3a5_digest}
        ]
    });
    let manifest_path = root.join("bad_manifest.json");
    fs::write(&manifest_path, serde_json::to_vec(&bad_manifest).unwrap()).unwrap();

    let output = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
        .arg("--corpus-replay")
        .arg(&manifest_path)
        .output()
        .unwrap();
    assert!(!output.status.success());

    let wrong_hash_manifest = json!({
        "schema_version": 1,
        "entries": [
            {"gene": "CYP3A5", "version": "invented-test-v1", "reference_path": root.join("CYP3A5.json").to_string_lossy().to_string(), "expected_sha256": "0".repeat(64)}
        ]
    });
    let manifest_path2 = root.join("wrong_hash_manifest.json");
    fs::write(
        &manifest_path2,
        serde_json::to_vec(&wrong_hash_manifest).unwrap(),
    )
    .unwrap();

    let output2 = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
        .arg("--corpus-replay")
        .arg(&manifest_path2)
        .output()
        .unwrap();
    assert!(!output2.status.success());

    let empty_manifest = json!({
        "schema_version": 1,
        "entries": []
    });
    let manifest_path3 = root.join("empty_manifest.json");
    fs::write(
        &manifest_path3,
        serde_json::to_vec(&empty_manifest).unwrap(),
    )
    .unwrap();

    let output3 = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
        .arg("--corpus-replay")
        .arg(&manifest_path3)
        .output()
        .unwrap();
    assert!(!output3.status.success());

    let duplicate_manifest = json!({
        "schema_version": 1,
        "entries": [
            {"gene": "CYP3A5", "version": "invented-test-v1", "reference_path": root.join("CYP3A5.json").to_string_lossy().to_string(), "expected_sha256": cyp3a5_digest},
            {"gene": "CYP3A5", "version": "invented-test-v1", "reference_path": root.join("CYP3A5.json").to_string_lossy().to_string(), "expected_sha256": cyp3a5_digest}
        ]
    });
    let manifest_path4 = root.join("duplicate_manifest.json");
    fs::write(
        &manifest_path4,
        serde_json::to_vec(&duplicate_manifest).unwrap(),
    )
    .unwrap();

    let output4 = Command::new(env!("CARGO_BIN_EXE_pgx-reference"))
        .arg("--corpus-replay")
        .arg(&manifest_path4)
        .output()
        .unwrap();
    assert!(!output4.status.success());
    assert!(
        String::from_utf8_lossy(&output4.stderr).contains("duplicate manifest gene entry"),
        "stderr: {}",
        String::from_utf8_lossy(&output4.stderr)
    );

    fs::remove_dir_all(root).unwrap();
}
