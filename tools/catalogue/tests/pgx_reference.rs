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
