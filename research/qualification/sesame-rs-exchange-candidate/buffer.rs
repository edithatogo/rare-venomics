//! Isolated Arrow-buffer check, without Arrow arrays or Parquet.

use arrow_buffer::{NullBuffer, ScalarBuffer};
use meth_types::{AxesRef, DenseRef};

#[test]
fn move_and_borrow_preserve_values_and_pointer() {
    let data = vec![0.0, -0.0, f64::NAN, 4.0];
    let ptr = data.as_ptr();
    let buffer = ScalarBuffer::from(data);
    assert!(std::ptr::eq(ptr, buffer.as_ptr()));
    let rows = ["f2".to_owned(), "f1".to_owned()];
    let cols = ["s2".to_owned(), "s1".to_owned()];
    let axes = AxesRef::try_new(&rows, &cols).unwrap();
    let view = DenseRef::try_new(&buffer[..], axes).unwrap();
    assert!(std::ptr::eq(view.as_slice().as_ptr(), ptr));
    assert_eq!(view.get(1, 0).unwrap().to_bits(), (-0.0_f64).to_bits());
    assert!(view.get(0, 1).unwrap().is_nan());
    let slice = buffer.slice(2, 2);
    assert!(std::ptr::eq(slice.as_ptr(), &buffer[2]));
    assert_eq!(slice[1], 4.0);
}

#[test]
fn integers_and_validity_are_distinct() {
    let counts = ScalarBuffer::from(vec![0_u64, (1_u64 << 53) + 1, 3]);
    let valid = NullBuffer::from(vec![true, true, false]);
    assert_eq!(counts[0], 0);
    assert_eq!(counts[1], 9_007_199_254_740_993);
    assert_eq!(valid.null_count(), 1);
    assert!(valid.is_valid(0));
    assert!(valid.is_valid(1));
    assert!(valid.is_null(2));
}
