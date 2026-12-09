//! Optional Arrow buffer boundary, not an admitted assay schema.

use arrow_array::{Array, Float64Array};
use arrow_buffer::NullBuffer;
use arrow_schema::ArrowError;
use meth_types::{AxesRef, DenseRef};

/// Transfer an owned FP64 vector to an Arrow buffer. Validity is distinct
/// from IEEE NaN; Arrow checks the separate validity length.
pub fn float_array(
    values: Vec<f64>,
    validity: Option<Vec<bool>>,
) -> Result<Float64Array, ArrowError> {
    Float64Array::try_new(values.into(), validity.map(NullBuffer::from))
}

/// Borrow an Arrow-backed contiguous numeric plane. Null-containing arrays
/// need a future explicit status-aware projection; never silently discard
/// validity or treat the payload behind a null as an observation.
pub fn borrow_float_plane<'a>(
    array: &'a Float64Array,
    axes: AxesRef<'a>,
) -> Result<DenseRef<'a, f64>, ArrowError> {
    if array.null_count() != 0 {
        return Err(ArrowError::InvalidArgumentError(
            "explicit null/status projection required".to_string(),
        ));
    }
    DenseRef::try_new(&array.values()[..], axes).map_err(|error| {
        ArrowError::InvalidArgumentError(format!("named plane: {error:?}"))
    })
}
