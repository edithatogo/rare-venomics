//! Known CSV answers and invalid-boundary cases, independent of limma fitting.

use meth_preprocess::exchange::{ExchangeError, NAMED_CONTRACT, NamedLimmaInput};
use meth_types::{AxesRef, CellFlags, DenseRef, MethylationScale, ObservedValuesRef, ValueOrigin};
use std::io::{self, Write};

fn ids(values: &[&str]) -> Vec<String> {
    values.iter().map(|value| (*value).to_owned()).collect()
}

struct Fixture {
    features: Vec<String>,
    samples: Vec<String>,
    coefficients: Vec<String>,
    contrasts: Vec<String>,
    values: Vec<f64>,
    flags: Vec<CellFlags>,
    design: Vec<f64>,
    contrast: Vec<f64>,
}

impl Fixture {
    fn new() -> Self {
        Self {
            features: ids(&["cg_B_TC11", "cg_A_BC21", "all_missing"]),
            samples: ids(&["sample_2", "sample_1", "sample_3"]),
            coefficients: ids(&["intercept", "case"]),
            contrasts: ids(&["case_vs_control"]),
            values: vec![1.0, -2.0, f64::NAN, 3.0, 4.0, f64::NAN, -0.0, 6.0, f64::NAN],
            flags: vec![
                CellFlags::MEASURED,
                CellFlags::MEASURED,
                CellFlags::PROBE_ABSENT,
                CellFlags::MEASURED.union(CellFlags::QC_HELD),
                CellFlags::MEASURED,
                CellFlags::SIGNAL_MISSING,
                CellFlags::MEASURED,
                CellFlags::MEASURED.union(CellFlags::SUSPECTED_STRUCTURAL_LOSS),
                CellFlags::MAPPING_AMBIGUOUS,
            ],
            design: vec![1.0, 1.0, 1.0, 0.0, 1.0, 1.0],
            contrast: vec![0.0, 1.0],
        }
    }

    fn observed(&self, scale: MethylationScale, origin: ValueOrigin) -> ObservedValuesRef<'_> {
        let axes = AxesRef::try_new(&self.features, &self.samples).unwrap();
        ObservedValuesRef::try_new(
            DenseRef::try_new(&self.values, axes).unwrap(),
            DenseRef::try_new(&self.flags, axes).unwrap(),
            scale,
            origin,
        )
        .unwrap()
    }

    fn input(&self) -> Result<NamedLimmaInput<'_>, ExchangeError> {
        NamedLimmaInput::try_new(
            self.observed(
                MethylationScale::Log2MethylationOdds,
                ValueOrigin::ObservedCorrected,
            ),
            DenseRef::try_new(
                &self.design,
                AxesRef::try_new(&self.samples, &self.coefficients).unwrap(),
            )
            .unwrap(),
            DenseRef::try_new(
                &self.contrast,
                AxesRef::try_new(&self.coefficients, &self.contrasts).unwrap(),
            )
            .unwrap(),
            None,
        )
    }
}

#[test]
fn named_csv_preserves_units_full_universe_axes_and_reasons() {
    let fixture = Fixture::new();
    let input = fixture.input().unwrap();
    assert_eq!(NAMED_CONTRACT, "limma-named-contrasts-v1");
    assert_eq!(
        input.observations().values().as_slice().as_ptr(),
        fixture.values.as_ptr()
    );
    let mut values = Vec::new();
    input.write_values_csv(&mut values).unwrap();
    assert_eq!(
        String::from_utf8(values).unwrap(),
        concat!(
            "row,\"sample_2\",\"sample_1\",\"sample_3\"\n",
            "\"cg_B_TC11\",1,NA,-0\n",
            "\"cg_A_BC21\",-2,4,NA\n",
            "\"all_missing\",NA,NA,NA\n",
        )
    );
    let mut design = Vec::new();
    input.write_design_csv(&mut design).unwrap();
    assert_eq!(
        String::from_utf8(design).unwrap(),
        concat!(
            "row,\"intercept\",\"case\"\n",
            "\"sample_2\",1,0\n\"sample_1\",1,1\n\"sample_3\",1,1\n",
        )
    );
    let mut contrasts = Vec::new();
    input.write_contrasts_csv(&mut contrasts).unwrap();
    assert_eq!(
        String::from_utf8(contrasts).unwrap(),
        "row,\"case_vs_control\"\n\"intercept\",0\n\"case\",1\n"
    );
    let mut statuses = Vec::new();
    input.write_status_csv(&mut statuses).unwrap();
    assert_eq!(
        String::from_utf8(statuses).unwrap(),
        concat!(
            "feature_id,sample_id,source_value,flags,analysis_value,input_scale,origin\n",
            "\"cg_B_TC11\",\"sample_2\",1,1,1,log2_methylation_odds,observed_corrected\n",
            "\"cg_A_BC21\",\"sample_2\",-2,1,-2,log2_methylation_odds,observed_corrected\n",
            "\"all_missing\",\"sample_2\",NA,8,NA,log2_methylation_odds,observed_corrected\n",
            "\"cg_B_TC11\",\"sample_1\",3,3,NA,log2_methylation_odds,observed_corrected\n",
            "\"cg_A_BC21\",\"sample_1\",4,1,4,log2_methylation_odds,observed_corrected\n",
            "\"all_missing\",\"sample_1\",NA,4,NA,log2_methylation_odds,observed_corrected\n",
            "\"cg_B_TC11\",\"sample_3\",-0,1,-0,log2_methylation_odds,observed_corrected\n",
            "\"cg_A_BC21\",\"sample_3\",6,33,NA,log2_methylation_odds,observed_corrected\n",
            "\"all_missing\",\"sample_3\",NA,16,NA,log2_methylation_odds,observed_corrected\n",
        )
    );
    assert_eq!(fixture.values[3], 3.0);
    assert_eq!(fixture.values[7], 6.0);
}

#[test]
fn csv_quotes_exact_names_without_trimming_or_relabelling() {
    let mut fixture = Fixture::new();
    fixture.features[0] = "cg,\"full\"\nID".to_owned();
    fixture.samples[0] = " sample,\"two\" ".to_owned();
    let input = fixture.input().unwrap();
    let mut buffer = Vec::new();
    input.write_values_csv(&mut buffer).unwrap();
    let text = String::from_utf8(buffer).unwrap();
    assert!(text.starts_with("row,\" sample,\"\"two\"\" \",\"sample_1\",\"sample_3\"\n"));
    assert!(text.contains("\"cg,\"\"full\"\"\nID\",1,NA,-0\n"));
}

#[test]
fn finite_f64_values_survive_decimal_roundtrip_without_a_precision_tolerance() {
    let mut fixture = Fixture::new();
    fixture.values = vec![
        f64::MAX,
        -f64::MAX,
        f64::MIN_POSITIVE,
        f64::from_bits(1),
        -0.0,
        1.0 + f64::EPSILON,
        1.0 / 3.0,
        -2.75,
        4.5,
    ];
    fixture.flags = vec![CellFlags::MEASURED; 9];
    let mut buffer = Vec::new();
    fixture
        .input()
        .unwrap()
        .write_values_csv(&mut buffer)
        .unwrap();
    let text = String::from_utf8(buffer).unwrap();
    for (row, line) in text.lines().skip(1).enumerate() {
        for (col, cell) in line.split(',').skip(1).enumerate() {
            assert_eq!(
                cell.parse::<f64>().unwrap().to_bits(),
                fixture.values[col * 3 + row].to_bits()
            );
        }
    }
}

#[test]
fn unweighted_model_rejects_axis_mismatch_scale_and_nonfinite_inputs() {
    let mut fixture = Fixture::new();
    fixture.design[3] = f64::NAN;
    assert_eq!(fixture.input().unwrap_err(), ExchangeError::NonfiniteDesign);
    fixture.design[3] = 0.0;
    fixture.contrast[1] = f64::INFINITY;
    assert_eq!(
        fixture.input().unwrap_err(),
        ExchangeError::NonfiniteContrast
    );
    fixture.contrast[1] = 1.0;
    fixture.values = vec![0.5; 9];
    fixture.flags = vec![CellFlags::MEASURED; 9];
    let make =
        |scale, design_samples: &[String], contrast_coefficients: &[String], weighted: bool| {
            NamedLimmaInput::try_new(
                fixture.observed(scale, ValueOrigin::ObservedRaw),
                DenseRef::try_new(
                    &fixture.design,
                    AxesRef::try_new(design_samples, &fixture.coefficients).unwrap(),
                )
                .unwrap(),
                DenseRef::try_new(
                    &fixture.contrast,
                    AxesRef::try_new(contrast_coefficients, &fixture.contrasts).unwrap(),
                )
                .unwrap(),
                weighted.then(|| {
                    DenseRef::try_new(
                        &fixture.values,
                        AxesRef::try_new(&fixture.features, &fixture.samples).unwrap(),
                    )
                    .unwrap()
                }),
            )
            .unwrap_err()
        };
    let m = MethylationScale::Log2MethylationOdds;
    assert_eq!(
        make(
            MethylationScale::Beta,
            &fixture.samples,
            &fixture.coefficients,
            false
        ),
        ExchangeError::WrongScale
    );
    assert_eq!(
        make(m, &fixture.samples, &fixture.coefficients, true),
        ExchangeError::WeightsUnsupported
    );
    let reversed_samples = ids(&["sample_1", "sample_2", "sample_3"]);
    assert_eq!(
        make(m, &reversed_samples, &fixture.coefficients, false),
        ExchangeError::SampleOrder
    );
    let reversed_coefficients = ids(&["case", "intercept"]);
    assert_eq!(
        make(m, &fixture.samples, &reversed_coefficients, false),
        ExchangeError::CoefficientOrder
    );
}

#[test]
fn origin_is_explicit_for_raw_and_normalized_observed_values() {
    let fixture = Fixture::new();
    for (origin, name) in [
        (ValueOrigin::ObservedRaw, "observed_raw"),
        (ValueOrigin::Normalized, "normalized"),
    ] {
        let input = NamedLimmaInput::try_new(
            fixture.observed(MethylationScale::Log2MethylationOdds, origin),
            DenseRef::try_new(
                &fixture.design,
                AxesRef::try_new(&fixture.samples, &fixture.coefficients).unwrap(),
            )
            .unwrap(),
            DenseRef::try_new(
                &fixture.contrast,
                AxesRef::try_new(&fixture.coefficients, &fixture.contrasts).unwrap(),
            )
            .unwrap(),
            None,
        )
        .unwrap();
        let mut buffer = Vec::new();
        input.write_status_csv(&mut buffer).unwrap();
        assert!(
            String::from_utf8(buffer)
                .unwrap()
                .lines()
                .skip(1)
                .all(|line| line.ends_with(name))
        );
    }
}

struct FailAfter(usize);
impl Write for FailAfter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.0 == 0 {
            return Err(io::Error::other("injected short-write failure"));
        }
        let written = self.0.min(bytes.len());
        self.0 -= written;
        Ok(written)
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn every_csv_writer_propagates_partial_output_failure() {
    let mut fixture = Fixture::new();
    fixture.features[0] = "quote\"inside".to_owned();
    let input = fixture.input().unwrap();
    for kind in 0..4 {
        let mut complete = Vec::new();
        match kind {
            0 => input.write_values_csv(&mut complete),
            1 => input.write_design_csv(&mut complete),
            2 => input.write_contrasts_csv(&mut complete),
            _ => input.write_status_csv(&mut complete),
        }
        .unwrap();
        for limit in 0..complete.len() {
            let mut writer = FailAfter(limit);
            let result = match kind {
                0 => input.write_values_csv(&mut writer),
                1 => input.write_design_csv(&mut writer),
                2 => input.write_contrasts_csv(&mut writer),
                _ => input.write_status_csv(&mut writer),
            };
            assert!(
                result.is_err(),
                "writer {kind} swallowed error after {limit} bytes"
            );
        }
    }
}
