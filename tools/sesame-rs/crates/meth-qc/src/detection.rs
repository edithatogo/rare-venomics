// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 Rare-Venomics contributors.
// MethylAid 1.44.0 R/util.R detectionP adaptation; see NOTICE.md.

//! Native MethylAid negative-control detection for raw, integer intensities.
//!
//! This preserves the native zero-to-missing policy, per-channel medians and
//! MADs, complete locus denominator, and literal `1 - pnorm` arithmetic.
//! The two Type-I signals share one background; Type-II sums the channels.
//! Sample, address and manifest identity are the array adapter's responsibility.

use crate::{DETECTION_THRESHOLD, DetectionCounts, normal};
use std::error::Error;
use std::fmt::{Display, Formatter};

/// Explicit resource bounds; these are not platform or scientific admission.
pub const MAX_DETECTION_LOCI: usize = 1_500_000;
pub const MAX_NEGATIVE_CONTROLS: usize = 65_536;

/// Native probe design and its in-band signal channel.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DetectionDesign {
    TypeIRed,
    TypeIGreen,
    TypeII,
}

/// One complete-universe locus, before zero replacement or log transformation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DetectionSignal {
    pub design: DetectionDesign,
    pub methylated: Option<u16>,
    pub unmethylated: Option<u16>,
}

/// Native per-channel location and MAD, including zero/missing accounting.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ChannelBackground {
    location: Option<f64>,
    scale: Option<f64>,
    present: usize,
    missing: usize,
}

impl ChannelBackground {
    pub fn location(&self) -> Option<f64> {
        self.location
    }

    pub fn scale(&self) -> Option<f64> {
        self.scale
    }

    pub fn present(&self) -> usize {
        self.present
    }

    pub fn missing(&self) -> usize {
        self.missing
    }
}

/// Full detection vector in the caller's original, complete locus order.
#[derive(Clone, Debug, PartialEq)]
pub struct NativeDetection {
    green: ChannelBackground,
    red: ChannelBackground,
    probabilities: Vec<Option<f64>>,
    counts: DetectionCounts,
}

impl NativeDetection {
    pub fn green_background(&self) -> ChannelBackground {
        self.green
    }

    pub fn red_background(&self) -> ChannelBackground {
        self.red
    }

    pub fn probabilities(&self) -> &[Option<f64>] {
        &self.probabilities
    }

    pub fn counts(&self) -> DetectionCounts {
        self.counts
    }
}

/// Structural/resource failures are explicit, not fabricated probabilities.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DetectionError {
    EmptyUniverse,
    NegativeControlShape,
    ResourceLimit,
}

impl Display for DetectionError {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::EmptyUniverse => "native detection universe is empty",
            Self::NegativeControlShape => "negative-control channel axes differ",
            Self::ResourceLimit => "native detection resource limit exceeded",
        })
    }
}

impl Error for DetectionError {}

fn median_sorted(values: &[f64]) -> f64 {
    let middle = values.len() / 2;
    if values.len().is_multiple_of(2) {
        (values[middle - 1] + values[middle]) / 2.0
    } else {
        values[middle]
    }
}

fn background(raw: &[Option<u16>]) -> ChannelBackground {
    let mut values: Vec<f64> = raw
        .iter()
        .filter_map(|value| value.filter(|&x| x != 0).map(f64::from))
        .collect();
    let present = values.len();
    if present == 0 {
        return ChannelBackground {
            location: None,
            scale: None,
            present,
            missing: raw.len(),
        };
    }
    values.sort_unstable_by(f64::total_cmp);
    let location = median_sorted(&values);
    for value in &mut values {
        *value = (*value - location).abs();
    }
    values.sort_unstable_by(f64::total_cmp);
    ChannelBackground {
        location: Some(location),
        scale: Some(1.4826 * median_sorted(&values)),
        present,
        missing: raw.len() - present,
    }
}

fn probability(intensity: f64, location: f64, scale: f64) -> f64 {
    if scale == 0.0 {
        // R pnorm(x, mu, sd=0) returns 1 at x == mu, hence native p is zero.
        return if intensity < location { 1.0 } else { 0.0 };
    }
    // Deliberately retain subtraction from the lower CDF: an upper-tail
    // implementation changes native cancellation-to-zero behavior.
    1.0 - normal::lower_cdf((intensity - location) / scale)
}

/// Calculate native detection for every supplied locus without filtering it.
///
/// Both negative-control vectors describe the same ordered address set. A zero
/// or absent raw value becomes missing, as in native replaceZero. Empty/all
/// missing channel backgrounds produce missing probabilities in affected
/// designs; they never produce a passing detection value. A zero MAD uses R's
/// exact degenerate-distribution rule. Work is O(loci + controls log controls),
/// with O(loci + controls) owned storage and one thread.
pub fn detect_native(
    signals: &[DetectionSignal],
    negative_green: &[Option<u16>],
    negative_red: &[Option<u16>],
) -> Result<NativeDetection, DetectionError> {
    if signals.is_empty() {
        return Err(DetectionError::EmptyUniverse);
    }
    if negative_green.len() != negative_red.len() {
        return Err(DetectionError::NegativeControlShape);
    }
    if signals.len() > MAX_DETECTION_LOCI || negative_green.len() > MAX_NEGATIVE_CONTROLS {
        return Err(DetectionError::ResourceLimit);
    }
    let green = background(negative_green);
    let red = background(negative_red);
    let mut probabilities = Vec::with_capacity(signals.len());
    let mut counts = DetectionCounts {
        total: signals.len(),
        passing: 0,
        missing: 0,
    };
    for signal in signals {
        let pair = signal
            .methylated
            .filter(|&x| x != 0)
            .zip(signal.unmethylated.filter(|&x| x != 0));
        let parameters = match signal.design {
            DetectionDesign::TypeIRed => red
                .location
                .zip(red.scale)
                .map(|(mu, sd)| (2.0 * mu, 2.0 * sd)),
            DetectionDesign::TypeIGreen => green
                .location
                .zip(green.scale)
                .map(|(mu, sd)| (2.0 * mu, 2.0 * sd)),
            DetectionDesign::TypeII => red
                .location
                .zip(green.location)
                .zip(red.scale.zip(green.scale))
                .map(|((r_mu, g_mu), (r_sd, g_sd))| (r_mu + g_mu, r_sd + g_sd)),
        };
        let value = pair
            .zip(parameters)
            .map(|((m, u), (mu, sd))| probability(f64::from(u32::from(m) + u32::from(u)), mu, sd));
        if let Some(p) = value {
            counts.passing += usize::from(p < DETECTION_THRESHOLD);
        } else {
            counts.missing += 1;
        }
        probabilities.push(value);
    }
    Ok(NativeDetection {
        green,
        red,
        probabilities,
        counts,
    })
}
