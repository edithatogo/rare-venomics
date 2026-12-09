#![cfg(feature = "faer-view")]

use meth_types::{AxesRef, DenseRef};

#[test]
fn faer_view_is_borrowed_and_preserves_column_major_layout() {
    let features = ["f2".to_owned(), "f1".to_owned()];
    let assays = ["s2".to_owned(), "s1".to_owned(), "s3".to_owned()];
    let axes = AxesRef::try_new(&features, &assays).unwrap();
    let data = [0.0, -0.0, 1.25, f64::NAN, -2.0, 3.0];
    let matrix = DenseRef::try_new(&data, axes).unwrap();
    let view = matrix.as_faer();
    assert_eq!((view.nrows(), view.ncols()), (2, 3));
    assert!(std::ptr::eq(view.as_ptr(), data.as_ptr()));
    for col in 0..3 {
        for row in 0..2 {
            assert_eq!(
                view[(row, col)].to_bits(),
                data[col * 2 + row].to_bits()
            );
        }
    }
}
