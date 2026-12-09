#![cfg(feature = "arrow")]

use std::{collections::HashMap, io::Cursor, sync::Arc};

use arrow_array::{Array, Float64Array, RecordBatch, StringArray, UInt32Array, UInt64Array};
use arrow_ipc::{reader::FileReader, writer::FileWriter};
use arrow_schema::{DataType, Field, Schema};
use meth_io::arrow_exchange::{borrow_float_plane, float_array};
use meth_types::AxesRef;

fn fixture() -> RecordBatch {
    let schema = Arc::new(Schema::new_with_metadata(
        vec![
            Field::new("source_feature_id", DataType::Utf8, false),
            Field::new("m_value", DataType::Float64, true),
            Field::new("coverage_example", DataType::UInt64, false),
            Field::new("status_bits", DataType::UInt32, false),
        ],
        HashMap::from([
            ("assay_id".to_owned(), "invented-assay".to_owned()),
            ("fixture_schema".to_owned(), "exchange-test-v1".to_owned()),
        ]),
    ));
    let values = float_array(
        vec![0.0, f64::NAN, -2.0, 7.0],
        Some(vec![true, true, false, true]),
    )
    .unwrap();
    RecordBatch::try_new(
        schema,
        vec![
            Arc::new(StringArray::from(vec!["cg-z", "cg-a", "cg-b", "cg-c"])),
            Arc::new(values),
            Arc::new(UInt64Array::from(vec![0, (1_u64 << 53) + 1, 1, 99])),
            Arc::new(UInt32Array::from(vec![0_u32, 1, 8, 2])),
        ],
    )
    .unwrap()
}

fn assert_roundtrip(expected: &RecordBatch, actual: &RecordBatch) {
    assert_eq!(actual.schema(), expected.schema());
    assert_eq!(actual.num_rows(), 4);
    let ids = actual.column(0).as_any().downcast_ref::<StringArray>().unwrap();
    assert_eq!(
        ids.iter().collect::<Vec<_>>(),
        vec![Some("cg-z"), Some("cg-a"), Some("cg-b"), Some("cg-c")]
    );
    let values = actual.column(1).as_any().downcast_ref::<Float64Array>().unwrap();
    assert_eq!(values.value(0), 0.0);
    assert!(values.is_valid(1));
    assert!(values.value(1).is_nan());
    assert!(values.is_null(2));
    assert_eq!(values.value(3), 7.0);
    let counts = actual.column(2).as_any().downcast_ref::<UInt64Array>().unwrap();
    assert_eq!(&counts.values()[..], &[0, (1_u64 << 53) + 1, 1, 99]);
    let flags = actual.column(3).as_any().downcast_ref::<UInt32Array>().unwrap();
    assert_eq!(&flags.values()[..], &[0, 1, 8, 2]);
}

#[test]
fn arrow_ownership_transfer_and_named_borrow_do_not_copy_numeric_buffer() {
    let data = vec![0.0, -0.0, f64::NAN, 1.0];
    let original = data.as_ptr();
    let array = float_array(data, None).unwrap();
    assert!(std::ptr::eq(original, array.values().as_ptr()));
    let rows = ["f1".to_owned(), "f2".to_owned()];
    let cols = ["s1".to_owned(), "s2".to_owned()];
    let axes = AxesRef::try_new(&rows, &cols).unwrap();
    let view = borrow_float_plane(&array, axes).unwrap();
    assert!(std::ptr::eq(view.as_slice().as_ptr(), original));
    assert_eq!(view.get(1, 0).unwrap().to_bits(), (-0.0_f64).to_bits());
    assert!(view.get(0, 1).unwrap().is_nan());
    let null = float_array(vec![0.0; 4], Some(vec![true, false, true, true])).unwrap();
    assert!(borrow_float_plane(&null, axes).is_err());
    assert!(borrow_float_plane(&Float64Array::from(vec![0.0]), axes).is_err());
    assert!(float_array(vec![1.0, 2.0], Some(vec![true])).is_err());
}

#[test]
fn ipc_preserves_ordered_values_null_nan_count_flags_and_metadata() {
    let original = fixture();
    let mut bytes = Vec::new();
    {
        let mut writer = FileWriter::try_new(&mut bytes, original.schema().as_ref()).unwrap();
        writer.write(&original).unwrap();
        writer.finish().unwrap();
    }
    let mut reader = FileReader::try_new(Cursor::new(bytes), None).unwrap();
    assert_roundtrip(&original, &reader.next().unwrap().unwrap());
    assert!(reader.next().is_none());
}

#[cfg(feature = "parquet")]
#[test]
fn parquet_preserves_same_contract_with_explicit_copy_boundary() {
    use parquet::{
        arrow::{ArrowWriter, arrow_reader::ParquetRecordBatchReaderBuilder},
        basic::Compression,
        file::properties::WriterProperties,
    };
    let original = fixture();
    let props = WriterProperties::builder().set_compression(Compression::SNAPPY).build();
    let mut writer = ArrowWriter::try_new(Vec::new(), original.schema(), Some(props)).unwrap();
    writer.write(&original).unwrap();
    let encoded = writer.into_inner().unwrap();
    let mut reader = ParquetRecordBatchReaderBuilder::try_new(bytes::Bytes::from(encoded))
        .unwrap()
        .with_batch_size(4)
        .build()
        .unwrap();
    assert_roundtrip(&original, &reader.next().unwrap().unwrap());
    assert!(reader.next().is_none());
}
