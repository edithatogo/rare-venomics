// SPDX-License-Identifier: GPL-2.0-or-later

use meth_qc::{
    DetectionCounts, HM450_THRESHOLDS, Hm450SummaryInput, QcError, flag_hm450, summarize_hm450,
};

fn input(p: &[Option<f64>]) -> Hm450SummaryInput<'_> {
    Hm450SummaryInput {
        methylated_unmethylated_medians: [2.0, 8.0],
        np_green_c_g: [4.0, 16.0],
        np_red_a_t: [16.0, 64.0],
        bisulfite_green_c1_c2_c3: [2.0, 4.0, 8.0],
        bisulfite_red_c4_c5_c6: [8.0, 16.0, 32.0],
        hybridization_green_high_low: [16.0, 64.0],
        detection_probabilities: p,
    }
}

#[test]
fn known_answers_preserve_all_loci_and_strict_detection_boundary() {
    let p = [Some(0.009), Some(0.01), Some(1.0), None, Some(0.0)];
    let result = summarize_hm450(&input(&p)).unwrap();
    assert_eq!(result.values(), [2.0, 4.0, 3.0, 5.0, 0.4]);
    assert_eq!(result.flagged(), [true; 5]);
    assert_eq!(
        result.detection(),
        DetectionCounts {
            total: 5,
            passing: 2,
            missing: 1,
        }
    );
    let missing = summarize_hm450(&input(&[None, None])).unwrap();
    assert_eq!(missing.values()[4], 0.0);
    assert_eq!(missing.detection().missing, 2);
}

#[test]
fn equality_and_adjacent_floats_control_flags_without_a_tolerance() {
    assert_eq!(flag_hm450(HM450_THRESHOLDS).unwrap(), [true; 5]);
    assert_eq!(
        flag_hm450(HM450_THRESHOLDS.map(f64::next_down)).unwrap(),
        [true; 5]
    );
    assert_eq!(
        flag_hm450(HM450_THRESHOLDS.map(f64::next_up)).unwrap(),
        [false; 5]
    );
    let p = [Some(0.01_f64.next_down()), Some(0.01), Some(0.01_f64.next_up())];
    let result = summarize_hm450(&input(&p)).unwrap();
    assert_eq!(result.detection().passing, 1);
    assert_eq!(result.values()[4], 1.0 / 3.0);
}

#[test]
fn permutations_and_common_intensity_scaling_preserve_the_method() {
    let p = [Some(0.009), Some(0.2), None, Some(0.0)];
    let original = input(&p);
    let expected = summarize_hm450(&original).unwrap();
    let reversed = [Some(0.0), None, Some(0.2), Some(0.009)];
    let mut changed = original;
    changed.methylated_unmethylated_medians.reverse();
    changed.np_green_c_g.reverse();
    changed.np_red_a_t.reverse();
    changed.bisulfite_green_c1_c2_c3.reverse();
    changed.bisulfite_red_c4_c5_c6.reverse();
    changed.hybridization_green_high_low.reverse();
    changed.detection_probabilities = &reversed;
    assert_eq!(summarize_hm450(&changed).unwrap(), expected);

    changed.methylated_unmethylated_medians =
        original.methylated_unmethylated_medians.map(|x| x * 4.0);
    changed.np_green_c_g = original.np_green_c_g.map(|x| x * 4.0);
    changed.np_red_a_t = original.np_red_a_t.map(|x| x * 4.0);
    changed.bisulfite_green_c1_c2_c3 = original.bisulfite_green_c1_c2_c3.map(|x| x * 4.0);
    changed.bisulfite_red_c4_c5_c6 = original.bisulfite_red_c4_c5_c6.map(|x| x * 4.0);
    changed.hybridization_green_high_low = original.hybridization_green_high_low.map(|x| x * 4.0);
    let actual = summarize_hm450(&changed).unwrap();
    for i in 0..4 {
        assert_eq!(actual.values()[i], expected.values()[i] + 2.0);
    }
    assert_eq!(actual.values()[4], expected.values()[4]);
    assert_eq!(actual.detection(), expected.detection());
}

#[test]
fn every_intensity_group_rejects_missing_zero_negative_and_infinite_values() {
    for invalid in [0.0, -0.0, -1.0, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        for slot in 0..14 {
            let mut data = input(&[Some(0.0)]);
            match slot {
                0..=1 => data.methylated_unmethylated_medians[slot] = invalid,
                2..=3 => data.np_green_c_g[slot - 2] = invalid,
                4..=5 => data.np_red_a_t[slot - 4] = invalid,
                6..=8 => data.bisulfite_green_c1_c2_c3[slot - 6] = invalid,
                9..=11 => data.bisulfite_red_c4_c5_c6[slot - 9] = invalid,
                _ => data.hybridization_green_high_low[slot - 12] = invalid,
            }
            assert!(matches!(
                summarize_hm450(&data),
                Err(QcError::InvalidIntensity { .. })
            ));
        }
    }
}

#[test]
fn malformed_detection_or_summary_values_never_pass() {
    assert_eq!(
        summarize_hm450(&input(&[])),
        Err(QcError::EmptyDetectionUniverse)
    );
    for invalid in [-0.1, 1.1, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert_eq!(
            summarize_hm450(&input(&[Some(invalid)])),
            Err(QcError::InvalidDetectionProbability { index: 0 })
        );
    }
    for index in 0..5 {
        let mut values = HM450_THRESHOLDS;
        values[index] = f64::NAN;
        assert_eq!(flag_hm450(values), Err(QcError::InvalidMetric { index }));
    }
    for invalid in [-0.1, 1.1] {
        let mut values = HM450_THRESHOLDS;
        values[4] = invalid;
        assert_eq!(flag_hm450(values), Err(QcError::InvalidMetric { index: 4 }));
    }
}

#[test]
fn positive_subnormal_and_large_intensities_remain_finite() {
    for value in [f64::from_bits(1), f64::MIN_POSITIVE, f64::MAX] {
        let data = Hm450SummaryInput {
            methylated_unmethylated_medians: [value; 2],
            np_green_c_g: [value; 2],
            np_red_a_t: [value; 2],
            bisulfite_green_c1_c2_c3: [value; 3],
            bisulfite_red_c4_c5_c6: [value; 3],
            hybridization_green_high_low: [value; 2],
            detection_probabilities: &[Some(0.0), Some(1.0)],
        };
        let actual = summarize_hm450(&data).unwrap();
        assert!(actual.values().iter().all(|x| x.is_finite()));
        for metric in actual.values().iter().take(4) {
            assert!((*metric - value.log2()).abs() <= 1e-12);
        }
    }
}
