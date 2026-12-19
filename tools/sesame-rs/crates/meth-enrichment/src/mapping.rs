// SPDX-License-Identifier: GPL-2.0-only
use crate::{EnrichmentError, clean_id, sum};
use std::collections::{BTreeMap, BTreeSet};

/// Native array identity; replicate suffixes are retained for EPIC v2.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Platform {
    Hm450,
    Epic,
    EpicV2,
}

/// Source metadata is supplied by the caller's hash-verified annotation exchange.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AnnotationIdentity {
    pub platform: Platform,
    pub genome_build: String,
    pub release: String,
}

/// Genomic restrictions apply to selected associations, not the tested universe.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Feature {
    All,
    Tss200,
    Tss1500,
    Body,
    FirstExon,
    Utr3,
    Utr5,
    ExonBoundary,
}

/// One original tested CpG, including absent and unmapped annotation cases.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Probe {
    pub id: String,
    pub annotation_present: bool,
}

/// Native flattened association, in source order; first duplicate pair wins.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AnnotationPair {
    pub probe: String,
    pub gene: String,
    pub group: String,
}

/// Every tested CpG receives a disposition, including zero-gene rows.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ProbeDisposition {
    AnnotationAbsent,
    Unmapped,
    OneGene,
    MultipleGenes,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProbeResult {
    pub id: String,
    pub selected: bool,
    pub genes: usize,
    pub disposition: ProbeDisposition,
}

/// Counts are aligned to the native lexicographic numeric Entrez-ID order.
#[derive(Clone, Debug, PartialEq)]
pub struct Gene {
    pub id: String,
    pub selected: bool,
    pub probe_frequency: usize,
    pub equivalent_cpg: f64,
    pub selected_fractional_count: f64,
}

/// Checked, immutable mapping; accessors cannot reorder the internal gene axis.
#[derive(Clone, Debug)]
pub struct Mapping {
    pub(crate) genes: Vec<Gene>,
    probes: Vec<ProbeResult>,
    annotation: AnnotationIdentity,
}

impl Mapping {
    pub fn genes(&self) -> &[Gene] {
        &self.genes
    }

    pub fn probes(&self) -> &[ProbeResult] {
        &self.probes
    }

    pub fn annotation(&self) -> &AnnotationIdentity {
        &self.annotation
    }
}

fn probe_id(id: &str, platform: Platform) -> bool {
    let bytes = id.as_bytes();
    bytes.len() >= 10
        && &bytes[..2] == b"cg"
        && bytes[2..10].iter().all(u8::is_ascii_digit)
        && match platform {
            Platform::Hm450 | Platform::Epic => bytes.len() == 10,
            Platform::EpicV2 => bytes[10..]
                .iter()
                .all(|c| c.is_ascii_alphanumeric() || *c == b'_'),
        }
}

fn feature_matches(group: &str, platform: Platform, features: &[Feature]) -> bool {
    features.iter().any(|feature| match feature {
        Feature::All => true,
        Feature::Tss200 => group == "TSS200",
        Feature::Tss1500 => group == "TSS1500",
        Feature::Body if platform == Platform::EpicV2 => group
            .strip_prefix("exon_")
            .and_then(|value| {
                if value.starts_with('0') || !value.bytes().all(|c| c.is_ascii_digit()) {
                    None
                } else {
                    value.parse::<usize>().ok()
                }
            })
            .is_some_and(|number| (2..=363).contains(&number)),
        Feature::Body => group == "Body",
        Feature::FirstExon if platform == Platform::EpicV2 => group == "exon_1",
        Feature::FirstExon => group == "1stExon",
        Feature::Utr3 if platform == Platform::EpicV2 => group == "3UTR",
        Feature::Utr3 => group == "3'UTR",
        Feature::Utr5 if platform == Platform::EpicV2 => group == "5UTR",
        Feature::Utr5 => group == "5'UTR",
        Feature::ExonBoundary => group == "ExonBnd",
    })
}

/// Map a complete declared CpG universe using an independently resolved annotation.
///
/// This does not resolve gene aliases or authenticate an annotation resource.
/// The caller must bind the native flattened pairs and metadata to their source
/// bytes. Duplicate input IDs are rejected. Duplicate annotation pairs retain
/// their first source occurrence, including its original genomic group.
pub fn map_probes(
    probes: &[Probe],
    selected: &[String],
    pairs: &[AnnotationPair],
    annotation: AnnotationIdentity,
    features: &[Feature],
) -> Result<Mapping, EnrichmentError> {
    if probes.is_empty() || selected.is_empty() || features.is_empty() {
        return Err(EnrichmentError::EmptyInput);
    }
    let expected_build = match annotation.platform {
        Platform::Hm450 | Platform::Epic => "hg19",
        Platform::EpicV2 => "hg38",
    };
    if annotation.genome_build != expected_build
        || !clean_id(&annotation.release)
        || (!features.contains(&Feature::All)
            && features.contains(&Feature::ExonBoundary)
            && annotation.platform != Platform::Epic)
    {
        return Err(EnrichmentError::IncompatibleAnnotation);
    }
    let mut probe_index = BTreeMap::new();
    for (index, probe) in probes.iter().enumerate() {
        if !probe_id(&probe.id, annotation.platform)
            || probe_index.insert(probe.id.as_str(), index).is_some()
        {
            return Err(EnrichmentError::InvalidIdentity);
        }
    }
    let mut selected_ids = BTreeSet::new();
    for id in selected {
        if !probe_index.contains_key(id.as_str()) || !selected_ids.insert(id.as_str()) {
            return Err(EnrichmentError::InvalidIdentity);
        }
    }
    let mut unique = BTreeSet::new();
    let mut retained = Vec::new();
    let mut multiplicity = vec![0_usize; probes.len()];
    for pair in pairs {
        if !probe_id(&pair.probe, annotation.platform)
            || pair.gene.is_empty()
            || !pair.gene.bytes().all(|c| c.is_ascii_digit())
            || !pair.group.is_ascii()
            || pair.group.bytes().any(|c| c.is_ascii_control())
        {
            return Err(EnrichmentError::InvalidIdentity);
        }
        if !unique.insert((pair.probe.as_str(), pair.gene.as_str())) {
            continue;
        }
        let Some(&index) = probe_index.get(pair.probe.as_str()) else {
            continue;
        };
        if !probes[index].annotation_present {
            return Err(EnrichmentError::IncompatibleAnnotation);
        }
        multiplicity[index] += 1;
        retained.push((index, pair));
    }
    let mut by_gene: BTreeMap<&str, Vec<(f64, bool)>> = BTreeMap::new();
    for (index, pair) in retained {
        let chosen = selected_ids.contains(pair.probe.as_str())
            && feature_matches(&pair.group, annotation.platform, features);
        by_gene
            .entry(pair.gene.as_str())
            .or_default()
            .push((1.0 / multiplicity[index] as f64, chosen));
    }
    let genes: Vec<Gene> = by_gene
        .into_iter()
        .map(|(id, rows)| {
            let fractional = sum(rows.iter().filter(|row| row.1).map(|row| row.0));
            Gene {
                id: id.to_owned(),
                selected: rows.iter().any(|row| row.1),
                probe_frequency: rows.len(),
                equivalent_cpg: sum(rows.iter().map(|row| row.0)),
                selected_fractional_count: fractional.min(1.0),
            }
        })
        .collect();
    if !genes.iter().any(|gene| gene.selected) {
        return Err(EnrichmentError::NoSelectedGenes);
    }
    let probes = probes
        .iter()
        .enumerate()
        .map(|(index, probe)| ProbeResult {
            id: probe.id.clone(),
            selected: selected_ids.contains(probe.id.as_str()),
            genes: multiplicity[index],
            disposition: match (probe.annotation_present, multiplicity[index]) {
                (false, _) => ProbeDisposition::AnnotationAbsent,
                (true, 0) => ProbeDisposition::Unmapped,
                (true, 1) => ProbeDisposition::OneGene,
                (true, _) => ProbeDisposition::MultipleGenes,
            },
        })
        .collect();
    Ok(Mapping {
        genes,
        probes,
        annotation,
    })
}
