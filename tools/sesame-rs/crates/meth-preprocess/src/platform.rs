//! EPIC / EPICv2 platform metadata and replicate-collapse helpers (SRS-08).
//!
//! Separates canonical locus prefixes from EPICv2 replicate suffixes while
//! preserving original probe identifiers, channel-conflict diagnostics, and
//! explicit `f64::NAN` for unmeasured loci without synthetic imputation.

use crate::PreprocessError;
use meth_io::ProbeChannel;
use meth_types::ContractError;
use std::collections::{HashMap, HashSet};

/// Supported Illumina Infinium DNA methylation array platforms.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ArrayPlatform {
    /// HumanMethylation450 BeadChip.
    Hm450,
    /// MethylationEPIC v1.0 BeadChip.
    Epic,
    /// MethylationEPIC v2.0 BeadChip (supports replicate probe suffixes).
    EpicV2,
}

impl ArrayPlatform {
    /// Canonical SeSAMe platform identifier.
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Hm450 => "HM450",
            Self::Epic => "EPIC",
            Self::EpicV2 => "EPICv2",
        }
    }

    /// Returns `true` when the platform includes EPICv2 replicate suffixes.
    pub const fn has_replicate_probes(self) -> bool {
        matches!(self, Self::EpicV2)
    }
}

/// Rule controlling how replicate probes sharing a canonical locus collapse.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReplicateCollapseRule {
    /// Select the first finite value in input probe order (`f64::NAN` if none).
    FirstSource,
    /// Compute the arithmetic mean of finite values (`f64::NAN` if none).
    /// Reject an unrepresentable finite sum instead of emitting infinity.
    MeanObserved,
}

/// Audit summary emitted by [`collapse_replicates`].
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct CollapseAuditSummary {
    pub input_probes: usize,
    pub canonical_loci: usize,
    pub duplicate_groups: usize,
    pub unmeasured_loci: usize,
    pub conflicting_channel_groups: usize,
}

fn is_epicv2_replicate_tag(suffix: &str) -> bool {
    let bytes = suffix.as_bytes();
    bytes.len() >= 3
        && matches!(bytes[0], b'T' | b'B')
        && matches!(bytes[1], b'C' | b'O')
        && bytes[2..].iter().all(u8::is_ascii_digit)
}

/// Split an EPICv2 probe identifier into `(canonical_locus, replicate_suffix)`.
///
/// Recognizes standard Illumina EPICv2 replicate suffixes matching
/// `[TB][CO][0-9]+` after `_` (for example `"cg00000029_TC21"` ->
/// `("cg00000029", Some("TC21"))`). Identifiers without a non-empty prefix and
/// replicate suffix are returned intact as `(probe_id, None)`.
pub fn parse_epicv2_prefix(probe_id: &str) -> (&str, Option<&str>) {
    if let Some((prefix, suffix)) = probe_id.rsplit_once('_')
        && !prefix.is_empty()
        && is_epicv2_replicate_tag(suffix)
    {
        return (prefix, Some(suffix));
    }
    (probe_id, None)
}

struct LocusGroup<'a> {
    prefix: &'a str,
    count: usize,
    first_channel: ProbeChannel,
    channel_conflict: bool,
    first_finite: Option<f64>,
    finite_sum: f64,
    finite_count: usize,
}

/// Collapse EPIC/EPICv2 replicate probe values to canonical loci.
///
/// Preserves deterministic first-seen order of canonical locus prefixes,
/// records replicate, channel-conflict, and unmeasured audit counts, and
/// emits `f64::NAN` when no replicate in a locus group has a finite
/// observation (never imputing synthetic values). Fails closed on slice
/// length mismatches, blank or repeated full probe identifiers, blank canonical
/// loci, or an unrepresentable sum under `MeanObserved`. Different replicate suffixes
/// under the same canonical prefix remain distinct source probes.
pub fn collapse_replicates(
    probe_ids: &[String],
    channels: &[ProbeChannel],
    values: &[f64],
    rule: ReplicateCollapseRule,
) -> Result<(Vec<String>, Vec<f64>, CollapseAuditSummary), PreprocessError> {
    if probe_ids.len() != channels.len() {
        return Err(PreprocessError::MaskLengthMismatch {
            expected: probe_ids.len(),
            actual: channels.len(),
        });
    }
    if probe_ids.len() != values.len() {
        return Err(PreprocessError::MaskLengthMismatch {
            expected: probe_ids.len(),
            actual: values.len(),
        });
    }
    if probe_ids.iter().any(|id| id.trim().is_empty()) {
        return Err(PreprocessError::BlankProbeId);
    }
    let mut source_ids = HashSet::with_capacity(probe_ids.len());
    if probe_ids.iter().any(|id| !source_ids.insert(id)) {
        return Err(PreprocessError::Contract(ContractError::DuplicateId));
    }

    let mut groups: Vec<LocusGroup<'_>> = Vec::with_capacity(probe_ids.len());
    let mut index_by_prefix: HashMap<&str, usize> = HashMap::with_capacity(probe_ids.len());

    for ((probe_id, &channel), &value) in probe_ids.iter().zip(channels).zip(values) {
        let (prefix, suffix) = parse_epicv2_prefix(probe_id);
        if suffix.is_some() && prefix.trim().is_empty() {
            return Err(PreprocessError::BlankProbeId);
        }
        let idx = if let Some(&existing) = index_by_prefix.get(prefix) {
            existing
        } else {
            let new_idx = groups.len();
            index_by_prefix.insert(prefix, new_idx);
            groups.push(LocusGroup {
                prefix,
                count: 0,
                first_channel: channel,
                channel_conflict: false,
                first_finite: None,
                finite_sum: 0.0,
                finite_count: 0,
            });
            new_idx
        };

        let group = &mut groups[idx];
        group.count += 1;
        if channel != group.first_channel {
            group.channel_conflict = true;
        }
        if value.is_finite() {
            if group.first_finite.is_none() {
                group.first_finite = Some(value);
            }
            if rule == ReplicateCollapseRule::MeanObserved {
                let sum = group.finite_sum + value;
                if !sum.is_finite() {
                    return Err(PreprocessError::ReplicateSumOverflow);
                }
                group.finite_sum = sum;
            }
            group.finite_count += 1;
        }
    }

    let mut out_loci = Vec::with_capacity(groups.len());
    let mut out_values = Vec::with_capacity(groups.len());
    let mut duplicate_groups = 0usize;
    let mut unmeasured_loci = 0usize;
    let mut conflicting_channel_groups = 0usize;

    for group in groups {
        if group.count > 1 {
            duplicate_groups += 1;
        }
        if group.channel_conflict {
            conflicting_channel_groups += 1;
        }
        let collapsed = match (rule, group.first_finite) {
            (ReplicateCollapseRule::FirstSource, Some(first)) => first,
            (ReplicateCollapseRule::MeanObserved, Some(_)) => {
                group.finite_sum / (group.finite_count as f64)
            }
            (_, None) => {
                unmeasured_loci += 1;
                f64::NAN
            }
        };
        out_loci.push(group.prefix.to_string());
        out_values.push(collapsed);
    }

    let summary = CollapseAuditSummary {
        input_probes: probe_ids.len(),
        canonical_loci: out_loci.len(),
        duplicate_groups,
        unmeasured_loci,
        conflicting_channel_groups,
    };

    Ok((out_loci, out_values, summary))
}
