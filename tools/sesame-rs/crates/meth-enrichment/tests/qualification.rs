// SPDX-License-Identifier: GPL-2.0-only
use meth_enrichment::{
    AnnotationIdentity, AnnotationPair, EnrichmentError, Feature, GeneSet, Mapping, NativeTail,
    Platform, Probe, ProbeDisposition, SetDisposition, TailRequest, adjust_bh,
    diagnostic_wallenius_tail, map_probes, prepare_family, receive_native_tails,
};

fn identity(platform: Platform) -> AnnotationIdentity {
    AnnotationIdentity {
        platform,
        genome_build: if platform == Platform::EpicV2 {
            "hg38"
        } else {
            "hg19"
        }
        .to_owned(),
        release: "invented-annotation-v1".to_owned(),
    }
}

fn inputs() -> (Vec<Probe>, Vec<String>, Vec<AnnotationPair>) {
    let probes: Vec<Probe> = (1..=8)
        .map(|i| Probe {
            id: format!("cg{i:08}"),
            annotation_present: i != 8,
        })
        .collect();
    let selected = [1, 3, 5, 7, 8].map(|i| format!("cg{i:08}")).to_vec();
    let pairs = [
        (1, "10", "Body"),
        (1, "20", "TSS200"),
        (2, "20", "Body"),
        (3, "30", "Body"),
        (4, "40", "Body"),
        (5, "50", "Body"),
        (6, "60", "Body"),
    ]
    .map(|(probe, gene, group)| AnnotationPair {
        probe: format!("cg{probe:08}"),
        gene: gene.to_owned(),
        group: group.to_owned(),
    })
    .to_vec();
    (probes, selected, pairs)
}

fn mapping() -> Mapping {
    let (probes, selected, pairs) = inputs();
    map_probes(
        &probes,
        &selected,
        &pairs,
        identity(Platform::Hm450),
        &[Feature::All],
    )
    .unwrap()
}

fn sets() -> Vec<GeneSet> {
    [
        ("fractional", vec!["10", "20", "999"]),
        ("selected", vec!["30", "50"]),
        ("zero", vec!["40", "60"]),
        ("outside", vec!["999"]),
    ]
    .into_iter()
    .map(|(id, genes)| GeneSet {
        id: id.to_owned(),
        genes: genes.into_iter().map(str::to_owned).collect(),
    })
    .collect()
}

fn request(red: usize, white: usize, draws: usize, odds: f64, q: usize) -> TailRequest {
    TailRequest {
        set_id: "urn".to_owned(),
        red,
        white,
        draws,
        fractional_de: q as f64,
        reported_de: q,
        odds,
    }
}

fn close(a: f64, b: f64) {
    assert!((a - b).abs() <= 1e-12, "{a:.17e} != {b:.17e}");
}

#[test]
fn mapping_preserves_complete_axes_and_multimap_weights() {
    let mapped = mapping();
    assert_eq!(mapped.genes().len(), 6);
    assert_eq!(mapped.probes().len(), 8);
    assert_eq!(mapped.annotation().genome_build, "hg19");
    assert_eq!(
        mapped.probes()[0].disposition,
        ProbeDisposition::MultipleGenes
    );
    assert_eq!(mapped.probes()[1].disposition, ProbeDisposition::OneGene);
    assert_eq!(mapped.probes()[6].disposition, ProbeDisposition::Unmapped);
    assert_eq!(
        mapped.probes()[7].disposition,
        ProbeDisposition::AnnotationAbsent
    );
    assert!(mapped.probes()[7].selected);
    assert_eq!(mapped.genes()[0].id, "10");
    assert_eq!(mapped.genes()[0].equivalent_cpg, 0.5);
    assert_eq!(mapped.genes()[1].equivalent_cpg, 1.5);
    assert_eq!(mapped.genes()[1].probe_frequency, 2);
    assert_eq!(mapped.genes()[0].selected_fractional_count, 0.5);
    assert_eq!(mapped.genes()[1].selected_fractional_count, 0.5);
    assert_eq!(mapped.genes()[3].selected_fractional_count, 0.0);
    let total: f64 = mapped.genes().iter().map(|g| g.equivalent_cpg).sum();
    assert_eq!(total, 6.0);
}

#[test]
fn source_pair_permutations_and_first_duplicate_group_are_explicit() {
    let (probes, selected, mut pairs) = inputs();
    let baseline = mapping();
    pairs.reverse();
    let reversed = map_probes(
        &probes,
        &selected,
        &pairs,
        identity(Platform::Hm450),
        &[Feature::All, Feature::ExonBoundary],
    )
    .unwrap();
    assert_eq!(baseline.genes(), reversed.genes());
    pairs.push(AnnotationPair {
        probe: "cg00000001".to_owned(),
        gene: "10".to_owned(),
        group: "TSS200".to_owned(),
    });
    pairs.push(AnnotationPair {
        probe: "cg99999999".to_owned(),
        gene: "100".to_owned(),
        group: String::new(),
    });
    let restricted = map_probes(
        &probes,
        &selected,
        &pairs,
        identity(Platform::Hm450),
        &[Feature::Tss200],
    )
    .unwrap();
    assert!(!restricted.genes()[0].selected);
    assert!(restricted.genes()[1].selected);
    assert_eq!(restricted.genes()[1].selected_fractional_count, 0.5);
    assert_eq!(restricted.genes().len(), 6);
}

#[test]
fn epic_v2_replicates_and_feature_aliases_do_not_collapse() {
    let groups = [
        "exon_2", "exon_363", "exon_364", "exon_1", "3UTR", "5UTR", "TSS200", "TSS1500", "exon_02",
        "exon_+2",
    ];
    let probes: Vec<Probe> = groups
        .iter()
        .enumerate()
        .map(|(i, _)| Probe {
            id: format!("cg00000001_BC{i}"),
            annotation_present: true,
        })
        .collect();
    let selected: Vec<String> = probes.iter().map(|p| p.id.clone()).collect();
    let pairs: Vec<AnnotationPair> = groups
        .iter()
        .enumerate()
        .map(|(i, group)| AnnotationPair {
            probe: probes[i].id.clone(),
            gene: (i + 1).to_string(),
            group: (*group).to_owned(),
        })
        .collect();
    for (feature, expected) in [
        (Feature::Body, vec!["1", "2"]),
        (Feature::FirstExon, vec!["4"]),
        (Feature::Utr3, vec!["5"]),
        (Feature::Utr5, vec!["6"]),
        (Feature::Tss200, vec!["7"]),
        (Feature::Tss1500, vec!["8"]),
    ] {
        let mapped = map_probes(
            &probes,
            &selected,
            &pairs,
            identity(Platform::EpicV2),
            &[feature],
        )
        .unwrap();
        let chosen: Vec<&str> = mapped
            .genes()
            .iter()
            .filter(|g| g.selected)
            .map(|g| g.id.as_str())
            .collect();
        assert_eq!(chosen, expected);
        assert_eq!(mapped.probes().len(), groups.len());
    }
}

#[test]
fn mapping_rejects_incompatible_or_ambiguous_inputs() {
    let (mut probes, selected, mut pairs) = inputs();
    let run = |p: &[Probe], s: &[String], a: &[AnnotationPair], id, features: &[Feature]| {
        map_probes(p, s, a, id, features).unwrap_err()
    };
    assert_eq!(
        run(
            &[],
            &selected,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::EmptyInput
    );
    assert_eq!(
        run(
            &probes,
            &[],
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::EmptyInput
    );
    assert_eq!(
        run(&probes, &selected, &pairs, identity(Platform::Hm450), &[]),
        EnrichmentError::EmptyInput
    );
    let mut wrong = identity(Platform::Hm450);
    wrong.genome_build = "hg38".to_owned();
    assert_eq!(
        run(&probes, &selected, &pairs, wrong, &[Feature::All]),
        EnrichmentError::IncompatibleAnnotation
    );
    let mut wrong = identity(Platform::Hm450);
    wrong.release.clear();
    assert_eq!(
        run(&probes, &selected, &pairs, wrong, &[Feature::All]),
        EnrichmentError::IncompatibleAnnotation
    );
    assert_eq!(
        run(
            &probes,
            &selected,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::ExonBoundary]
        ),
        EnrichmentError::IncompatibleAnnotation
    );
    probes[1].id = probes[0].id.clone();
    assert_eq!(
        run(
            &probes,
            &selected,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::InvalidIdentity
    );
    probes = inputs().0;
    for invalid in ["bad", "cg00000001_extra", "cg0000000x"] {
        probes[0].id = invalid.to_owned();
        assert_eq!(
            run(
                &probes,
                &selected,
                &pairs,
                identity(Platform::Hm450),
                &[Feature::All]
            ),
            EnrichmentError::InvalidIdentity
        );
    }
    probes = inputs().0;
    let mut duplicated = selected.clone();
    duplicated.push(selected[0].clone());
    assert_eq!(
        run(
            &probes,
            &duplicated,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::InvalidIdentity
    );
    assert_eq!(
        run(
            &probes,
            &["cg99999999".to_owned()],
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::InvalidIdentity
    );
    pairs[0].gene = "not-an-entrez-id".to_owned();
    assert_eq!(
        run(
            &probes,
            &selected,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::InvalidIdentity
    );
    pairs = inputs().2;
    probes[0].annotation_present = false;
    assert_eq!(
        run(
            &probes,
            &selected,
            &pairs,
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::IncompatibleAnnotation
    );
    probes = inputs().0;
    assert_eq!(
        run(
            &probes,
            &selected,
            &[],
            identity(Platform::Hm450),
            &[Feature::All]
        ),
        EnrichmentError::NoSelectedGenes
    );
}

#[test]
fn legacy_feature_names_and_epic_exon_boundary_are_supported() {
    let (probes, selected, mut pairs) = inputs();
    for (feature, group) in [
        (Feature::Body, "Body"),
        (Feature::FirstExon, "1stExon"),
        (Feature::Utr3, "3'UTR"),
        (Feature::Utr5, "5'UTR"),
        (Feature::ExonBoundary, "ExonBnd"),
    ] {
        pairs[0].group = group.to_owned();
        let mapped = map_probes(
            &probes,
            &selected,
            &pairs,
            identity(Platform::Epic),
            &[feature],
        )
        .unwrap();
        assert!(mapped.genes()[0].selected);
    }
}

#[test]
fn native_family_receiver_preserves_raw_values_and_full_bh() {
    let family = prepare_family(&mapping(), &sets()).unwrap();
    assert_eq!(family.sets().len(), 4);
    assert_eq!(
        family.sets()[3].disposition,
        SetDisposition::NoGeneInUniverse
    );
    assert_eq!(family.sets()[0].source_genes, 3);
    assert_eq!(family.sets()[0].eligible_genes, 2);
    assert_eq!(family.requests().next().unwrap().fractional_de, 1.0);
    assert_eq!(family.requests().next().unwrap().draws, 4);
    let probabilities = [0.02, 0.03, 1.0 + 5e-15];
    let native: Vec<NativeTail> = family
        .requests()
        .zip(probabilities)
        .zip([0.045, 0.045, 1.0])
        .map(|((request, raw_p), raw_fdr)| NativeTail {
            request: request.clone(),
            raw_p,
            raw_fdr,
        })
        .collect();
    let received = receive_native_tails(&family, &native).unwrap();
    assert_eq!(received.len(), 3);
    assert_eq!(received[0].received_p.to_bits(), native[0].raw_p.to_bits());
    assert_eq!(received[1].received_p.to_bits(), native[1].raw_p.to_bits());
    assert_eq!(received[2].raw_p, 1.0 + 5e-15);
    assert_eq!(received[2].received_p, 1.0);
    close(received[0].received_fdr, 0.045);
    close(received[1].received_fdr, 0.045);
    assert_eq!(received[2].received_fdr, 1.0);
    // Native span-0.5 smoothing has width three here. Its tricube weights are
    // proportional to [50653, 262144, 50653]; boundary rescaling preserves a
    // first value of exactly one. These rational expectations are independent
    // of the implementation and include every gene in native universe order.
    let expected_pwf = [
        1.0,
        262144.0 / 312797.0,
        312797.0 / 363450.0,
        101306.0 / 363450.0,
        262144.0 / 363450.0,
        101306.0 / 363450.0,
    ];
    assert_eq!(family.pwf().len(), expected_pwf.len());
    for (&actual, expected) in family.pwf().iter().zip(expected_pwf) {
        close(actual, expected);
    }
    assert_eq!(family.pwf()[0], 1.0);

    for mutation in 0..9 {
        let mut changed = native.clone();
        match mutation {
            0 => {
                changed.pop();
            }
            1 => changed.swap(0, 1),
            2 => changed[0].request.draws += 1,
            3 => changed[0].request.reported_de += 1,
            4 => changed[0].raw_p = 1.0 + 5e-15,
            5 => changed[2].raw_p = 0.99,
            6 => changed[0].raw_p = f64::NAN,
            7 => changed[0].raw_fdr = 0.9,
            _ => changed[0].request.odds *= 2.0,
        }
        assert_eq!(
            receive_native_tails(&family, &changed),
            Err(EnrichmentError::ExchangeMismatch)
        );
    }
}

#[test]
fn family_and_bh_reject_invalid_domains_without_dropping_terms() {
    let mapped = mapping();
    assert!(prepare_family(&mapped, &[]).is_err());
    let mut changed = sets();
    changed[0].id = changed[1].id.clone();
    assert!(prepare_family(&mapped, &changed).is_err());
    changed = sets();
    let duplicate = changed[0].genes[0].clone();
    changed[0].genes.push(duplicate);
    assert!(prepare_family(&mapped, &changed).is_err());
    changed = sets();
    changed[0].genes[0] = "bad".to_owned();
    assert!(prepare_family(&mapped, &changed).is_err());
    changed = sets();
    changed[0].genes = mapped.genes().iter().map(|g| g.id.clone()).collect();
    assert!(prepare_family(&mapped, &changed).is_err());
    assert!(prepare_family(&mapped, &sets()[3..]).is_err());
    assert!(adjust_bh(&[]).is_err());
    for value in [-0.1, 1.01, f64::INFINITY, f64::NAN] {
        assert!(adjust_bh(&[value]).is_err());
    }
    assert_eq!(adjust_bh(&[1.0, 1.0, 0.0]).unwrap(), vec![1.0, 1.0, 0.0]);
    assert_eq!(
        adjust_bh(&[0.05, 0.05, 0.05]).unwrap(),
        vec![0.05, 0.05, 0.05]
    );
    assert_eq!(format!("{}", EnrichmentError::WorkLimit), "WorkLimit");
}

#[test]
fn short_bias_series_and_undefined_odds_are_explicit() {
    let (mut probes, _, mut pairs) = inputs();
    probes.truncate(3);
    pairs.retain(|p| p.probe.as_str() <= "cg00000003" && p.gene != "20");
    let mapped = map_probes(
        &probes,
        &["cg00000001".to_owned()],
        &pairs,
        identity(Platform::Hm450),
        &[Feature::All],
    )
    .unwrap();
    assert!(
        prepare_family(
            &mapped,
            &[GeneSet {
                id: "zero-odds".to_owned(),
                genes: vec!["30".to_owned()],
            }]
        )
        .is_err()
    );
}

fn enumerate(red: usize, white: usize, draws: usize, odds: f64, q: usize) -> f64 {
    fn paths(red: usize, white: usize, draws: usize, odds: f64, q: usize, seen: usize) -> f64 {
        if draws == 0 {
            return if seen >= q { 1.0 } else { 0.0 };
        }
        let total = odds * red as f64 + white as f64;
        let r = if red > 0 {
            odds * red as f64 / total * paths(red - 1, white, draws - 1, odds, q, seen + 1)
        } else {
            0.0
        };
        let w = if white > 0 {
            white as f64 / total * paths(red, white - 1, draws - 1, odds, q, seen)
        } else {
            0.0
        };
        r + w
    }
    paths(red, white, draws, odds, q, 0)
}

#[test]
fn weighted_urn_matches_independent_small_sequence_enumeration() {
    for red in 1..=4 {
        for white in 1..=4 {
            for draws in 0..=red + white {
                for odds in [0.25, 0.5, 1.0, 2.0, 4.0] {
                    for q in 0..=red {
                        let actual = diagnostic_wallenius_tail(
                            &request(red, white, draws, odds, q),
                            100_000,
                        )
                        .unwrap();
                        close(actual, enumerate(red, white, draws, odds, q));
                    }
                }
            }
        }
    }
    close(
        diagnostic_wallenius_tail(&request(2, 2, 2, 1.0, 1), 100).unwrap(),
        5.0 / 6.0,
    );
    close(
        diagnostic_wallenius_tail(&request(1, 1, 1, 2.0, 1), 100).unwrap(),
        2.0 / 3.0,
    );
}

fn finite_null_rejection_mass(tails: &[f64], null_mass: &[f64], alpha: f64) -> f64 {
    assert_eq!(tails.len(), null_mass.len());
    tails
        .iter()
        .zip(null_mass)
        .filter(|(tail, _)| **tail <= alpha)
        .map(|(_, &mass)| mass)
        .sum()
}

#[test]
fn weighted_urn_is_monotone_and_discrete_null_tails_are_calibrated() {
    for odds in [0.1, 0.5, 1.0, 2.0, 10.0] {
        let tails: Vec<f64> = (0..=4)
            .map(|q| diagnostic_wallenius_tail(&request(4, 4, 4, odds, q), 1000).unwrap())
            .collect();
        for pair in tails.windows(2) {
            assert!(pair[0] >= pair[1]);
        }
        // The null distribution comes from independent ordered-draw paths.
        let null_mass: Vec<f64> = (0..=4)
            .map(|q| enumerate(4, 4, 4, odds, q) - enumerate(4, 4, 4, odds, q + 1))
            .collect();
        assert!(
            null_mass
                .iter()
                .all(|mass| mass.is_finite() && *mass >= 0.0)
        );
        close(null_mass.iter().sum(), 1.0);
        for alpha in [0.01, 0.05, 0.25, 0.5, 1.0] {
            let rejected = finite_null_rejection_mass(&tails, &null_mass, alpha);
            assert!(rejected <= alpha + 1e-12);
        }
    }
}

#[test]
fn discrete_null_calibration_rejects_wrong_monotone_tails() {
    // P(X=q) = choose(4,q) * choose(4,4-q) / choose(8,4).
    let null_mass = [1.0, 16.0, 36.0, 16.0, 1.0].map(|count| count / 70.0);
    let wrong_tails = [1.0, 0.001, 0.001, 0.001, 0.001];
    assert!(wrong_tails.windows(2).all(|pair| pair[0] >= pair[1]));
    let rejected = finite_null_rejection_mass(&wrong_tails, &null_mass, 0.05);
    close(rejected, 69.0 / 70.0);
    assert!(rejected > 0.05 + 1e-12);
}

#[test]
fn recurrence_bounds_invalid_inputs_and_underflow_are_rejected() {
    let base = request(4, 4, 4, 1.0, 2);
    assert_eq!(
        diagnostic_wallenius_tail(&base, 0),
        Err(EnrichmentError::WorkLimit)
    );
    assert_eq!(
        diagnostic_wallenius_tail(&request(2000, 2000, 1001, 1.0, 1), u64::MAX),
        Err(EnrichmentError::WorkLimit)
    );
    for mutation in 0..8 {
        let mut changed = base.clone();
        match mutation {
            0 => changed.odds = 0.0,
            1 => changed.odds = f64::INFINITY,
            2 => changed.fractional_de = f64::NAN,
            3 => changed.fractional_de = -1.0,
            4 => changed.fractional_de = 5.0,
            5 => changed.reported_de += 1,
            6 => changed.draws = 9,
            _ => changed.red = usize::MAX,
        }
        assert_eq!(
            diagnostic_wallenius_tail(&changed, 1000),
            Err(EnrichmentError::InvalidNumeric)
        );
    }
    assert_eq!(
        diagnostic_wallenius_tail(&request(10, 10, 10, 1e-300, 10), 1000),
        Err(EnrichmentError::NumericalFailure)
    );
}

#[test]
fn probability_weights_validate_axes_and_preserve_constant_series() {
    use meth_enrichment::estimate_probability_weights;
    assert!(estimate_probability_weights(&[], &[]).is_err());
    assert!(estimate_probability_weights(&[true], &[]).is_err());
    for bias in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert!(estimate_probability_weights(&[true], &[bias]).is_err());
    }
    for length in [1, 2, 3, 4, 5, 6, 7, 8, 9, 31, 32, 33] {
        let bias = vec![1.0; length];
        let zero = estimate_probability_weights(&vec![false; length], &bias).unwrap();
        assert!(zero.iter().all(|value| *value == 0.0));
        let one = estimate_probability_weights(&vec![true; length], &bias).unwrap();
        for value in one {
            close(value, 1.0);
        }
    }
}

#[test]
fn native_fdr_tolerance_never_overrides_a_decision_at_five_percent() {
    let family = prepare_family(&mapping(), &sets()).unwrap();
    // The three tested rows have increasing p-values. The first two
    // adjusted ranks are 3p and 3(0.2)/2. The zero-count row stays at 1.
    let cutoff = 0.05_f64;
    let p = cutoff / 3.0;
    for (raw, adjusted) in [(p, cutoff), (p.next_up(), cutoff.next_up())] {
        for reported in [cutoff.next_down(), cutoff, cutoff.next_up()] {
            let native: Vec<_> = family
                .requests()
                .zip([(raw, reported), (0.2, 0.3), (1.0, 1.0)])
                .map(|(request, (raw_p, raw_fdr))| NativeTail {
                    request: request.clone(),
                    raw_p,
                    raw_fdr,
                })
                .collect();
            let result = receive_native_tails(&family, &native);
            if (reported <= cutoff) != (adjusted <= cutoff) {
                assert_eq!(result, Err(EnrichmentError::ExchangeMismatch));
            } else {
                let rows = result.unwrap();
                assert_eq!(rows.len(), 3);
                assert_eq!(rows[0].raw_fdr.to_bits(), reported.to_bits());
                assert_eq!(rows[0].received_fdr.to_bits(), adjusted.to_bits());
            }
        }
    }
}
#[test]
fn draw_limit_applies_before_both_exact_tail_shortcuts() {
    // Exact endpoints need no transitions, but still require an admitted draw count.
    for (red, white, cutoff, expected) in [(1, 1000, 0, 1.0), (1002, 1, 1002, 0.0)] {
        assert_eq!(
            diagnostic_wallenius_tail(&request(red, white, 1000, 1.0, cutoff), 0),
            Ok(expected)
        );
        for budget in [0, u64::MAX] {
            assert_eq!(
                diagnostic_wallenius_tail(&request(red, white, 1001, 1.0, cutoff), budget),
                Err(EnrichmentError::WorkLimit)
            );
        }
    }
    assert_eq!(
        diagnostic_wallenius_tail(&request(1, 1, 1001, 1.0, 1), 0),
        Err(EnrichmentError::InvalidNumeric)
    );
}

#[test]
fn each_reachable_prior_state_spends_one_transition() {
    // With equal odds, the last of six balls is white half the time.
    // The five rows of prior states have widths 1, 2, 3, 4, 3.
    let balanced = request(3, 3, 5, 1.0, 3);
    // One red ball is in the first 1000 of 1001 places with probability
    // 1000/1001. The first row has one state and the next 999 have two.
    let single = request(1, 1000, 1000, 1.0, 1);
    for (urn, cost, expected) in [(balanced, 13, 0.5), (single, 1999, 1000.0 / 1001.0)] {
        assert_eq!(
            diagnostic_wallenius_tail(&urn, cost - 1),
            Err(EnrichmentError::WorkLimit)
        );
        for budget in [cost, cost + 1] {
            close(diagnostic_wallenius_tail(&urn, budget).unwrap(), expected);
        }
    }
}

#[test]
fn bh_matches_threshold_counts_on_complete_ordered_families() {
    // These dyadic probabilities make scaling by each nonzero input exact.
    // Use integer threshold counts independently of the sorted suffix algorithm.
    let grid = [0_u32, 1, 2, 4, 16, 64];
    for size in 1..=5 {
        for mut code in 0..grid.len().pow(size) {
            let units: Vec<_> = (0..size)
                .map(|_| {
                    let value = grid[code % grid.len()];
                    code /= grid.len();
                    value
                })
                .collect();
            let raw: Vec<_> = units.iter().map(|&v| f64::from(v) / 64.0).collect();
            let adjusted = adjust_bh(&raw).unwrap();
            assert_eq!(adjusted.len(), units.len());
            for (&value, result) in units.iter().zip(adjusted) {
                let (mut num, mut den) = (1, 1);
                for &cutoff in units.iter().filter(|&&v| v >= value) {
                    let rank = units.iter().filter(|&&v| v <= cutoff).count() as u32;
                    if size * cutoff * den < num * 64 * rank {
                        (num, den) = (size * cutoff, 64 * rank);
                    }
                }
                assert_eq!(result, f64::from(num) / f64::from(den), "{units:?}");
                assert_eq!(result <= 0.05, num * 20 <= den, "{units:?}");
            }
        }
    }
    // Rank four pulls both tied values below the 5% cutoff in the original order.
    let raw = [7., 1., 40., 8., 256., 7.].map(|v| v / 256.);
    let expected = [12., 6., 48., 12., 256., 12.].map(|v| v / 256.);
    assert_eq!(adjust_bh(&raw).unwrap(), expected);
}

#[test]
fn equal_probabilities_do_not_hide_an_incomplete_or_mislabelled_exchange() {
    let family = prepare_family(&mapping(), &sets()).unwrap();
    // Every nonempty subset has the same BH values. Only the request and
    // length checks can distinguish the malformed exchanges below.
    let native: Vec<_> = family
        .requests()
        .map(|request| NativeTail {
            request: request.clone(),
            raw_p: 1.0,
            raw_fdr: 1.0,
        })
        .collect();
    assert_eq!(native.len(), 3);
    assert!(receive_native_tails(&family, &native).is_ok());

    let reject = |rows: &[NativeTail]| {
        assert_eq!(
            receive_native_tails(&family, rows),
            Err(EnrichmentError::ExchangeMismatch)
        );
    };
    reject(&native[..2]);
    let mut extra = native.clone();
    extra.push(native[2].clone());
    reject(&extra);

    // Change just one field. In particular 1.25 still truncates to 1.
    let reject_change = |change: fn(&mut TailRequest)| {
        let mut changed = native.clone();
        change(&mut changed[0].request);
        reject(&changed);
    };
    reject_change(|row| row.set_id.push_str("-other"));
    reject_change(|row| row.red += 1);
    reject_change(|row| row.white += 1);
    reject_change(|row| row.fractional_de = 1.25);
}

#[test]
fn the_reported_count_truncates_fractional_overlap_before_the_urn_tail() {
    // A draw of two from three red and three white has probability
    // 1 - choose(3, 2) / choose(6, 2) = 4/5 of including at least one red.
    let mut urn = request(3, 3, 2, 1.0, 1);
    urn.fractional_de = 1.75;
    assert!(diagnostic_wallenius_tail(&urn, 3).is_ok_and(|p| (p - 0.8).abs() < 1e-12));
    urn.reported_de = 2;
    assert_eq!(
        diagnostic_wallenius_tail(&urn, 3),
        Err(EnrichmentError::InvalidNumeric)
    );
}
