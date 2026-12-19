//! Bounded, independently specified IDAT v3 receiving candidate.
//!
//! Numeric fields and metadata are borrowed from original bytes. Gzip
//! decoding requires an owned buffer. No scientific admission or inference.

#![forbid(unsafe_code)]

mod signals;

pub use signals::{
    ProbeChannel, ProbeManifest, ProbeSpec, RawAssaySignals, RawProbeSignal, SignalError,
    extract_raw_signals, raw_beta,
};

use flate2::read::MultiGzDecoder;
use std::borrow::Cow;
use std::collections::{BTreeMap, HashSet};
use std::io::Read;

/// Explicit candidate resource bounds, not scientific acceptance.
#[derive(Debug, Clone, Copy)]
pub struct Limits {
    pub max_bytes: usize,
    pub max_fields: usize,
    pub max_entries: usize,
    pub max_run_records: usize,
}

impl Default for Limits {
    fn default() -> Self {
        Self {
            max_bytes: 128 * 1024 * 1024,
            max_fields: 256,
            max_entries: 5_000_000,
            max_run_records: 4096,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum IdatError {
    Format,
    Version,
    Bounds,
    DuplicateField,
    MissingField,
    Shape,
    DuplicateAddress,
    Metadata,
    PairMismatch,
    Limit,
    Compression,
}

/// Borrow plain input or decode all gzip members within an explicit byte cap.
pub fn decode_input(source: &[u8], limits: Limits) -> Result<Cow<'_, [u8]>, IdatError> {
    if source.len() > limits.max_bytes {
        return Err(IdatError::Limit);
    }
    if !source.starts_with(b"\x1f\x8b") {
        return Ok(Cow::Borrowed(source));
    }
    let cap = u64::try_from(limits.max_bytes)
        .ok()
        .and_then(|n| n.checked_add(1))
        .ok_or(IdatError::Limit)?;
    let mut result = Vec::new();
    MultiGzDecoder::new(source)
        .take(cap)
        .read_to_end(&mut result)
        .map_err(|_| IdatError::Compression)?;
    if result.len() > limits.max_bytes {
        return Err(IdatError::Limit);
    }
    Ok(Cow::Owned(result))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RawRow {
    pub address: u32,
    pub mean: u16,
    pub sd: u16,
    pub beads: u8,
}

/// Exact raw record: time, block type, parameters, code, version.
/// Preserve bytes; do not use lossy UTF-8.
pub type RunInfoRecord<'a> = [&'a [u8]; 5];

pub struct Idat<'a> {
    fields: BTreeMap<u16, &'a [u8]>,
    addresses: &'a [u8],
    means: &'a [u8],
    sd: &'a [u8],
    beads: &'a [u8],
    barcode: Option<&'a [u8]>,
    run_info: Option<Vec<RunInfoRecord<'a>>>,
}

fn bytes<const N: usize>(data: &[u8], start: usize) -> Result<[u8; N], IdatError> {
    let end = start.checked_add(N).ok_or(IdatError::Bounds)?;
    data.get(start..end)
        .and_then(|span| span.try_into().ok())
        .ok_or(IdatError::Bounds)
}

fn directory(data: &[u8], limits: Limits) -> Result<BTreeMap<u16, &[u8]>, IdatError> {
    if data.len() > limits.max_bytes {
        return Err(IdatError::Limit);
    }
    if data.get(..4) != Some(&b"IDAT"[..]) {
        return Err(IdatError::Format);
    }
    if u64::from_le_bytes(bytes(data, 4)?) != 3 {
        return Err(IdatError::Version);
    }
    let count =
        usize::try_from(u32::from_le_bytes(bytes(data, 12)?)).map_err(|_| IdatError::Limit)?;
    if count == 0 || count > limits.max_fields {
        return Err(IdatError::Limit);
    }
    let end = count
        .checked_mul(10)
        .and_then(|n| n.checked_add(16))
        .ok_or(IdatError::Bounds)?;
    let table = data.get(16..end).ok_or(IdatError::Bounds)?;
    let mut entries = Vec::with_capacity(count);
    for entry in table.as_chunks::<10>().0 {
        let code = u16::from_le_bytes(bytes(entry, 0)?);
        let offset =
            usize::try_from(u64::from_le_bytes(bytes(entry, 2)?)).map_err(|_| IdatError::Bounds)?;
        if offset < end || offset >= data.len() {
            return Err(IdatError::Bounds);
        }
        entries.push((code, offset));
    }
    // Directory order is independent of physical order.
    entries.sort_unstable_by_key(|&(_, offset)| offset);
    let mut fields = BTreeMap::new();
    for (index, &(code, start)) in entries.iter().enumerate() {
        let stop = entries
            .get(index + 1)
            .map_or(data.len(), |&(_, offset)| offset);
        if start >= stop {
            return Err(IdatError::Bounds);
        }
        if fields.insert(code, &data[start..stop]).is_some() {
            return Err(IdatError::DuplicateField);
        }
    }
    Ok(fields)
}

fn required<'a>(
    fields: &BTreeMap<u16, &'a [u8]>,
    code: u16,
    length: usize,
) -> Result<&'a [u8], IdatError> {
    let data = *fields.get(&code).ok_or(IdatError::MissingField)?;
    // Exact spans; padding/variant layouts require separate qualification.
    if data.len() != length {
        return Err(IdatError::Shape);
    }
    Ok(data)
}

fn text<'a>(data: &'a [u8], cursor: &mut usize) -> Result<&'a [u8], IdatError> {
    let mut length = 0usize;
    for shift in (0..usize::BITS).step_by(7) {
        let byte = *data.get(*cursor).ok_or(IdatError::Metadata)?;
        *cursor = cursor.checked_add(1).ok_or(IdatError::Metadata)?;
        let part = usize::from(byte & 0x7f);
        if part > (usize::MAX >> shift) {
            return Err(IdatError::Metadata);
        }
        length |= part << shift;
        if byte & 0x80 == 0 {
            let end = cursor.checked_add(length).ok_or(IdatError::Metadata)?;
            let value = data.get(*cursor..end).ok_or(IdatError::Metadata)?;
            *cursor = end;
            return Ok(value);
        }
    }
    Err(IdatError::Metadata)
}

fn barcode(data: &[u8]) -> Result<&[u8], IdatError> {
    let mut cursor = 0;
    let value = text(data, &mut cursor)?;
    if cursor != data.len() {
        return Err(IdatError::Metadata);
    }
    Ok(value)
}

fn run_info(data: &[u8], limits: Limits) -> Result<Vec<RunInfoRecord<'_>>, IdatError> {
    let count =
        usize::try_from(u32::from_le_bytes(bytes(data, 0)?)).map_err(|_| IdatError::Limit)?;
    if count > limits.max_run_records {
        return Err(IdatError::Limit);
    }
    if count > data.len().saturating_sub(4) / 5 {
        return Err(IdatError::Metadata);
    }
    let mut cursor = 4;
    let mut records = Vec::with_capacity(count);
    for _ in 0..count {
        let mut record: RunInfoRecord<'_> = [&[]; 5];
        for value in &mut record {
            *value = text(data, &mut cursor)?;
        }
        records.push(record);
    }
    if cursor != data.len() {
        return Err(IdatError::Metadata);
    }
    Ok(records)
}

fn address(data: &[u8]) -> u32 {
    u32::from_le_bytes([data[0], data[1], data[2], data[3]])
}

fn intensity(data: &[u8]) -> u16 {
    u16::from_le_bytes([data[0], data[1]])
}

impl<'a> Idat<'a> {
    /// Validate v3 directory and supported numeric and metadata spans.
    pub fn parse(data: &'a [u8], limits: Limits) -> Result<Self, IdatError> {
        let fields = directory(data, limits)?;
        let count = usize::try_from(u32::from_le_bytes(bytes(required(&fields, 1000, 4)?, 0)?))
            .map_err(|_| IdatError::Limit)?;
        if count == 0 || count > limits.max_entries {
            return Err(IdatError::Limit);
        }
        let address_bytes = count.checked_mul(4).ok_or(IdatError::Bounds)?;
        let intensity_bytes = count.checked_mul(2).ok_or(IdatError::Bounds)?;
        let addresses = required(&fields, 102, address_bytes)?;
        let means = required(&fields, 104, intensity_bytes)?;
        let sd = required(&fields, 103, intensity_bytes)?;
        let beads = required(&fields, 107, count)?;
        let mut seen = HashSet::with_capacity(count);
        for value in addresses.as_chunks::<4>().0 {
            if !seen.insert(address(value)) {
                return Err(IdatError::DuplicateAddress);
            }
        }
        let barcode = fields.get(&402).copied().map(barcode).transpose()?;
        let run_info = fields
            .get(&300)
            .map(|data| run_info(data, limits))
            .transpose()?;
        Ok(Self {
            fields,
            addresses,
            means,
            sd,
            beads,
            barcode,
            run_info,
        })
    }

    pub fn len(&self) -> usize {
        self.beads.len()
    }

    pub fn is_empty(&self) -> bool {
        self.beads.is_empty()
    }

    /// Raw field span; unknown field semantics remain unknown.
    pub fn field(&self, code: u16) -> Option<&'a [u8]> {
        self.fields.get(&code).copied()
    }

    pub fn barcode(&self) -> Option<&'a [u8]> {
        self.barcode
    }

    pub fn run_info(&self) -> Option<&[RunInfoRecord<'a>]> {
        self.run_info.as_deref()
    }

    pub fn rows(&self) -> impl Iterator<Item = RawRow> + '_ {
        self.addresses
            .as_chunks::<4>()
            .0
            .iter()
            .zip(self.means.as_chunks::<2>().0)
            .zip(self.sd.as_chunks::<2>().0)
            .zip(self.beads.iter().copied())
            .map(|(((id, mean), sd), beads)| RawRow {
                address: address(id),
                mean: intensity(mean),
                sd: intensity(sd),
                beads,
            })
    }

    /// Ordered addresses only. Biological, channel and specimen identity
    /// must be established by independent source metadata.
    pub fn require_same_addresses(&self, other: &Idat<'_>) -> Result<(), IdatError> {
        if self.addresses != other.addresses {
            return Err(IdatError::PairMismatch);
        }
        Ok(())
    }
}
