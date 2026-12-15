//! SRS-10 observed-value projection through an explicit qualified probe map.
//!
//! This does not infer coordinates or build chains. The caller supplies exact
//! full source identities, the complete ordered target universe, and mapping
//! dispositions; suffix similarity alone is never evidence of equivalence.

use crate::ReplicateCollapseRule;
use meth_types::{
    AxesRef, CellFlags, ContractError, DenseRef, MethylationScale, ObservedValuesRef, ValueOrigin,
};
use std::collections::{HashMap, HashSet};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MappingDisposition {
    Matched,
    Unmapped,
    Ambiguous,
    CoordinateConflict,
    StrandConflict,
    ChannelConflict,
}

/// One record per full source ID in original order; candidates use target IDs.
#[derive(Debug, Clone, Copy)]
pub struct ProbeMappingRow<'a> {
    pub source_id: &'a str,
    pub targets: &'a [String],
    pub disposition: MappingDisposition,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MappingError {
    Contract(ContractError),
    SourceOrder,
    InvalidTargets,
    UnknownTarget,
    DuplicateTarget,
    NumericalRange,
    ScaleMismatch,
}

/// Select the first mapped source row in original order, including missingness.
/// Unlike `ReplicateCollapseRule::FirstSource`, this does not search later rows
/// for an eligible finite observation. All mapping and protected-status holds
/// still apply, including holds on an unselected source row.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FirstSourceRowIncludingMissing;

#[derive(Clone, Copy, PartialEq, Eq)]
enum SelectionPolicy {
    FirstFinite,
    MeanObserved,
    FirstSourceRow,
}

/// Explicit, auditable map. It contains no observed values or scientific gate.
#[derive(Debug)]
pub struct MappingPlan<'a> {
    source_ids: &'a [String],
    target_ids: &'a [String],
    target_sources: Vec<Vec<usize>>,
    dispositions: Vec<MappingDisposition>,
}

impl<'a> MappingPlan<'a> {
    pub fn try_new(
        source_ids: &'a [String],
        target_ids: &'a [String],
        rows: &[ProbeMappingRow<'_>],
    ) -> Result<Self, MappingError> {
        AxesRef::try_new(source_ids, target_ids).map_err(MappingError::Contract)?;
        if rows.len() != source_ids.len()
            || rows
                .iter()
                .zip(source_ids)
                .any(|(row, id)| row.source_id != id)
        {
            return Err(MappingError::SourceOrder);
        }
        let target_index: HashMap<&str, usize> = target_ids
            .iter()
            .enumerate()
            .map(|(index, id)| (id.as_str(), index))
            .collect();
        let mut target_sources = vec![Vec::new(); target_ids.len()];
        let mut dispositions = Vec::with_capacity(rows.len());
        for (source, row) in rows.iter().enumerate() {
            let valid = match row.disposition {
                MappingDisposition::Unmapped => row.targets.is_empty(),
                MappingDisposition::Ambiguous => row.targets.len() > 1,
                _ => row.targets.len() == 1,
            };
            if !valid {
                return Err(MappingError::InvalidTargets);
            }
            let mut seen = HashSet::with_capacity(row.targets.len());
            for target in row.targets {
                if !seen.insert(target) {
                    return Err(MappingError::DuplicateTarget);
                }
                let index = *target_index
                    .get(target.as_str())
                    .ok_or(MappingError::UnknownTarget)?;
                target_sources[index].push(source);
            }
            dispositions.push(row.disposition);
        }
        Ok(Self {
            source_ids,
            target_ids,
            target_sources,
            dispositions,
        })
    }

    /// Preserve target order and full source lineage. `FirstSource` selects the
    /// first eligible finite observation; `MeanObserved` averages eligible
    /// finite observations. Missing replicates may be omitted; QC, ambiguity or
    /// suspected structural-loss flags hold a target. No target without an
    /// eligible observation receives a synthetic value.
    pub fn apply(
        &self,
        observations: &ObservedValuesRef<'_>,
        rule: ReplicateCollapseRule,
    ) -> Result<MappedValues, MappingError> {
        let policy = match rule {
            ReplicateCollapseRule::FirstSource => SelectionPolicy::FirstFinite,
            ReplicateCollapseRule::MeanObserved => SelectionPolicy::MeanObserved,
        };
        self.apply_with_policy(observations, rule, policy)
    }

    /// Preserve the first source row, even when a later replicate is finite.
    /// A missing or analysis-held first cell stays missing. The full source
    /// status union, source order, target universe and protected holds remain
    /// available exactly as with `apply`. The result's rule marker distinguishes
    /// this selection from the existing first-finite `FirstSource` rule.
    pub fn apply_first_source_row_including_missing(
        &self,
        observations: &ObservedValuesRef<'_>,
    ) -> Result<MappedValues<FirstSourceRowIncludingMissing>, MappingError> {
        self.apply_with_policy(
            observations,
            FirstSourceRowIncludingMissing,
            SelectionPolicy::FirstSourceRow,
        )
    }

    fn apply_with_policy<Rule>(
        &self,
        observations: &ObservedValuesRef<'_>,
        rule: Rule,
        policy: SelectionPolicy,
    ) -> Result<MappedValues<Rule>, MappingError> {
        if observations.values().axes().feature_ids() != self.source_ids {
            return Err(MappingError::SourceOrder);
        }
        let assays = observations.values().axes().assay_ids();
        let size = self
            .target_ids
            .len()
            .checked_mul(assays.len())
            .ok_or(MappingError::Contract(ContractError::Shape))?;
        let mut values = Vec::with_capacity(size);
        let mut flags = Vec::with_capacity(size);
        let mut source_status_union = Vec::with_capacity(size);
        let mut contributing_counts = Vec::with_capacity(size);
        let protected = CellFlags::QC_HELD
            .union(CellFlags::MAPPING_AMBIGUOUS)
            .union(CellFlags::SUSPECTED_STRUCTURAL_LOSS);
        for assay in 0..assays.len() {
            for members in &self.target_sources {
                let mut source_flags = CellFlags::empty();
                let mut mapping_held = false;
                let mut first = None;
                let mut sum = 0.0;
                let mut count = 0;
                for (position, &source) in members.iter().enumerate() {
                    let status = *observations.flags().get(source, assay).unwrap();
                    source_flags = source_flags.union(status);
                    if self.dispositions[source] != MappingDisposition::Matched {
                        mapping_held = true;
                        continue;
                    }
                    let value = observations.analysis_value(source, assay).unwrap();
                    let selected = policy != SelectionPolicy::FirstSourceRow || position == 0;
                    if selected && value.is_finite() {
                        if first.is_none() {
                            first = Some(value);
                        }
                        if policy == SelectionPolicy::MeanObserved {
                            sum += value;
                            if !sum.is_finite() {
                                return Err(MappingError::NumericalRange);
                            }
                        }
                        count += 1;
                    }
                }
                source_status_union.push(source_flags);
                let (value, status, contributors) = if mapping_held {
                    (
                        f64::NAN,
                        source_flags.union(CellFlags::MAPPING_AMBIGUOUS),
                        0,
                    )
                } else if source_flags.intersects(protected) {
                    (f64::NAN, source_flags, 0)
                } else if let Some(value) = first {
                    let collapsed = match policy {
                        SelectionPolicy::FirstFinite | SelectionPolicy::FirstSourceRow => value,
                        SelectionPolicy::MeanObserved => sum / count as f64,
                    };
                    let derived = source_flags.intersects(CellFlags::DERIVED_NORMALIZATION);
                    let status = if derived {
                        CellFlags::MEASURED.union(CellFlags::DERIVED_NORMALIZATION)
                    } else {
                        CellFlags::MEASURED
                    };
                    (
                        collapsed,
                        status,
                        if policy == SelectionPolicy::MeanObserved {
                            count
                        } else {
                            1
                        },
                    )
                } else {
                    let status = if members.is_empty() {
                        CellFlags::PROBE_ABSENT
                    } else {
                        source_flags.union(CellFlags::SIGNAL_MISSING)
                    };
                    (f64::NAN, status, 0)
                };
                values.push(value);
                flags.push(status);
                contributing_counts.push(contributors);
            }
        }
        Ok(MappedValues {
            source_ids: self.source_ids.to_vec(),
            target_ids: self.target_ids.to_vec(),
            assay_ids: assays.to_vec(),
            target_sources: self.target_sources.clone(),
            dispositions: self.dispositions.clone(),
            values,
            flags,
            source_status_union,
            contributing_counts,
            scale: observations.scale(),
            origin: observations.origin(),
            rule,
        })
    }
}

/// A separate derived projection. Original source IDs and per-cell reason union
/// are retained even when a usable replicate supplies the mapped observation.
/// `origin` records the source preprocessing stage; `rule` separately records
/// the projection. A mean is an observed aggregate, not an individual raw cell.
/// The default rule type preserves the existing `apply` result. First-row
/// selection uses the explicit `FirstSourceRowIncludingMissing` marker instead.
#[derive(Debug)]
pub struct MappedValues<Rule = ReplicateCollapseRule> {
    pub source_ids: Vec<String>,
    pub target_ids: Vec<String>,
    pub assay_ids: Vec<String>,
    pub target_sources: Vec<Vec<usize>>,
    pub dispositions: Vec<MappingDisposition>,
    pub values: Vec<f64>,
    pub flags: Vec<CellFlags>,
    pub source_status_union: Vec<CellFlags>,
    pub contributing_counts: Vec<usize>,
    pub scale: MethylationScale,
    pub origin: ValueOrigin,
    pub rule: Rule,
}

impl<Rule> MappedValues<Rule> {
    pub fn observed_view(&self) -> Result<ObservedValuesRef<'_>, meth_types::ObservationError> {
        let axes = AxesRef::try_new(&self.target_ids, &self.assay_ids)
            .map_err(meth_types::ObservationError::Contract)?;
        let values = DenseRef::try_new(&self.values, axes)
            .map_err(meth_types::ObservationError::Contract)?;
        let flags =
            DenseRef::try_new(&self.flags, axes).map_err(meth_types::ObservationError::Contract)?;
        ObservedValuesRef::try_new(values, flags, self.scale, self.origin)
    }
}

/// A common declared locus, with measured counts kept separate from membership.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CommonLocus {
    pub target_id: String,
    pub left_index: usize,
    pub right_index: usize,
    pub left_observed_assays: usize,
    pub right_observed_assays: usize,
}

/// Exact-ID intersection in left-target order, including entirely held loci.
/// This does not freeze or select a scientific testing family.
pub fn common_locus_pairs(
    left: &ObservedValuesRef<'_>,
    right: &ObservedValuesRef<'_>,
) -> Result<Vec<CommonLocus>, MappingError> {
    if left.scale() != right.scale() {
        return Err(MappingError::ScaleMismatch);
    }
    let right_axes = right.values().axes();
    let right_index: HashMap<&str, usize> = right_axes
        .feature_ids()
        .iter()
        .enumerate()
        .map(|(index, id)| (id.as_str(), index))
        .collect();
    let mut pairs = Vec::new();
    for (left_index, id) in left.values().axes().feature_ids().iter().enumerate() {
        if let Some(&right_index) = right_index.get(id.as_str()) {
            let count = |view: &ObservedValuesRef<'_>, row: usize| {
                (0..view.values().axes().assay_ids().len())
                    .filter(|&col| view.analysis_value(row, col).unwrap().is_finite())
                    .count()
            };
            pairs.push(CommonLocus {
                target_id: id.clone(),
                left_index,
                right_index,
                left_observed_assays: count(left, left_index),
                right_observed_assays: count(right, right_index),
            });
        }
    }
    Ok(pairs)
}
