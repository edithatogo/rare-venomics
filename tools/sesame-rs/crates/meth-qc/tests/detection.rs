// SPDX-License-Identifier: GPL-2.0-or-later
use meth_qc::detection::{
    DetectionDesign, DetectionError, DetectionSignal, MAX_DETECTION_LOCI, MAX_NEGATIVE_CONTROLS,
    detect_native,
};
use meth_qc::{DETECTION_THRESHOLD, DetectionCounts};

fn signal(design: DetectionDesign, m: Option<u16>, u: Option<u16>) -> DetectionSignal {
    DetectionSignal {
        design,
        methylated: m,
        unmethylated: u,
    }
}

#[test]
fn even_odd_backgrounds_drop_zero_and_missing_independently() {
    let input = [
        signal(DetectionDesign::TypeIGreen, Some(15), Some(15)),
        signal(DetectionDesign::TypeIRed, Some(30), Some(30)),
        signal(DetectionDesign::TypeII, Some(20), Some(25)),
    ];
    let result = detect_native(
        &input,
        &[Some(0), Some(10), Some(20), None],
        &[Some(20), None, Some(30), Some(40)],
    )
    .unwrap();
    assert_eq!(result.green_background().location(), Some(15.0));
    assert_eq!(result.green_background().scale(), Some(5.0 * 1.4826));
    assert_eq!(result.green_background().present(), 2);
    assert_eq!(result.green_background().missing(), 2);
    assert_eq!(result.red_background().location(), Some(30.0));
    assert_eq!(result.red_background().scale(), Some(10.0 * 1.4826));
    assert_eq!(result.red_background().present(), 3);
    assert_eq!(result.red_background().missing(), 1);
    assert_eq!(result.probabilities(), &[Some(0.5); 3]);
    assert_eq!(
        result.counts(),
        DetectionCounts {
            total: 3,
            passing: 0,
            missing: 0
        }
    );
}

#[test]
fn degenerate_background_obeys_native_equality_and_full_denominator() {
    let designs = [
        DetectionDesign::TypeIGreen,
        DetectionDesign::TypeIRed,
        DetectionDesign::TypeII,
    ];
    let input: Vec<_> = designs
        .iter()
        .flat_map(|&design| {
            [
                signal(design, Some(99), Some(100)),
                signal(design, Some(100), Some(100)),
                signal(design, Some(101), Some(100)),
                signal(design, Some(0), Some(100)),
                signal(design, Some(100), None),
            ]
        })
        .collect();
    let result = detect_native(&input, &[Some(100); 4], &[Some(100); 4]).unwrap();
    for chunk in result.probabilities().as_chunks::<5>().0.iter() {
        assert_eq!(chunk, &[Some(1.0), Some(0.0), Some(0.0), None, None]);
    }
    assert_eq!(
        result.counts(),
        DetectionCounts {
            total: 15,
            passing: 6,
            missing: 6
        }
    );
}

#[test]
fn channel_missingness_is_not_a_pass_or_a_shrunken_universe() {
    let input = [
        signal(DetectionDesign::TypeIGreen, Some(100), Some(100)),
        signal(DetectionDesign::TypeIRed, Some(100), Some(100)),
        signal(DetectionDesign::TypeII, Some(100), Some(100)),
    ];
    let result = detect_native(&input, &[None, Some(0)], &[Some(100); 2]).unwrap();
    assert_eq!(result.probabilities(), &[None, Some(0.0), None]);
    assert_eq!(result.green_background().location(), None);
    assert_eq!(result.green_background().scale(), None);
    assert_eq!(
        result.counts(),
        DetectionCounts {
            total: 3,
            passing: 1,
            missing: 2
        }
    );
    for empty in [vec![], vec![None, Some(0)]] {
        let missing = detect_native(&input, &empty, &empty).unwrap();
        assert_eq!(missing.probabilities(), &[None; 3]);
        assert_eq!(
            missing.counts(),
            DetectionCounts {
                total: 3,
                passing: 0,
                missing: 3
            }
        );
    }
}

#[test]
fn maximum_integer_sums_and_native_tail_cancellation_are_preserved() {
    let input = [
        signal(DetectionDesign::TypeIGreen, Some(u16::MAX), Some(u16::MAX)),
        signal(DetectionDesign::TypeIRed, Some(1), Some(1)),
        signal(DetectionDesign::TypeII, Some(1000), Some(1000)),
    ];
    let result = detect_native(
        &input,
        &[Some(99), Some(100), Some(101)],
        &[Some(59999), Some(60000), Some(60001)],
    )
    .unwrap();
    assert_eq!(result.probabilities(), &[Some(0.0), Some(1.0), Some(1.0)]);
    let cancelled = detect_native(
        &[signal(DetectionDesign::TypeII, Some(115), Some(115))],
        &[Some(99), Some(100), Some(101)],
        &[Some(99), Some(100), Some(101)],
    )
    .unwrap();
    // Literal 1 - lower-CDF rounds this tail to zero, as native MethylAid does.
    assert_eq!(cancelled.probabilities(), &[Some(0.0)]);
}

#[test]
fn all_u16_positive_signals_are_bounded_monotone_and_use_strict_threshold() {
    for design in [
        DetectionDesign::TypeIGreen,
        DetectionDesign::TypeIRed,
        DetectionDesign::TypeII,
    ] {
        let input: Vec<_> = (1..=u16::MAX)
            .map(|m| signal(design, Some(m), Some(100)))
            .collect();
        let result = detect_native(
            &input,
            &[Some(20), Some(50), Some(80), Some(100)],
            &[Some(50), Some(90), Some(110), Some(140)],
        )
        .unwrap();
        let values: Vec<_> = result.probabilities().iter().map(|p| p.unwrap()).collect();
        assert!(
            values
                .iter()
                .all(|p| p.is_finite() && (0.0..=1.0).contains(p))
        );
        assert!(values.windows(2).all(|pair| pair[0] >= pair[1]));
        assert_eq!(
            result.counts().passing,
            values.iter().filter(|&&p| p < DETECTION_THRESHOLD).count()
        );
        assert_eq!(result.counts().total, usize::from(u16::MAX));
        assert_eq!(result.counts().missing, 0);
    }
}

#[test]
fn seeded_permutation_color_exchange_scale_and_duplicate_control_invariants() {
    let mut state = 0x4d657468796c4169_u64;
    let mut next = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        (1 + ((state >> 32) % 1000)) as u16
    };
    for round in 0..64 {
        let green: Vec<_> = (0..17).map(|_| Some(next())).collect();
        let red: Vec<_> = (0..17).map(|_| Some(next())).collect();
        let signals: Vec<_> = (0..129)
            .map(|i| {
                let design = match i % 3 {
                    0 => DetectionDesign::TypeIGreen,
                    1 => DetectionDesign::TypeIRed,
                    _ => DetectionDesign::TypeII,
                };
                signal(design, Some(next()), Some(next()))
            })
            .collect();
        let reference = detect_native(&signals, &green, &red).unwrap();
        let mut reversed_green = green.clone();
        reversed_green.reverse();
        let mut rotated_red = red.clone();
        rotated_red.rotate_left(round % 17);
        let permuted = detect_native(&signals, &reversed_green, &rotated_red).unwrap();
        assert_eq!(reference, permuted);
        let mut reversed_signals = signals.clone();
        reversed_signals.reverse();
        let reversed = detect_native(&reversed_signals, &green, &red).unwrap();
        assert!(
            reference
                .probabilities()
                .iter()
                .rev()
                .eq(reversed.probabilities())
        );
        let swapped: Vec<_> = signals
            .iter()
            .map(|row| signal(row.design, row.unmethylated, row.methylated))
            .collect();
        assert_eq!(reference, detect_native(&swapped, &green, &red).unwrap());
        let exchanged: Vec<_> = swapped
            .iter()
            .map(|row| DetectionSignal {
                design: match row.design {
                    DetectionDesign::TypeIGreen => DetectionDesign::TypeIRed,
                    DetectionDesign::TypeIRed => DetectionDesign::TypeIGreen,
                    DetectionDesign::TypeII => DetectionDesign::TypeII,
                },
                ..*row
            })
            .collect();
        let exchange = detect_native(&exchanged, &red, &green).unwrap();
        assert_eq!(reference.probabilities(), exchange.probabilities());
        for (scale, offset) in [(2, 0), (1, 1200)] {
            let map = |value: Option<u16>| value.map(|v| scale * v + offset);
            let moved: Vec<_> = signals
                .iter()
                .map(|row| signal(row.design, map(row.methylated), map(row.unmethylated)))
                .collect();
            let moved_green: Vec<_> = green.iter().copied().map(map).collect();
            let moved_red: Vec<_> = red.iter().copied().map(map).collect();
            let result = detect_native(&moved, &moved_green, &moved_red).unwrap();
            assert_eq!(reference.probabilities(), result.probabilities());
        }
        let duplicate_green = [green.as_slice(), green.as_slice()].concat();
        let duplicate_red = [red.as_slice(), red.as_slice()].concat();
        let result = detect_native(&signals, &duplicate_green, &duplicate_red).unwrap();
        assert_eq!(reference.probabilities(), result.probabilities());
        assert_eq!(reference.counts(), result.counts());
    }
}

#[test]
fn malformed_shapes_and_resource_limits_return_typed_errors() {
    let row = signal(DetectionDesign::TypeII, Some(1), Some(2));
    assert_eq!(
        detect_native(&[], &[], &[]),
        Err(DetectionError::EmptyUniverse)
    );
    assert_eq!(
        detect_native(&[row], &[Some(1)], &[]),
        Err(DetectionError::NegativeControlShape)
    );
    assert_eq!(
        detect_native(&vec![row; MAX_DETECTION_LOCI + 1], &[], &[]),
        Err(DetectionError::ResourceLimit)
    );
    let controls = vec![Some(1); MAX_NEGATIVE_CONTROLS + 1];
    assert_eq!(
        detect_native(&[row], &controls, &controls),
        Err(DetectionError::ResourceLimit)
    );
    for error in [
        DetectionError::EmptyUniverse,
        DetectionError::NegativeControlShape,
        DetectionError::ResourceLimit,
    ] {
        assert!(!error.to_string().is_empty());
        let _: &dyn std::error::Error = &error;
    }
}
