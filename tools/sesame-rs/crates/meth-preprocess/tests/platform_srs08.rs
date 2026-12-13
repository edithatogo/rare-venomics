//! Known-answer and fail-closed tests for SRS-08 EPIC / EPICv2 platform
//! identifiers, prefix parsing, and replicate collapse.

use meth_io::ProbeChannel;
use meth_preprocess::{
    ArrayPlatform, CollapseAuditSummary, PreprocessError, ReplicateCollapseRule,
    collapse_replicates, parse_epicv2_prefix,
};
use meth_types::ContractError;

#[test]
fn array_platform_metadata_matches_expected_names() {
    assert_eq!(ArrayPlatform::Hm450.as_str(), "HM450");
    assert_eq!(ArrayPlatform::Epic.as_str(), "EPIC");
    assert_eq!(ArrayPlatform::EpicV2.as_str(), "EPICv2");
    assert!(!ArrayPlatform::Hm450.has_replicate_probes());
    assert!(!ArrayPlatform::Epic.has_replicate_probes());
    assert!(ArrayPlatform::EpicV2.has_replicate_probes());
}

#[test]
fn parse_epicv2_prefix_separates_replicate_suffixes_and_preserves_non_tags() {
    assert_eq!(
        parse_epicv2_prefix("cg00000029_TC21"),
        ("cg00000029", Some("TC21"))
    );
    assert_eq!(
        parse_epicv2_prefix("cg00000029_BC11"),
        ("cg00000029", Some("BC11"))
    );
    assert_eq!(
        parse_epicv2_prefix("ch.1.1234_TO12"),
        ("ch.1.1234", Some("TO12"))
    );
    assert_eq!(
        parse_epicv2_prefix("rs10033147_BO21"),
        ("rs10033147", Some("BO21"))
    );
    assert_eq!(
        parse_epicv2_prefix("nv_0001_TC11"),
        ("nv_0001", Some("TC11"))
    );
    assert_eq!(parse_epicv2_prefix("cg00000029"), ("cg00000029", None));
    assert_eq!(parse_epicv2_prefix("cg_g_high"), ("cg_g_high", None));
    assert_eq!(parse_epicv2_prefix("cg00000029_"), ("cg00000029_", None));
    assert_eq!(parse_epicv2_prefix("_TC21"), ("_TC21", None));
    assert_eq!(
        parse_epicv2_prefix("cg00000029_TC"),
        ("cg00000029_TC", None)
    );
}

#[test]
fn collapse_replicates_first_source_and_mean_observed_preserve_order_and_nan() {
    let probe_ids = vec![
        "cg00000109_TC21".to_string(),
        "cg00000029_BC11".to_string(),
        "cg00000109_BC11".to_string(),
        "cg00000200_TC11".to_string(),
        "cg00000200_BO21".to_string(),
        "cg00000029_TC21".to_string(),
        "cg00000300".to_string(),
    ];
    let channels = vec![
        ProbeChannel::TypeII,
        ProbeChannel::Green,
        ProbeChannel::TypeII,
        ProbeChannel::Red,
        ProbeChannel::Red,
        ProbeChannel::Red, // conflicts with Green on cg00000029_BC11
        ProbeChannel::Green,
    ];
    let values = vec![f64::NAN, 0.20, 0.65, f64::NAN, f64::INFINITY, 0.40, 0.90];

    let (loci_first, vals_first, summary_first) = collapse_replicates(
        &probe_ids,
        &channels,
        &values,
        ReplicateCollapseRule::FirstSource,
    )
    .unwrap();

    assert_eq!(
        loci_first,
        vec!["cg00000109", "cg00000029", "cg00000200", "cg00000300"]
    );
    assert!((vals_first[0] - 0.65).abs() < 1e-12);
    assert!((vals_first[1] - 0.20).abs() < 1e-12);
    assert!(vals_first[2].is_nan());
    assert!((vals_first[3] - 0.90).abs() < 1e-12);
    assert_eq!(
        summary_first,
        CollapseAuditSummary {
            input_probes: 7,
            canonical_loci: 4,
            duplicate_groups: 3,
            unmeasured_loci: 1,
            conflicting_channel_groups: 1,
        }
    );

    let (loci_mean, vals_mean, summary_mean) = collapse_replicates(
        &probe_ids,
        &channels,
        &values,
        ReplicateCollapseRule::MeanObserved,
    )
    .unwrap();

    assert_eq!(loci_mean, loci_first);
    assert!((vals_mean[0] - 0.65).abs() < 1e-12);
    assert!((vals_mean[1] - 0.30).abs() < 1e-12);
    assert!(vals_mean[2].is_nan());
    assert!((vals_mean[3] - 0.90).abs() < 1e-12);
    assert_eq!(summary_mean, summary_first);
}

#[test]
fn collapse_replicates_handles_empty_input() {
    let (loci, vals, summary) =
        collapse_replicates(&[], &[], &[], ReplicateCollapseRule::MeanObserved).unwrap();
    assert!(loci.is_empty());
    assert!(vals.is_empty());
    assert_eq!(
        summary,
        CollapseAuditSummary {
            input_probes: 0,
            canonical_loci: 0,
            duplicate_groups: 0,
            unmeasured_loci: 0,
            conflicting_channel_groups: 0,
        }
    );
}

#[test]
fn collapse_replicates_fails_closed_on_mismatched_lengths_and_blank_ids() {
    let ids = vec!["cg00000029_TC21".to_string(), "cg00000029_BC11".to_string()];
    let channels = vec![ProbeChannel::TypeII];
    let values = vec![0.1, 0.2];
    assert_eq!(
        collapse_replicates(&ids, &channels, &values, ReplicateCollapseRule::FirstSource),
        Err(PreprocessError::MaskLengthMismatch {
            expected: 2,
            actual: 1,
        })
    );

    let channels_ok = vec![ProbeChannel::TypeII, ProbeChannel::TypeII];
    let values_short = vec![0.1];
    assert_eq!(
        collapse_replicates(
            &ids,
            &channels_ok,
            &values_short,
            ReplicateCollapseRule::MeanObserved
        ),
        Err(PreprocessError::MaskLengthMismatch {
            expected: 2,
            actual: 1,
        })
    );

    let blank_ids = vec!["cg00000029_TC21".to_string(), "   ".to_string()];
    assert_eq!(
        collapse_replicates(
            &blank_ids,
            &channels_ok,
            &values,
            ReplicateCollapseRule::MeanObserved
        ),
        Err(PreprocessError::BlankProbeId)
    );
}

#[test]
fn collapse_replicates_rejects_blank_loci_after_suffix_removal() {
    for rule in [
        ReplicateCollapseRule::FirstSource,
        ReplicateCollapseRule::MeanObserved,
    ] {
        for id in ["   _TC21", "\t\u{2003}_BO1"] {
            assert_eq!(
                collapse_replicates(
                    &["cg00000029_BC11".into(), id.into()],
                    &[ProbeChannel::TypeII; 2],
                    &[0.2, f64::NAN],
                    rule,
                ),
                Err(PreprocessError::BlankProbeId)
            );
        }
    }
}

#[test]
fn collapse_replicates_rejects_duplicate_full_ids_for_both_rules() {
    let ids = vec![
        "cg00000029_TC21".to_string(),
        "cg00000029_TC21".to_string(),
        "cg00000029_TC22".to_string(),
    ];
    let channels = vec![ProbeChannel::TypeII; 3];
    let values = vec![0.2, 0.2, 0.8];
    for rule in [
        ReplicateCollapseRule::FirstSource,
        ReplicateCollapseRule::MeanObserved,
    ] {
        assert_eq!(
            collapse_replicates(&ids, &channels, &values, rule),
            Err(PreprocessError::Contract(ContractError::DuplicateId))
        );
    }

    let distinct_ids = vec![ids[0].clone(), ids[2].clone()];
    let (_, means, summary) = collapse_replicates(
        &distinct_ids,
        &channels[..2],
        &[0.2, 0.8],
        ReplicateCollapseRule::MeanObserved,
    )
    .unwrap();
    assert_eq!(means, vec![0.5]);
    assert_eq!(summary.input_probes, 2);
    assert_eq!(summary.duplicate_groups, 1);
}

#[test]
fn collapse_replicates_rejects_overflow_without_changing_first_source() {
    let ids: Vec<String> = (1..=4)
        .map(|index| format!("cg00000029_TC2{index}"))
        .collect();
    let channels = [ProbeChannel::TypeII; 4];
    for values in [
        vec![f64::MAX, f64::MAX],
        vec![-f64::MAX, -f64::MAX],
        vec![f64::MAX, f64::MAX, -f64::MAX, -f64::MAX],
    ] {
        let n = values.len();
        assert_eq!(
            collapse_replicates(
                &ids[..n],
                &channels[..n],
                &values,
                ReplicateCollapseRule::MeanObserved,
            ),
            Err(PreprocessError::ReplicateSumOverflow)
        );
        let (_, first, _) = collapse_replicates(
            &ids[..n],
            &channels[..n],
            &values,
            ReplicateCollapseRule::FirstSource,
        )
        .unwrap();
        assert_eq!(first, vec![values[0]]);
    }
}
