//! Known answers for the first shared numerical boundary; no biological inputs.
use meth_types::{AxesRef, CellFlags, ContractError, DenseRef, ValueOrigin};

#[test]
fn preserves_original_order_and_borrowed_values() {
    let features = ["cg-a".to_string(), "cg-b".to_string()];
    let assays = [
        "sample-z".to_string(),
        "sample-a".to_string(),
        "sample-b".to_string(),
    ];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let data = [1.0, 2.0, 3.0, f64::NAN, 5.0, 6.0];
    let matrix = DenseRef::try_new(&data, axes).unwrap();
    assert_eq!(matrix.axes().feature_ids(), &features);
    assert_eq!(matrix.axes().assay_ids(), &assays);
    assert_eq!(matrix.axes().shape(), (2, 3));
    assert!(std::ptr::eq(matrix.as_slice().as_ptr(), data.as_ptr()));
    assert_eq!(matrix.get(0, 0), Some(&1.0));
    assert_eq!(matrix.get(1, 0), Some(&2.0));
    assert_eq!(matrix.get(0, 1), Some(&3.0));
    assert!(matrix.get(1, 1).unwrap().is_nan());
    assert_eq!(matrix.get(0, 2), Some(&5.0));
    assert_eq!(matrix.get(1, 2), Some(&6.0));
    assert!(matrix.get(2, 0).is_none());
    assert!(matrix.get(0, 3).is_none());
    assert!(matrix.get(usize::MAX, usize::MAX).is_none());
}

#[test]
fn rejects_empty_axes_and_blank_labels() {
    let ids = ["a".to_string()];
    assert!(matches!(
        AxesRef::try_new(&[], &ids),
        Err(ContractError::EmptyAxis)
    ));
    assert!(matches!(
        AxesRef::try_new(&ids, &[]),
        Err(ContractError::EmptyAxis)
    ));
    for blank in ["", " \t"] {
        let bad = [blank.to_string()];
        assert!(matches!(
            AxesRef::try_new(&bad, &ids),
            Err(ContractError::BlankId)
        ));
        assert!(matches!(
            AxesRef::try_new(&ids, &bad),
            Err(ContractError::BlankId)
        ));
    }
}

#[test]
fn rejects_duplicate_labels_on_either_axis() {
    let one = ["a".to_string()];
    let duplicate = ["b".to_string(), "b".to_string()];
    assert!(matches!(
        AxesRef::try_new(&duplicate, &one),
        Err(ContractError::DuplicateId)
    ));
    assert!(matches!(
        AxesRef::try_new(&one, &duplicate),
        Err(ContractError::DuplicateId)
    ));
}

#[test]
fn shape_mismatch_is_rejected_before_a_view_is_constructed() {
    let features = ["f1".to_string(), "f2".to_string()];
    let assays = ["s1".to_string(), "s2".to_string()];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    for len in [0, 3, 5] {
        let data = vec![0.0; len];
        assert!(matches!(
            DenseRef::try_new(&data, axes),
            Err(ContractError::Shape)
        ));
    }
}

#[test]
fn equal_dimensions_do_not_prove_identical_ordered_axes() {
    let features = ["f1".to_string(), "f2".to_string()];
    let assays = ["s1".to_string(), "s2".to_string()];
    let reversed_f = [features[1].clone(), features[0].clone()];
    let reversed_s = [assays[1].clone(), assays[0].clone()];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let values = DenseRef::try_new(&[1.0; 4], axes).unwrap();
    // Exact values and order, not pointer identity, determine axis alignment.
    let copied = features.clone();
    let matching = AxesRef::try_new(&copied, &assays).unwrap();
    let flags = DenseRef::try_new(&[0_u32; 4], matching).unwrap();
    assert_eq!(values.require_same_axes(&flags), Ok(()));
    for other in [
        AxesRef::try_new(&reversed_f, &assays).unwrap(),
        AxesRef::try_new(&features, &reversed_s).unwrap(),
    ] {
        let flags = DenseRef::try_new(&[0_u32; 4], other).unwrap();
        assert_eq!(
            values.require_same_axes(&flags),
            Err(ContractError::AxisMismatch)
        );
    }
}

#[test]
fn integer_count_storage_does_not_round_through_float() {
    let features = ["cg-a".to_string()];
    let assays = ["s1".to_string(), "s2".to_string()];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let data = [0_u64, (1_u64 << 53) + 1];
    let counts = DenseRef::try_new(&data, axes).unwrap();
    assert_eq!(counts.get(0, 0), Some(&0));
    assert_eq!(counts.get(0, 1), Some(&9_007_199_254_740_993));
    assert!(std::ptr::eq(counts.as_slice().as_ptr(), data.as_ptr()));
}

#[test]
fn cell_flags_preserve_independent_states_and_reject_unknown_bits() {
    let all = [
        CellFlags::MEASURED,
        CellFlags::QC_HELD,
        CellFlags::SIGNAL_MISSING,
        CellFlags::PROBE_ABSENT,
        CellFlags::MAPPING_AMBIGUOUS,
        CellFlags::SUSPECTED_STRUCTURAL_LOSS,
        CellFlags::FAILED_MEASUREMENT,
        CellFlags::DERIVED_NORMALIZATION,
        CellFlags::LATENT_POSTERIOR,
        CellFlags::IMPUTED_PREDICTION,
    ];
    let mut combined = CellFlags::empty();
    assert!(combined.is_empty());
    assert_eq!(combined, CellFlags::default());
    assert_eq!(combined.bits(), 0);
    for flag in all {
        assert!(!flag.is_empty());
        assert_eq!(flag.bits().count_ones(), 1);
        assert!(!combined.intersects(flag));
        combined = combined.union(flag);
        assert!(combined.contains(flag));
        assert!(combined.intersects(flag));
    }
    assert_eq!(combined.bits(), CellFlags::ALL_DEFINED);
    assert_eq!(CellFlags::try_from_bits(0), Ok(CellFlags::empty()));
    assert_eq!(
        CellFlags::try_from_bits(CellFlags::ALL_DEFINED),
        Ok(combined)
    );
    assert_eq!(
        CellFlags::try_from_bits(1 << 10),
        Err(ContractError::InvalidFlags)
    );
    assert_eq!(
        CellFlags::try_from_bits(u32::MAX),
        Err(ContractError::InvalidFlags)
    );

    let features = ["cg-1".to_string(), "cg-2".to_string()];
    let assays = ["s1".to_string()];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let betas = [0.5, f64::NAN];
    let flags = [
        CellFlags::MEASURED.union(CellFlags::QC_HELD),
        CellFlags::SIGNAL_MISSING.union(CellFlags::PROBE_ABSENT),
    ];
    let beta_view = DenseRef::try_new(&betas, axes).unwrap();
    let flag_view = DenseRef::try_new(&flags, axes).unwrap();
    assert_eq!(beta_view.require_same_axes(&flag_view), Ok(()));
    assert!(flag_view.get(0, 0).unwrap().contains(CellFlags::MEASURED));
    assert!(flag_view.get(0, 0).unwrap().contains(CellFlags::QC_HELD));
    assert!(
        !flag_view
            .get(0, 0)
            .unwrap()
            .contains(CellFlags::SIGNAL_MISSING)
    );
    assert!(
        flag_view
            .get(1, 0)
            .unwrap()
            .contains(CellFlags::PROBE_ABSENT)
    );
    assert!(std::ptr::eq(flag_view.as_slice().as_ptr(), flags.as_ptr()));
}

#[test]
fn value_origin_keeps_observed_and_derived_planes_distinct() {
    let variants = [
        ValueOrigin::ObservedRaw,
        ValueOrigin::ObservedCorrected,
        ValueOrigin::Normalized,
        ValueOrigin::LatentPosterior,
        ValueOrigin::Imputed,
    ];
    for (i, left) in variants.iter().enumerate() {
        for (j, right) in variants.iter().enumerate() {
            assert_eq!(left == right, i == j);
        }
    }
}
