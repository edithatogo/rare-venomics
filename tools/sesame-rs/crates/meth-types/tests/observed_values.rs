//! Units, observed provenance, and missingness checks at the shared boundary.

use meth_types::{
    AxesRef, CellFlags, ContractError, DenseRef, MethylationScale, ObservationError,
    ObservedValuesRef, ValueOrigin,
};

fn ids(values: &[&str]) -> Vec<String> {
    values.iter().map(|value| (*value).to_owned()).collect()
}

#[test]
fn original_values_and_statuses_are_borrowed_while_analysis_holds_are_separate() {
    let features = ids(&["cg_two_TC11", "cg_one_BC21"]);
    let assays = ids(&["second", "first"]);
    let values = [-3.0, 1.5, f64::NAN, 0.0];
    let flags = [
        CellFlags::MEASURED,
        CellFlags::MEASURED.union(CellFlags::QC_HELD),
        CellFlags::SIGNAL_MISSING,
        CellFlags::MEASURED
            .union(CellFlags::SUSPECTED_STRUCTURAL_LOSS)
            .union(CellFlags::FAILED_MEASUREMENT),
    ];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    for origin in [
        ValueOrigin::ObservedRaw,
        ValueOrigin::ObservedCorrected,
        ValueOrigin::Normalized,
    ] {
        let view = ObservedValuesRef::try_new(
            DenseRef::try_new(&values, axes).unwrap(),
            DenseRef::try_new(&flags, axes).unwrap(),
            MethylationScale::Log2MethylationOdds,
            origin,
        )
        .unwrap();
        assert_eq!(view.values().as_slice().as_ptr(), values.as_ptr());
        assert_eq!(view.flags().as_slice().as_ptr(), flags.as_ptr());
        assert_eq!(view.values().axes().feature_ids(), features);
        assert_eq!(view.values().axes().assay_ids(), assays);
        assert_eq!(view.origin(), origin);
        assert_eq!(view.scale().as_str(), "log2_methylation_odds");
        assert_eq!(view.analysis_value(0, 0), Some(-3.0));
        assert!(view.analysis_value(1, 0).unwrap().is_nan());
        assert!(view.analysis_value(0, 1).unwrap().is_nan());
        assert!(view.analysis_value(1, 1).unwrap().is_nan());
        assert_eq!(view.analysis_value(2, 0), None);
        assert_eq!(view.analysis_value(0, 2), None);
    }
    assert_eq!(values[1], 1.5);
    assert_eq!(values[3], 0.0);
    assert_eq!(flags[1], CellFlags::MEASURED.union(CellFlags::QC_HELD));
}

#[test]
fn beta_has_a_distinct_bounded_scale_and_explicit_missing_reasons() {
    let features = ids(&["zero", "one", "half", "missing"]);
    let assays = ids(&["sample"]);
    let values = [0.0, 1.0, 0.5, f64::NAN];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    for reason in [
        CellFlags::QC_HELD,
        CellFlags::SIGNAL_MISSING,
        CellFlags::PROBE_ABSENT,
        CellFlags::MAPPING_AMBIGUOUS,
        CellFlags::SUSPECTED_STRUCTURAL_LOSS,
        CellFlags::FAILED_MEASUREMENT,
    ] {
        let flags = [
            CellFlags::MEASURED,
            CellFlags::MEASURED,
            CellFlags::MEASURED,
            reason,
        ];
        let view = ObservedValuesRef::try_new(
            DenseRef::try_new(&values, axes).unwrap(),
            DenseRef::try_new(&flags, axes).unwrap(),
            MethylationScale::Beta,
            ValueOrigin::ObservedCorrected,
        )
        .unwrap();
        assert_eq!(view.scale().as_str(), "beta");
        assert_eq!(view.analysis_value(0, 0), Some(0.0));
        assert_eq!(view.analysis_value(1, 0), Some(1.0));
        assert_eq!(view.analysis_value(2, 0), Some(0.5));
        assert_eq!(*view.flags().get(3, 0).unwrap(), reason);
        assert!(view.analysis_value(3, 0).unwrap().is_nan());
    }
}

#[test]
fn observed_boundary_rejects_inference_unknown_missingness_and_inconsistent_cells() {
    let features = ids(&["probe"]);
    let assays = ids(&["sample"]);
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let reject = |value: f64, flag, scale, origin| {
        ObservedValuesRef::try_new(
            DenseRef::try_new(&[value], axes).unwrap(),
            DenseRef::try_new(&[flag], axes).unwrap(),
            scale,
            origin,
        )
        .unwrap_err()
    };
    let m = MethylationScale::Log2MethylationOdds;
    let raw = ValueOrigin::ObservedRaw;
    for origin in [ValueOrigin::Imputed, ValueOrigin::LatentPosterior] {
        assert_eq!(
            reject(0.5, CellFlags::MEASURED, m, origin),
            ObservationError::NonObservedOrigin
        );
    }
    for flag in [CellFlags::LATENT_POSTERIOR, CellFlags::IMPUTED_PREDICTION] {
        assert_eq!(
            reject(0.5, CellFlags::MEASURED.union(flag), m, raw),
            ObservationError::NonObservedCell
        );
    }
    for value in [f64::INFINITY, f64::NEG_INFINITY] {
        assert_eq!(
            reject(value, CellFlags::MEASURED, m, raw),
            ObservationError::InfiniteValue
        );
    }
    assert_eq!(
        reject(f64::NAN, CellFlags::MEASURED, m, raw),
        ObservationError::MissingReason
    );
    assert_eq!(
        reject(0.5, CellFlags::empty(), m, raw),
        ObservationError::UnmeasuredValue
    );
    for flag in [CellFlags::SIGNAL_MISSING, CellFlags::PROBE_ABSENT] {
        assert_eq!(
            reject(0.5, CellFlags::MEASURED.union(flag), m, raw),
            ObservationError::ContradictoryMissingness
        );
    }
    for value in [-0.01, 1.01] {
        assert_eq!(
            reject(value, CellFlags::MEASURED, MethylationScale::Beta, raw),
            ObservationError::BetaOutsideUnitInterval
        );
    }
}

#[test]
fn status_plane_requires_exact_ordered_identity() {
    let features = ids(&["one", "two"]);
    let reversed = ids(&["two", "one"]);
    let assays = ids(&["sample"]);
    let error = ObservedValuesRef::try_new(
        DenseRef::try_new(&[1.0, 2.0], AxesRef::try_new(&features, &assays).unwrap()).unwrap(),
        DenseRef::try_new(
            &[CellFlags::MEASURED; 2],
            AxesRef::try_new(&reversed, &assays).unwrap(),
        )
        .unwrap(),
        MethylationScale::Log2MethylationOdds,
        ValueOrigin::ObservedRaw,
    )
    .unwrap_err();
    assert_eq!(
        error,
        ObservationError::Contract(ContractError::AxisMismatch)
    );
}
#[test]
fn reorder_both_named_axes_without_moving_a_hold_to_another_measurement() {
    // Each row is a named feature, each column a named assay. Store the
    // permuted inputs in column-major order and read by both coordinates.
    let measured = CellFlags::MEASURED;
    let source = [
        [
            (-0.0, measured),
            (0.75, measured.union(CellFlags::FAILED_MEASUREMENT)),
        ],
        [
            (0.25, measured.union(CellFlags::MAPPING_AMBIGUOUS)),
            (0.5, measured),
        ],
        [
            (f64::NAN, CellFlags::SIGNAL_MISSING),
            (f64::NAN, CellFlags::PROBE_ABSENT),
        ],
    ];
    let probes = ["first", "second", "third"];
    let samples = ["left", "right"];
    for rows in [
        [0, 1, 2],
        [0, 2, 1],
        [1, 0, 2],
        [1, 2, 0],
        [2, 0, 1],
        [2, 1, 0],
    ] {
        let features = ids(&rows.map(|r| probes[r]));
        for cols in [[0, 1], [1, 0]] {
            let assays = ids(&cols.map(|c| samples[c]));
            let axes = AxesRef::try_new(&features, &assays).unwrap();
            let (values, flags): (Vec<_>, Vec<_>) = cols
                .iter()
                .flat_map(|&c| rows.map(|r| source[r][c]))
                .unzip();
            let observe = |status_axes| {
                ObservedValuesRef::try_new(
                    DenseRef::try_new(&values, axes).unwrap(),
                    DenseRef::try_new(&flags, status_axes).unwrap(),
                    MethylationScale::Beta,
                    ValueOrigin::ObservedRaw,
                )
            };
            let view = observe(axes).unwrap();
            for (r, &feature) in rows.iter().enumerate() {
                for (c, &assay) in cols.iter().enumerate() {
                    let (value, reason) = source[feature][assay];
                    assert_eq!(view.values().axes().feature_ids()[r], probes[feature]);
                    assert_eq!(view.flags().axes().assay_ids()[c], samples[assay]);
                    assert_eq!(view.values().get(r, c).unwrap().to_bits(), value.to_bits());
                    assert_eq!(view.flags().get(r, c), Some(&reason));
                    let visible = view.analysis_value(r, c).unwrap();
                    if reason == measured {
                        assert_eq!(visible.to_bits(), value.to_bits());
                    } else {
                        assert!(visible.is_nan());
                    }
                }
            }
            let mut swapped = assays.clone();
            swapped.reverse();
            let wrong = AxesRef::try_new(&features, &swapped).unwrap();
            assert_eq!(
                observe(wrong).unwrap_err(),
                ObservationError::Contract(ContractError::AxisMismatch)
            );
        }
    }
}
