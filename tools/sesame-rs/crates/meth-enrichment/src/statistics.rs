// SPDX-License-Identifier: GPL-2.0-only
use crate::{EnrichmentError, Mapping, NATIVE_TOLERANCE, clean_id, near, sum};
use std::collections::{BTreeMap, BTreeSet};

/// One prespecified gene set. Duplicate members are rejected, not silently changed.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct GeneSet {
    pub id: String,
    pub genes: Vec<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SetDisposition {
    Tested,
    NoGeneInUniverse,
}

/// Exact native tail arguments, before fractional count coercion.
#[derive(Clone, Debug, PartialEq)]
pub struct TailRequest {
    pub set_id: String,
    pub red: usize,
    pub white: usize,
    pub draws: usize,
    pub fractional_de: f64,
    pub reported_de: usize,
    pub odds: f64,
}

/// Every input set remains accounted for, including those outside the universe.
#[derive(Clone, Debug, PartialEq)]
pub struct SetSummary {
    pub id: String,
    pub source_genes: usize,
    pub eligible_genes: usize,
    pub disposition: SetDisposition,
    pub pwf_inside: Option<f64>,
    pub pwf_outside: Option<f64>,
    pub request: Option<TailRequest>,
}

/// A whole prespecified collection; BH is never applied to a filtered result list.
#[derive(Clone, Debug)]
pub struct Family {
    sets: Vec<SetSummary>,
    pwf: Vec<f64>,
}

impl Family {
    pub fn sets(&self) -> &[SetSummary] {
        &self.sets
    }

    pub fn pwf(&self) -> &[f64] {
        &self.pwf
    }

    pub fn requests(&self) -> impl Iterator<Item = &TailRequest> {
        self.sets.iter().filter_map(|set| set.request.as_ref())
    }
}

/// Original native raw probability and complete-family BH, with explicit arguments.
#[derive(Clone, Debug, PartialEq)]
pub struct NativeTail {
    pub request: TailRequest,
    pub raw_p: f64,
    pub raw_fdr: f64,
}

/// Both the original native result and narrowly qualified received result survive.
#[derive(Clone, Debug, PartialEq)]
pub struct EnrichmentRow {
    pub request: TailRequest,
    pub raw_p: f64,
    pub raw_fdr: f64,
    pub received_p: f64,
    pub received_fdr: f64,
}

/// Native tricube probability weights, in the original gene-universe order.
///
/// Stable ties follow that order. Bias must be the positive finite equivalent
/// CpG count for every gene; this function never invents or removes a gene.
pub fn estimate_probability_weights(
    selected: &[bool],
    bias: &[f64],
) -> Result<Vec<f64>, EnrichmentError> {
    if selected.is_empty() {
        return Err(EnrichmentError::EmptyInput);
    }
    if selected.len() != bias.len() {
        return Err(EnrichmentError::ExchangeMismatch);
    }
    if bias.iter().any(|value| !value.is_finite() || *value <= 0.0) {
        return Err(EnrichmentError::InvalidNumeric);
    }
    let count = selected.len();
    let mut order: Vec<usize> = (0..count).collect();
    order.sort_by(|&a, &b| {
        bias[a]
            .total_cmp(&bias[b])
            .then(a.cmp(&b))
    });
    let mut half = count / 4;
    let mut width = 2 * half + 1;
    if width > count {
        width -= 2;
        half = half.saturating_sub(1);
    }
    let values: Vec<f64> = order
        .iter()
        .map(|&index| if selected[index] { 1.0 } else { 0.0 })
        .collect();
    if half == 0 {
        let mut result = vec![0.0; count];
        for (&index, &value) in order.iter().zip(&values) {
            result[index] = value;
        }
        return Ok(result);
    }
    let mut weights: Vec<f64> = (0..width)
        .map(|index| {
            let u = (-1.0 + 2.0 * index as f64 / (width - 1) as f64) * width as f64
                / (width + 1) as f64;
            (1.0 - u.abs().powi(3)).powi(3)
        })
        .collect();
    let total = sum(weights.iter().copied());
    for weight in &mut weights {
        *weight /= total;
    }
    let mut cumulative = Vec::with_capacity(width);
    let mut value = 0.0;
    for &weight in &weights {
        value += weight;
        cumulative.push(value);
    }
    let mut result = vec![0.0; count];
    for (position, &index) in order.iter().enumerate() {
        let average = sum(weights.iter().enumerate().filter_map(|(offset, &weight)| {
            let source = position + half;
            source
                .checked_sub(offset)
                .filter(|&source| source < count)
                .map(|source| weight * values[source])
        }));
        let boundary = if position < half {
            cumulative[width - half - 1 + position]
        } else if position >= count - half {
            cumulative[width - 2 - (position - (count - half))]
        } else {
            1.0
        };
        result[index] = average / boundary;
    }
    Ok(result)
}

/// Compute mapping-dependent PWF and each set's unchanged native tail arguments.
///
/// The current supported option tuple is prior.prob=TRUE, equiv.cpg=TRUE and
/// fract.counts=TRUE. Native annotation flattening is supplied to map_probes.
/// Undefined whole-universe sets, zero outside weight and incompatible members
/// fail the complete exchange; no set is removed because of its result.
pub fn prepare_family(
    mapping: &Mapping,
    sets: &[GeneSet],
) -> Result<Family, EnrichmentError> {
    if sets.is_empty() {
        return Err(EnrichmentError::EmptyInput);
    }
    let selected: Vec<bool> = mapping.genes.iter().map(|gene| gene.selected).collect();
    let bias: Vec<f64> = mapping.genes.iter().map(|gene| gene.equivalent_cpg).collect();
    let pwf = estimate_probability_weights(&selected, &bias)?;
    if pwf.iter().any(|p| !p.is_finite() || *p < 0.0 || *p > 1.0 + NATIVE_TOLERANCE) {
        return Err(EnrichmentError::InvalidNumeric);
    }
    let genes: BTreeMap<&str, usize> = mapping
        .genes
        .iter()
        .enumerate()
        .map(|(index, gene)| (gene.id.as_str(), index))
        .collect();
    let draws = mapping.genes.iter().filter(|gene| gene.selected).count();
    let mut ids = BTreeSet::new();
    let mut results = Vec::with_capacity(sets.len());
    for set in sets {
        if !clean_id(&set.id) || !ids.insert(set.id.as_str()) {
            return Err(EnrichmentError::InvalidIdentity);
        }
        let mut source_members = BTreeSet::new();
        let mut inside = BTreeSet::new();
        for id in &set.genes {
            if id.is_empty()
                || !id.bytes().all(|c| c.is_ascii_digit())
                || !source_members.insert(id.as_str())
            {
                return Err(EnrichmentError::InvalidIdentity);
            }
            if let Some(&index) = genes.get(id.as_str()) {
                inside.insert(index);
            }
        }
        let size = inside.len();
        if size == 0 {
            results.push(SetSummary {
                id: set.id.clone(),
                source_genes: set.genes.len(),
                eligible_genes: 0,
                disposition: SetDisposition::NoGeneInUniverse,
                pwf_inside: None,
                pwf_outside: None,
                request: None,
            });
            continue;
        }
        if size == genes.len() {
            return Err(EnrichmentError::InvalidNumeric);
        }
        let fractional = sum(
            inside
                .iter()
                .map(|&index| mapping.genes[index].selected_fractional_count),
        );
        let pwf_inside = sum(inside.iter().map(|&index| pwf[index])) / size as f64;
        let pwf_outside = sum(
            pwf.iter()
                .enumerate()
                .filter(|(index, _)| !inside.contains(index))
                .map(|(_, p)| *p),
        ) / (genes.len() - size) as f64;
        let odds = pwf_inside / pwf_outside;
        if !odds.is_finite()
            || odds <= 0.0
            || !fractional.is_finite()
            || fractional < 0.0
            || fractional > size as f64
        {
            return Err(EnrichmentError::InvalidNumeric);
        }
        results.push(SetSummary {
            id: set.id.clone(),
            source_genes: set.genes.len(),
            eligible_genes: size,
            disposition: SetDisposition::Tested,
            pwf_inside: Some(pwf_inside),
            pwf_outside: Some(pwf_outside),
            request: Some(TailRequest {
                set_id: set.id.clone(),
                red: size,
                white: genes.len() - size,
                draws,
                fractional_de: fractional,
                reported_de: fractional.floor() as usize,
                odds,
            }),
        });
    }
    if results.iter().all(|set| set.request.is_none()) {
        return Err(EnrichmentError::EmptyInput);
    }
    Ok(Family { sets: results, pwf })
}

fn bh(values: &[f64]) -> Vec<f64> {
    let mut order: Vec<usize> = (0..values.len()).collect();
    order.sort_by(|&a, &b| values[a].total_cmp(&values[b]).then(a.cmp(&b)));
    let mut result = vec![0.0; values.len()];
    let mut previous: f64 = 1.0;
    for rank in (0..order.len()).rev() {
        let index = order[rank];
        previous = previous.min(values.len() as f64 / (rank + 1) as f64 * values[index]);
        result[index] = previous;
    }
    result
}

/// Benjamini-Hochberg adjustment on one complete finite probability family.
pub fn adjust_bh(values: &[f64]) -> Result<Vec<f64>, EnrichmentError> {
    if values.is_empty() {
        return Err(EnrichmentError::EmptyInput);
    }
    if values.iter().any(|p| !p.is_finite() || !(0.0..=1.0).contains(p)) {
        return Err(EnrichmentError::InvalidNumeric);
    }
    Ok(bh(values))
}

fn same_request(a: &TailRequest, b: &TailRequest) -> bool {
    a.set_id == b.set_id
        && a.red == b.red
        && a.white == b.white
        && a.draws == b.draws
        && a.reported_de == b.reported_de
        && near(a.fractional_de, b.fractional_de)
        && near(a.odds, b.odds)
}

/// Receive the original native tails without changing their approximation.
///
/// Rows must cover the complete tested family in its original order. Native
/// raw BH must independently agree. Only a corroborated reported DE=0 tail
/// within 1e-12 of one is replaced by the exact inclusive boundary; every
/// nonzero-count raw probability is preserved bit for bit.
pub fn receive_native_tails(
    family: &Family,
    native: &[NativeTail],
) -> Result<Vec<EnrichmentRow>, EnrichmentError> {
    let requests: Vec<&TailRequest> = family.requests().collect();
    if native.len() != requests.len() || native.is_empty() {
        return Err(EnrichmentError::ExchangeMismatch);
    }
    for (request, row) in requests.iter().zip(native) {
        if !same_request(request, &row.request)
            || !row.raw_p.is_finite()
            || !row.raw_fdr.is_finite()
            || !(0.0..=1.0).contains(&row.raw_fdr)
            || (request.reported_de == 0 && (row.raw_p - 1.0).abs() > NATIVE_TOLERANCE)
            || (request.reported_de > 0 && !(0.0..=1.0).contains(&row.raw_p))
        {
            return Err(EnrichmentError::ExchangeMismatch);
        }
    }
    let raw_bh = bh(&native.iter().map(|row| row.raw_p).collect::<Vec<_>>());
    if native.iter().zip(&raw_bh).any(|(row, &adjusted)| {
        !near(row.raw_fdr, adjusted) || (row.raw_fdr <= 0.05) != (adjusted <= 0.05)
    }) {
        return Err(EnrichmentError::ExchangeMismatch);
    }
    let probabilities: Vec<f64> = native
        .iter()
        .map(|row| {
            if row.request.reported_de == 0 {
                1.0
            } else {
                row.raw_p
            }
        })
        .collect();
    let received = adjust_bh(&probabilities)?;
    native
        .iter()
        .zip(probabilities)
        .zip(received)
        .map(|((row, received_p), received_fdr)| {
            if !near(row.raw_fdr, received_fdr)
                || (row.raw_fdr <= 0.05) != (received_fdr <= 0.05)
            {
                return Err(EnrichmentError::ExchangeMismatch);
            }
            Ok(EnrichmentRow {
                request: row.request.clone(),
                raw_p: row.raw_p,
                raw_fdr: row.raw_fdr,
                received_p,
                received_fdr,
            })
        })
        .collect()
}

/// Independently enumerate a two-colour weighted urn's inclusive tail.
///
/// This safe-Rust recurrence is a bounded mathematical diagnostic, not an
/// automatic substitute for BiasedUrn's approximation or its zero fallback.
/// The request's reported integer DE is used, preserving native coercion.
/// At most 1000 draws are admitted. Each reachable prior state consumes one
/// unit from max_transitions before memory is allocated.
/// Underflow of an interior positive tail is an explicit failure.
pub fn diagnostic_wallenius_tail(
    request: &TailRequest,
    max_transitions: u64,
) -> Result<f64, EnrichmentError> {
    let total = request
        .red
        .checked_add(request.white)
        .ok_or(EnrichmentError::InvalidNumeric)?;
    if total > i32::MAX as usize
        || request.draws > total
        || !request.odds.is_finite()
        || request.odds <= 0.0
        || !request.fractional_de.is_finite()
        || request.fractional_de < 0.0
        || request.fractional_de > request.red as f64
        || request.fractional_de.floor() as usize != request.reported_de
    {
        return Err(EnrichmentError::InvalidNumeric);
    }
    let lower = request.draws.saturating_sub(request.white);
    let upper = request.draws.min(request.red);
    if request.reported_de <= lower {
        return Ok(1.0);
    }
    if request.reported_de > upper {
        return Ok(0.0);
    }
    if request.draws > 1000 {
        return Err(EnrichmentError::WorkLimit);
    }
    let mut transitions = 0_u64;
    for drawn in 0..request.draws {
        transitions = transitions
            .checked_add((drawn.min(request.red) - drawn.saturating_sub(request.white) + 1) as u64)
            .ok_or(EnrichmentError::WorkLimit)?;
        if transitions > max_transitions {
            return Err(EnrichmentError::WorkLimit);
        }
    }
    let mut distribution = vec![0.0; upper + 1];
    let mut next = vec![0.0; upper + 1];
    distribution[0] = 1.0;
    for drawn in 0..request.draws {
        next.fill(0.0);
        for red_drawn in drawn.saturating_sub(request.white)..=drawn.min(request.red) {
            let red = (request.red - red_drawn) as f64;
            let white = (request.white - (drawn - red_drawn)) as f64;
            let probability = if red == 0.0 {
                0.0
            } else if white == 0.0 {
                1.0
            } else if request.odds > 1.0 {
                red / (red + white / request.odds)
            } else {
                request.odds * red / (request.odds * red + white)
            };
            next[red_drawn] += distribution[red_drawn] * (1.0 - probability);
            if red_drawn < upper {
                next[red_drawn + 1] += distribution[red_drawn] * probability;
            }
        }
        std::mem::swap(&mut distribution, &mut next);
    }
    let mass = sum(distribution.iter().copied());
    let tail = sum(distribution[request.reported_de..].iter().copied());
    if !mass.is_finite()
        || (mass - 1.0).abs() > 1e-10
        || !tail.is_finite()
        || !(0.0..=1.0).contains(&tail)
        || tail == 0.0
    {
        return Err(EnrichmentError::NumericalFailure);
    }
    Ok(tail)
}
