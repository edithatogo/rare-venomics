//! Optional borrowed faer adapter; does not replace a numerical solver.

use crate::DenseRef;

impl<'a> DenseRef<'a, f64> {
    /// View the validated contiguous column-major input without copying.
    pub fn as_faer(&self) -> faer::MatRef<'a, f64> {
        let (rows, cols) = self.axes().shape();
        faer::MatRef::from_column_major_slice(self.as_slice(), rows, cols)
    }
}
