//! Bounded SRS-02 observed raw-signal and raw-beta assembly from paired IDATs.
//!
//! Retains the full ordered probe universe, raw methylated/unmethylated and
//! out-of-band intensities, bead counts and independent per-cell status flags.
//! No normalization, imputation or scientific cohort admission occurs here.

use crate::Idat;
use meth_types::{AxesRef, CellFlags, ContractError, DenseRef, ValueOrigin};
use std::collections::{HashMap, HashSet};

/// Infinium probe colour/design channel matching the pinned ordering contract.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProbeChannel {
    /// Infinium Type I, Green in-band channel (Red out-of-band).
    Green,
    /// Infinium Type I, Red in-band channel (Green out-of-band).
    Red,
    /// Infinium Type II, single address (M on Green, U on Red).
    TypeII,
}

/// Ordered manifest entry mapping one probe identifier to its bead addresses.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProbeSpec {
    pub probe_id: String,
    pub m_address: Option<u32>,
    pub u_address: Option<u32>,
    pub channel: ProbeChannel,
}

/// Structural error when validating a manifest or pairing IDAT channels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SignalError {
    EmptyManifest,
    BlankProbeId,
    DuplicateProbeId,
    InvalidAddress,
    ChannelAddressMismatch,
    PairMismatch,
    Contract(ContractError),
}

/// Validated, ordered probe manifest retaining the complete probe universe.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProbeManifest {
    probes: Vec<ProbeSpec>,
    probe_ids: Vec<String>,
}

impl ProbeManifest {
    pub fn try_new(probes: Vec<ProbeSpec>) -> Result<Self, SignalError> {
        if probes.is_empty() {
            return Err(SignalError::EmptyManifest);
        }
        let mut seen = HashSet::with_capacity(probes.len());
        let mut probe_ids = Vec::with_capacity(probes.len());
        for probe in &probes {
            if probe.probe_id.trim().is_empty() {
                return Err(SignalError::BlankProbeId);
            }
            if !seen.insert(probe.probe_id.as_str()) {
                return Err(SignalError::DuplicateProbeId);
            }
            if probe.m_address == Some(0) || probe.u_address == Some(0) {
                return Err(SignalError::InvalidAddress);
            }
            if probe.channel == ProbeChannel::TypeII && probe.m_address.is_some() {
                return Err(SignalError::ChannelAddressMismatch);
            }
            probe_ids.push(probe.probe_id.clone());
        }
        Ok(Self { probes, probe_ids })
    }

    pub fn probes(&self) -> &[ProbeSpec] {
        &self.probes
    }

    pub fn probe_ids(&self) -> &[String] {
        &self.probe_ids
    }

    pub fn len(&self) -> usize {
        self.probes.len()
    }

    pub fn is_empty(&self) -> bool {
        self.probes.is_empty()
    }
}

/// Exact SeSAMe `getBetas` raw ratio: `max(M, 1) / max(M + U, 2)`.
///
/// Missing either allele returns `f64::NAN`; callers must inspect `CellFlags`
/// rather than treating `NaN` as a single undifferentiated missingness reason.
pub fn raw_beta(m: Option<u16>, u: Option<u16>) -> f64 {
    match (m, u) {
        (Some(m_raw), Some(u_raw)) => {
            let m_val = u32::from(m_raw);
            let u_val = u32::from(u_raw);
            f64::from(m_val.max(1)) / f64::from((m_val + u_val).max(2))
        }
        _ => f64::NAN,
    }
}

/// Per-probe raw observations assembled from paired Green/Red IDAT channels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RawProbeSignal {
    pub channel: ProbeChannel,
    pub m_signal: Option<u16>,
    pub u_signal: Option<u16>,
    pub oob_m: Option<u16>,
    pub oob_u: Option<u16>,
    pub m_beads: Option<u8>,
    pub u_beads: Option<u8>,
    pub flags: CellFlags,
}

/// Owned observed-only raw signals aligned to a validated `ProbeManifest`.
#[derive(Debug, Clone)]
pub struct RawAssaySignals {
    probe_ids: Vec<String>,
    rows: Vec<RawProbeSignal>,
    raw_betas: Vec<f64>,
    flags: Vec<CellFlags>,
}

impl RawAssaySignals {
    pub fn origin(&self) -> ValueOrigin {
        ValueOrigin::ObservedRaw
    }

    pub fn len(&self) -> usize {
        self.rows.len()
    }

    pub fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }

    pub fn probe_ids(&self) -> &[String] {
        &self.probe_ids
    }

    pub fn rows(&self) -> &[RawProbeSignal] {
        &self.rows
    }

    pub fn raw_betas(&self) -> &[f64] {
        &self.raw_betas
    }

    pub fn flags(&self) -> &[CellFlags] {
        &self.flags
    }

    pub fn axes<'a>(&'a self, assay_ids: &'a [String; 1]) -> Result<AxesRef<'a>, SignalError> {
        AxesRef::try_new(&self.probe_ids, assay_ids).map_err(SignalError::Contract)
    }

    /// Borrow the raw-beta vector as a zero-copy `DenseRef<f64>`.
    pub fn raw_beta_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, f64>, SignalError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.raw_betas, axes).map_err(SignalError::Contract)
    }

    /// Borrow the per-cell flag vector as a zero-copy `DenseRef<CellFlags>`.
    pub fn flag_view<'a>(
        &'a self,
        assay_ids: &'a [String; 1],
    ) -> Result<DenseRef<'a, CellFlags>, SignalError> {
        let axes = self.axes(assay_ids)?;
        DenseRef::try_new(&self.flags, axes).map_err(SignalError::Contract)
    }
}

#[derive(Clone, Copy)]
struct ChannelObs {
    mean: u16,
    beads: u8,
}

fn index_channel(idat: &Idat<'_>) -> HashMap<u32, ChannelObs> {
    let mut table = HashMap::with_capacity(idat.len());
    for row in idat.rows() {
        table.insert(
            row.address,
            ChannelObs {
                mean: row.mean,
                beads: row.beads,
            },
        );
    }
    table
}

/// Assemble observed raw M/U/OOB intensities, raw betas and independent status
/// flags from paired Green/Red IDAT channels without overwriting raw readings.
/// Missing lookups do not establish that a probe is absent from the platform.
pub fn extract_raw_signals(
    green: &Idat<'_>,
    red: &Idat<'_>,
    manifest: &ProbeManifest,
    min_beads: u8,
) -> Result<RawAssaySignals, SignalError> {
    green
        .require_same_addresses(red)
        .map_err(|_| SignalError::PairMismatch)?;
    let green_map = index_channel(green);
    let red_map = index_channel(red);

    let count = manifest.len();
    let mut rows = Vec::with_capacity(count);
    let mut raw_betas = Vec::with_capacity(count);
    let mut flags = Vec::with_capacity(count);

    for probe in manifest.probes() {
        let (m_obs, u_obs, oob_m, oob_u) = match probe.channel {
            ProbeChannel::Green => (
                probe.m_address.and_then(|addr| green_map.get(&addr)),
                probe.u_address.and_then(|addr| green_map.get(&addr)),
                probe
                    .m_address
                    .and_then(|addr| red_map.get(&addr))
                    .map(|obs| obs.mean),
                probe
                    .u_address
                    .and_then(|addr| red_map.get(&addr))
                    .map(|obs| obs.mean),
            ),
            ProbeChannel::Red => (
                probe.m_address.and_then(|addr| red_map.get(&addr)),
                probe.u_address.and_then(|addr| red_map.get(&addr)),
                probe
                    .m_address
                    .and_then(|addr| green_map.get(&addr))
                    .map(|obs| obs.mean),
                probe
                    .u_address
                    .and_then(|addr| green_map.get(&addr))
                    .map(|obs| obs.mean),
            ),
            ProbeChannel::TypeII => (
                probe.u_address.and_then(|addr| green_map.get(&addr)),
                probe.u_address.and_then(|addr| red_map.get(&addr)),
                None,
                None,
            ),
        };

        let m_signal = m_obs.map(|obs| obs.mean);
        let u_signal = u_obs.map(|obs| obs.mean);
        let m_beads = m_obs.map(|obs| obs.beads);
        let u_beads = u_obs.map(|obs| obs.beads);

        let mut cell_flags = match (m_obs, u_obs) {
            (Some(_), Some(_)) => CellFlags::MEASURED,
            _ => CellFlags::SIGNAL_MISSING,
        };
        if m_beads.is_some_and(|b| b < min_beads) || u_beads.is_some_and(|b| b < min_beads) {
            cell_flags = cell_flags.union(CellFlags::QC_HELD);
        }

        raw_betas.push(raw_beta(m_signal, u_signal));
        flags.push(cell_flags);
        rows.push(RawProbeSignal {
            channel: probe.channel,
            m_signal,
            u_signal,
            oob_m,
            oob_u,
            m_beads,
            u_beads,
            flags: cell_flags,
        });
    }

    Ok(RawAssaySignals {
        probe_ids: manifest.probe_ids().to_vec(),
        rows,
        raw_betas,
        flags,
    })
}
