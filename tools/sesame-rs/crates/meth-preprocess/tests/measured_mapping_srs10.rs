//! Explicit mapping/collapse answers; these fixtures make no genomic claims.

use meth_preprocess::ReplicateCollapseRule;
use meth_preprocess::mapping::{
    FirstSourceRowIncludingMissing, MappedValues, MappingDisposition, MappingError, MappingPlan,
    ProbeMappingRow, common_locus_pairs,
};
use meth_types::{
    AxesRef, CellFlags, ContractError, DenseRef, MethylationScale, ObservedValuesRef, ValueOrigin,
};

fn ids(values: &[&str]) -> Vec<String> {
    values.iter().map(|value| (*value).to_owned()).collect()
}

fn observed<'a>(
    features: &'a [String],
    assays: &'a [String],
    values: &'a [f64],
    flags: &'a [CellFlags],
    scale: MethylationScale,
) -> ObservedValuesRef<'a> {
    let axes = AxesRef::try_new(features, assays).unwrap();
    ObservedValuesRef::try_new(
        DenseRef::try_new(values, axes).unwrap(),
        DenseRef::try_new(flags, axes).unwrap(),
        scale,
        ValueOrigin::Normalized,
    )
    .unwrap()
}

#[test]
fn full_id_many_to_one_projection_has_explicit_collapse_and_complete_lineage() {
    let source_ids = ids(&[
        "cg_full_TC11",
        "cg_full_BC21",
        "different_name",
        "unmapped_source",
    ]);
    // Target order is deliberately different from first-seen source order.
    let target_ids = ids(&["target_b", "target_a", "absent_target"]);
    let assays = ids(&["sample_two", "sample_one"]);
    let map_a = ids(&["target_a"]);
    let map_b = ids(&["target_b"]);
    let rows = [
        ProbeMappingRow {
            source_id: &source_ids[0],
            targets: &map_a,
            disposition: MappingDisposition::Matched,
        },
        ProbeMappingRow {
            source_id: &source_ids[1],
            targets: &map_a,
            disposition: MappingDisposition::Matched,
        },
        ProbeMappingRow {
            source_id: &source_ids[2],
            targets: &map_b,
            disposition: MappingDisposition::Matched,
        },
        ProbeMappingRow {
            source_id: &source_ids[3],
            targets: &[],
            disposition: MappingDisposition::Unmapped,
        },
    ];
    let values = [2.0, 4.0, -3.0, 100.0, f64::NAN, 6.0, 1.0, 200.0];
    let normalized = CellFlags::MEASURED.union(CellFlags::DERIVED_NORMALIZATION);
    let flags = [
        normalized,
        normalized,
        CellFlags::MEASURED,
        CellFlags::MEASURED,
        CellFlags::SIGNAL_MISSING,
        normalized,
        CellFlags::MEASURED,
        CellFlags::MEASURED,
    ];
    let view = observed(
        &source_ids,
        &assays,
        &values,
        &flags,
        MethylationScale::Log2MethylationOdds,
    );
    let plan = MappingPlan::try_new(&source_ids, &target_ids, &rows).unwrap();
    let mean = plan
        .apply(&view, ReplicateCollapseRule::MeanObserved)
        .unwrap();
    // Columns: [-3, (2+4)/2, NA] and [1, 6, NA].
    assert_eq!(&mean.values[..2], &[-3.0, 3.0]);
    assert_eq!(&mean.values[3..5], &[1.0, 6.0]);
    assert!(mean.values[2].is_nan());
    assert!(mean.values[5].is_nan());
    assert_eq!(mean.contributing_counts, [1, 2, 0, 1, 1, 0]);
    assert_eq!(mean.source_ids, source_ids);
    assert_eq!(mean.target_ids, target_ids);
    assert_eq!(mean.assay_ids, assays);
    assert_eq!(mean.target_sources, [vec![2], vec![0, 1], vec![]]);
    assert_eq!(mean.dispositions[3], MappingDisposition::Unmapped);
    assert_eq!(mean.rule, ReplicateCollapseRule::MeanObserved);
    assert_eq!(mean.origin, ValueOrigin::Normalized);
    assert_eq!(mean.scale, MethylationScale::Log2MethylationOdds);
    assert_eq!(mean.flags[2], CellFlags::PROBE_ABSENT);
    assert_eq!(mean.flags[4], normalized);
    assert_eq!(
        mean.source_status_union[4],
        normalized.union(CellFlags::SIGNAL_MISSING)
    );
    assert!(mean.source_status_union[2].is_empty());
    let mapped_view = mean.observed_view().unwrap();
    assert_eq!(mapped_view.analysis_value(1, 0), Some(3.0));
    assert_eq!(mapped_view.analysis_value(1, 1), Some(6.0));
    let first = plan
        .apply(&view, ReplicateCollapseRule::FirstSource)
        .unwrap();
    assert_eq!(&first.values[..2], &[-3.0, 2.0]);
    assert_eq!(first.values[4], 6.0);
    assert_eq!(first.contributing_counts, [1, 1, 0, 1, 1, 0]);
    assert_eq!(values[3], 100.0); // A lost mapping is not moved into another locus.
    assert_eq!(view.values().as_slice().as_ptr(), values.as_ptr());
}

#[test]
fn first_source_row_preserves_missing_first_cells_and_complete_lineage() {
    let sources = ids(&["z_full_TC21", "a_full_TC22"]);
    let targets = ids(&["absent", "locus"]);
    let assays = ids(&[
        "missing_first",
        "missing_later",
        "failed_first",
        "both_missing",
        "both_observed",
    ]);
    let rows = sources
        .iter()
        .map(|id| ProbeMappingRow {
            source_id: id,
            targets: &targets[1..],
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let values = [
        f64::NAN,
        0.5,
        0.125,
        f64::NAN,
        0.25,
        0.75,
        f64::NAN,
        f64::NAN,
        0.25,
        0.75,
    ];
    let flags = [
        CellFlags::SIGNAL_MISSING,
        CellFlags::MEASURED,
        CellFlags::MEASURED,
        CellFlags::SIGNAL_MISSING,
        CellFlags::MEASURED.union(CellFlags::FAILED_MEASUREMENT),
        CellFlags::MEASURED,
        CellFlags::FAILED_MEASUREMENT,
        CellFlags::PROBE_ABSENT,
        CellFlags::MEASURED,
        CellFlags::MEASURED,
    ];
    let view = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
    let plan = MappingPlan::try_new(&sources, &targets, &rows).unwrap();
    let mapped = plan
        .apply_first_source_row_including_missing(&view)
        .unwrap();
    // Hand answers by assay: NA, 1/8, NA (failed), NA, 1/4.
    for column in 0..assays.len() {
        assert!(mapped.values[2 * column].is_nan());
        assert_eq!(mapped.flags[2 * column], CellFlags::PROBE_ABSENT);
        assert!(mapped.source_status_union[2 * column].is_empty());
    }
    for index in [1, 5, 7] {
        assert!(mapped.values[index].is_nan());
        assert!(mapped.flags[index].contains(CellFlags::SIGNAL_MISSING));
    }
    assert_eq!(mapped.values[3], 0.125);
    assert_eq!(mapped.values[9], 0.25);
    assert_eq!(mapped.flags[3], CellFlags::MEASURED);
    assert_eq!(mapped.contributing_counts, [0, 0, 0, 1, 0, 0, 0, 0, 0, 1]);
    assert_eq!(mapped.source_ids, sources);
    assert_eq!(mapped.target_ids, targets);
    assert_eq!(mapped.assay_ids, assays);
    assert_eq!(mapped.target_sources, [vec![], vec![0, 1]]);
    assert_eq!(mapped.rule, FirstSourceRowIncludingMissing);
    assert_eq!(mapped.origin, ValueOrigin::Normalized);
    assert_eq!(mapped.scale, MethylationScale::Beta);
    assert_eq!(
        mapped.source_status_union[1],
        CellFlags::SIGNAL_MISSING.union(CellFlags::MEASURED)
    );
    assert_eq!(
        mapped.source_status_union[5],
        CellFlags::MEASURED.union(CellFlags::FAILED_MEASUREMENT)
    );
    assert_eq!(
        mapped.source_status_union[7],
        CellFlags::FAILED_MEASUREMENT.union(CellFlags::PROBE_ABSENT)
    );
    mapped.observed_view().unwrap();
    // Existing result type and first-finite behavior remain unchanged.
    let first_finite: MappedValues = plan
        .apply(&view, ReplicateCollapseRule::FirstSource)
        .unwrap();
    assert_eq!(first_finite.values[1], 0.5);
    assert_eq!(first_finite.values[5], 0.75);
    assert_eq!(first_finite.values[9], 0.25);
    assert_eq!(first_finite.rule, ReplicateCollapseRule::FirstSource);
    let mean = plan
        .apply(&view, ReplicateCollapseRule::MeanObserved)
        .unwrap();
    assert_eq!(mean.values[1], 0.5);
    assert_eq!(mean.values[5], 0.75);
    assert_eq!(mean.values[9], 0.5);
    assert!(view.values().as_slice()[0].is_nan());
    assert_eq!(view.values().as_slice()[4], 0.25);
}

#[test]
fn first_source_row_uses_declared_source_order_not_sorted_identity() {
    let targets = ids(&["locus"]);
    let assays = ids(&["sample"]);
    for (sources, values, flags, expected) in [
        (
            ids(&["z_full_TC21", "a_full_TC22"]),
            [f64::NAN, 0.5],
            [CellFlags::SIGNAL_MISSING, CellFlags::MEASURED],
            None,
        ),
        (
            ids(&["a_full_TC22", "z_full_TC21"]),
            [0.5, f64::NAN],
            [CellFlags::MEASURED, CellFlags::SIGNAL_MISSING],
            Some(0.5),
        ),
    ] {
        let rows = sources
            .iter()
            .map(|id| ProbeMappingRow {
                source_id: id,
                targets: &targets,
                disposition: MappingDisposition::Matched,
            })
            .collect::<Vec<_>>();
        let view = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
        let mapped = MappingPlan::try_new(&sources, &targets, &rows)
            .unwrap()
            .apply_first_source_row_including_missing(&view)
            .unwrap();
        if let Some(value) = expected {
            assert_eq!(mapped.values, [value]);
            assert_eq!(mapped.contributing_counts, [1]);
        } else {
            assert!(mapped.values[0].is_nan());
            assert_eq!(mapped.contributing_counts, [0]);
        }
        assert_eq!(mapped.source_ids, sources);
        assert_eq!(mapped.target_sources, [vec![0, 1]]);
        mapped.observed_view().unwrap();
    }
}

#[test]
fn first_source_row_does_not_hide_a_later_mapping_conflict() {
    let sources = ids(&["matched_first", "conflicting_later"]);
    let targets = ids(&["locus", "other_locus"]);
    let assays = ids(&["sample"]);
    let values = [0.25, 0.75];
    let flags = [CellFlags::MEASURED; 2];
    let view = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
    for disposition in [
        MappingDisposition::Ambiguous,
        MappingDisposition::CoordinateConflict,
        MappingDisposition::StrandConflict,
        MappingDisposition::ChannelConflict,
    ] {
        let candidates = if disposition == MappingDisposition::Ambiguous {
            &targets[..]
        } else {
            &targets[..1]
        };
        let rows = [
            ProbeMappingRow {
                source_id: &sources[0],
                targets: &targets[..1],
                disposition: MappingDisposition::Matched,
            },
            ProbeMappingRow {
                source_id: &sources[1],
                targets: candidates,
                disposition,
            },
        ];
        let mapped = MappingPlan::try_new(&sources, &targets, &rows)
            .unwrap()
            .apply_first_source_row_including_missing(&view)
            .unwrap();
        assert!(mapped.values.iter().all(|value| value.is_nan()));
        assert_eq!(mapped.contributing_counts, [0, 0]);
        assert_eq!(mapped.target_sources[0], [0, 1]);
        assert_eq!(mapped.dispositions[1], disposition);
        for index in 0..candidates.len() {
            assert!(mapped.flags[index].contains(CellFlags::MAPPING_AMBIGUOUS));
            assert_eq!(mapped.source_status_union[index], CellFlags::MEASURED);
        }
        mapped.observed_view().unwrap();
    }
}

#[test]
fn beta_values_are_projected_on_beta_scale_without_a_logit_conversion() {
    let sources = ids(&["one", "two"]);
    let targets = ids(&["locus"]);
    let assays = ids(&["sample"]);
    let rows = sources
        .iter()
        .map(|id| ProbeMappingRow {
            source_id: id,
            targets: &targets,
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let values = [0.0, 1.0];
    let flags = [CellFlags::MEASURED; 2];
    let view = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
    let mapped = MappingPlan::try_new(&sources, &targets, &rows)
        .unwrap()
        .apply(&view, ReplicateCollapseRule::MeanObserved)
        .unwrap();
    assert_eq!(mapped.values, [0.5]);
    assert_eq!(
        mapped.observed_view().unwrap().scale(),
        MethylationScale::Beta
    );
}

#[test]
fn explicit_mapping_conflicts_hold_every_candidate_target() {
    let sources = ids(&["full_source_id"]);
    let targets = ids(&["locus_a", "locus_b"]);
    let assays = ids(&["sample"]);
    let values = [0.25];
    let flags = [CellFlags::MEASURED];
    let view = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
    for disposition in [
        MappingDisposition::Ambiguous,
        MappingDisposition::CoordinateConflict,
        MappingDisposition::StrandConflict,
        MappingDisposition::ChannelConflict,
    ] {
        let candidates = if disposition == MappingDisposition::Ambiguous {
            &targets[..]
        } else {
            &targets[..1]
        };
        let rows = [ProbeMappingRow {
            source_id: &sources[0],
            targets: candidates,
            disposition,
        }];
        let mapped = MappingPlan::try_new(&sources, &targets, &rows)
            .unwrap()
            .apply(&view, ReplicateCollapseRule::FirstSource)
            .unwrap();
        assert!(mapped.values.iter().all(|value| value.is_nan()));
        assert_eq!(mapped.dispositions, [disposition]);
        for index in 0..candidates.len() {
            assert_eq!(
                mapped.flags[index],
                CellFlags::MEASURED.union(CellFlags::MAPPING_AMBIGUOUS)
            );
            assert_eq!(mapped.source_status_union[index], CellFlags::MEASURED);
            assert_eq!(mapped.contributing_counts[index], 0);
        }
        mapped.observed_view().unwrap();
    }
}

#[test]
fn protected_replicate_statuses_cannot_be_rescued_by_another_measurement() {
    let sources = ids(&["replicate_a", "replicate_b"]);
    let targets = ids(&["locus"]);
    let assays = ids(&["sample"]);
    let rows = sources
        .iter()
        .map(|id| ProbeMappingRow {
            source_id: id,
            targets: &targets,
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let plan = MappingPlan::try_new(&sources, &targets, &rows).unwrap();
    let values = [2.0, 4.0];
    for protected in [
        CellFlags::QC_HELD,
        CellFlags::MAPPING_AMBIGUOUS,
        CellFlags::SUSPECTED_STRUCTURAL_LOSS,
    ] {
        let flags = [CellFlags::MEASURED.union(protected), CellFlags::MEASURED];
        let view = observed(
            &sources,
            &assays,
            &values,
            &flags,
            MethylationScale::Log2MethylationOdds,
        );
        for rule in [
            ReplicateCollapseRule::FirstSource,
            ReplicateCollapseRule::MeanObserved,
        ] {
            let mapped = plan.apply(&view, rule).unwrap();
            assert!(mapped.values[0].is_nan());
            assert_eq!(mapped.flags[0], flags[0]);
            assert_eq!(mapped.source_status_union[0], flags[0]);
            assert_eq!(mapped.contributing_counts, [0]);
            mapped.observed_view().unwrap();
        }
        // A protected hold on either row survives first-row selection, even
        // when the held row would not contribute the selected numeric value.
        for flags in [flags, [flags[1], flags[0]]] {
            let view = observed(
                &sources,
                &assays,
                &values,
                &flags,
                MethylationScale::Log2MethylationOdds,
            );
            let mapped = plan
                .apply_first_source_row_including_missing(&view)
                .unwrap();
            assert!(mapped.values[0].is_nan());
            assert_eq!(mapped.flags[0], CellFlags::MEASURED.union(protected));
            assert_eq!(mapped.source_status_union[0], mapped.flags[0]);
            assert_eq!(mapped.contributing_counts, [0]);
            mapped.observed_view().unwrap();
        }
    }
}

#[test]
fn fully_unmeasured_locus_keeps_distinct_missing_reasons_and_no_value() {
    let sources = ids(&["failed", "absent"]);
    let targets = ids(&["locus"]);
    let assays = ids(&["sample"]);
    let rows = sources
        .iter()
        .map(|id| ProbeMappingRow {
            source_id: id,
            targets: &targets,
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let values = [f64::NAN; 2];
    let flags = [CellFlags::FAILED_MEASUREMENT, CellFlags::PROBE_ABSENT];
    let mapped = MappingPlan::try_new(&sources, &targets, &rows)
        .unwrap()
        .apply(
            &observed(&sources, &assays, &values, &flags, MethylationScale::Beta),
            ReplicateCollapseRule::MeanObserved,
        )
        .unwrap();
    assert!(mapped.values[0].is_nan());
    assert_eq!(
        mapped.source_status_union[0],
        CellFlags::FAILED_MEASUREMENT.union(CellFlags::PROBE_ABSENT)
    );
    assert_eq!(
        mapped.flags[0],
        mapped.source_status_union[0].union(CellFlags::SIGNAL_MISSING)
    );
    assert_eq!(mapped.contributing_counts, [0]);
    mapped.observed_view().unwrap();
}

#[test]
fn mapping_records_reject_unknown_ambiguous_or_reordered_identity() {
    let sources = ids(&["source"]);
    let targets = ids(&["target", "other_target"]);
    let reject = |name: &str, candidates: &[String], disposition| {
        MappingPlan::try_new(
            &sources,
            &targets,
            &[ProbeMappingRow {
                source_id: name,
                targets: candidates,
                disposition,
            }],
        )
        .unwrap_err()
    };
    assert_eq!(
        reject("other_source", &targets[..1], MappingDisposition::Matched),
        MappingError::SourceOrder
    );
    assert_eq!(
        MappingPlan::try_new(&sources, &targets, &[]).unwrap_err(),
        MappingError::SourceOrder
    );
    for (candidates, disposition) in [
        (&targets[..0], MappingDisposition::Matched),
        (&targets[..], MappingDisposition::Matched),
        (&targets[..1], MappingDisposition::Unmapped),
        (&targets[..1], MappingDisposition::Ambiguous),
        (&targets[..0], MappingDisposition::CoordinateConflict),
    ] {
        assert_eq!(
            reject("source", candidates, disposition),
            MappingError::InvalidTargets
        );
    }
    assert_eq!(
        reject("source", &ids(&["unknown"]), MappingDisposition::Matched),
        MappingError::UnknownTarget
    );
    assert_eq!(
        reject(
            "source",
            &ids(&["target", "target"]),
            MappingDisposition::Ambiguous
        ),
        MappingError::DuplicateTarget
    );
    assert_eq!(
        MappingPlan::try_new(&[], &targets, &[]).unwrap_err(),
        MappingError::Contract(ContractError::EmptyAxis)
    );
    assert_eq!(
        MappingPlan::try_new(&ids(&[" "]), &targets, &[]).unwrap_err(),
        MappingError::Contract(ContractError::BlankId)
    );
    assert_eq!(
        MappingPlan::try_new(&ids(&["source", "source"]), &targets, &[]).unwrap_err(),
        MappingError::Contract(ContractError::DuplicateId)
    );
    assert_eq!(
        MappingPlan::try_new(&sources, &ids(&["target", "target"]), &[]).unwrap_err(),
        MappingError::Contract(ContractError::DuplicateId)
    );
}

#[test]
fn exact_source_axis_and_finite_arithmetic_are_required() {
    let sources = ids(&["first", "second"]);
    let reversed = ids(&["second", "first"]);
    let targets = ids(&["target"]);
    let assays = ids(&["sample"]);
    let rows = sources
        .iter()
        .map(|id| ProbeMappingRow {
            source_id: id,
            targets: &targets,
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let plan = MappingPlan::try_new(&sources, &targets, &rows).unwrap();
    let values = [f64::MAX; 2];
    let flags = [CellFlags::MEASURED; 2];
    let wrong = observed(
        &reversed,
        &assays,
        &values,
        &flags,
        MethylationScale::Log2MethylationOdds,
    );
    assert_eq!(
        plan.apply(&wrong, ReplicateCollapseRule::MeanObserved)
            .unwrap_err(),
        MappingError::SourceOrder
    );
    assert_eq!(
        plan.apply_first_source_row_including_missing(&wrong)
            .unwrap_err(),
        MappingError::SourceOrder
    );
    let right = observed(
        &sources,
        &assays,
        &values,
        &flags,
        MethylationScale::Log2MethylationOdds,
    );
    assert_eq!(
        plan.apply(&right, ReplicateCollapseRule::MeanObserved)
            .unwrap_err(),
        MappingError::NumericalRange
    );
    assert_eq!(
        plan.apply(&right, ReplicateCollapseRule::FirstSource)
            .unwrap()
            .values,
        [f64::MAX]
    );
    assert_eq!(
        plan.apply_first_source_row_including_missing(&right)
            .unwrap()
            .values,
        [f64::MAX]
    );
}

#[test]
fn common_locus_join_retains_held_membership_and_left_order_without_changing_scale() {
    let left_ids = ids(&["all_held", "left_only", "shared"]);
    let right_ids = ids(&["shared", "right_only", "all_held"]);
    let left_assays = ids(&["left_one", "left_two"]);
    let right_assays = ids(&["right"]);
    let left_values = [f64::NAN, 1.0, 2.0, f64::NAN, 3.0, 4.0];
    let left_flags = [
        CellFlags::PROBE_ABSENT,
        CellFlags::MEASURED,
        CellFlags::MEASURED,
        CellFlags::QC_HELD,
        CellFlags::MEASURED,
        CellFlags::MEASURED.union(CellFlags::QC_HELD),
    ];
    let right_values = [0.25, 0.5, 0.75];
    let right_flags = [
        CellFlags::MEASURED,
        CellFlags::MEASURED,
        CellFlags::MEASURED.union(CellFlags::QC_HELD),
    ];
    let left = observed(
        &left_ids,
        &left_assays,
        &left_values,
        &left_flags,
        MethylationScale::Log2MethylationOdds,
    );
    let right = observed(
        &right_ids,
        &right_assays,
        &right_values,
        &right_flags,
        MethylationScale::Log2MethylationOdds,
    );
    let joined = common_locus_pairs(&left, &right).unwrap();
    assert_eq!(joined.len(), 2);
    assert_eq!(
        (
            &joined[0].target_id,
            joined[0].left_index,
            joined[0].right_index
        ),
        (&"all_held".to_owned(), 0, 2)
    );
    assert_eq!(
        (
            joined[0].left_observed_assays,
            joined[0].right_observed_assays
        ),
        (0, 0)
    );
    assert_eq!(
        (
            &joined[1].target_id,
            joined[1].left_index,
            joined[1].right_index
        ),
        (&"shared".to_owned(), 2, 0)
    );
    assert_eq!(
        (
            joined[1].left_observed_assays,
            joined[1].right_observed_assays
        ),
        (1, 1)
    );
    let beta = observed(
        &right_ids,
        &right_assays,
        &right_values,
        &right_flags,
        MethylationScale::Beta,
    );
    assert_eq!(
        common_locus_pairs(&left, &beta).unwrap_err(),
        MappingError::ScaleMismatch
    );
}

#[test]
fn three_replicates_use_target_local_order_and_keep_late_holds() {
    fn check<Rule>(mapped: &MappedValues<Rule>, flags: [CellFlags; 4], expected: f64, n: usize) {
        let measured = CellFlags::MEASURED;
        let union = flags[1].union(flags[2]).union(flags[3]);
        let status = if union.intersects(CellFlags::QC_HELD) {
            union
        } else if n == 0 {
            union.union(CellFlags::SIGNAL_MISSING)
        } else {
            measured
        };
        assert_eq!(mapped.source_status_union, [union, measured], "{flags:?}");
        assert_eq!(mapped.contributing_counts, [n, 1], "{flags:?}");
        assert_eq!(mapped.flags, [status, measured], "{flags:?}");
        assert_eq!(mapped.values[1], 0.875);
        if n == 0 {
            assert!(mapped.values[0].is_nan(), "{flags:?}");
        } else {
            assert_eq!(mapped.values[0], expected / 16.0, "{flags:?}");
        }
        mapped.observed_view().unwrap();
    }

    let sources = ids(&["other", "z", "a", "m"]);
    let targets = ids(&["triple", "single"]);
    let assays = ids(&["sample"]);
    let rows = sources
        .iter()
        .enumerate()
        .map(|(i, source_id)| ProbeMappingRow {
            source_id,
            targets: if i == 0 { &targets[1..] } else { &targets[..1] },
            disposition: MappingDisposition::Matched,
        })
        .collect::<Vec<_>>();
    let plan = MappingPlan::try_new(&sources, &targets, &rows).unwrap();

    // Each bit marks a usable replicate (z = 1, a = 2, m = 4). The entries
    // below are in sixteenths. Every nonempty subset has an exact binary mean.
    let first = [0, 1, 4, 1, 10, 1, 4, 1];
    let means = [0.0, 1.0, 4.0, 2.5, 10.0, 5.5, 7.0, 5.0];
    let measured = CellFlags::MEASURED;
    let missing = CellFlags::SIGNAL_MISSING;
    let failed = measured.union(CellFlags::FAILED_MEASUREMENT);
    let held = measured.union(CellFlags::QC_HELD);
    let states = [measured, missing, failed, held];
    // A failed measurement can yield to a later value. A QC hold vetoes
    // the whole target, even if it comes after the selected replicate.
    for case in 0..64 {
        let flags = [
            measured,
            states[case % 4],
            states[case / 4 % 4],
            states[case / 16],
        ];
        let mut values = [0.875, 0.0625, 0.25, 0.625];
        for (value, flag) in values.iter_mut().zip(flags) {
            if flag == missing {
                *value = f64::NAN;
            }
        }
        let input = observed(&sources, &assays, &values, &flags, MethylationScale::Beta);
        let row = plan
            .apply_first_source_row_including_missing(&input)
            .unwrap();
        let finite = plan
            .apply(&input, ReplicateCollapseRule::FirstSource)
            .unwrap();
        let mean = plan
            .apply(&input, ReplicateCollapseRule::MeanObserved)
            .unwrap();
        let allowed = if flags.contains(&held) {
            0
        } else {
            usize::from(flags[1] == measured)
                + 2 * usize::from(flags[2] == measured)
                + 4 * usize::from(flags[3] == measured)
        };
        check(&row, flags, 1.0, allowed & 1);
        check(
            &finite,
            flags,
            f64::from(first[allowed]),
            usize::from(allowed != 0),
        );
        check(&mean, flags, means[allowed], allowed.count_ones() as usize);
    }
}
