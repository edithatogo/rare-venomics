// SPDX-License-Identifier: GPL-2.0-or-later
//! Emit the immutable invented fixture for the native oracle and canary harness.

use std::collections::BTreeSet;
use std::error::Error;
use std::io::{self, Write};

use meth_qc::{HM450_THRESHOLDS, Hm450SummaryInput, METRIC_NAMES, summarize_hm450};

const FIXTURE: &str = include_str!("../tests/fixtures/hm450-summary-v1.tsv");

fn main() -> Result<(), Box<dyn Error>> {
    let mut lines = FIXTURE.lines();
    let header = concat!(
        "assay_id\tmethylated_median\tunmethylated_median",
        "\tnp_c_green\tnp_g_green\tnp_a_red\tnp_t_red",
        "\tbs_c1_green\tbs_c2_green\tbs_c3_green",
        "\tbs_c4_red\tbs_c5_red\tbs_c6_red",
        "\thyb_high_green\thyb_low_green\tdetection_p"
    );
    if lines.next() != Some(header) {
        return Err("fixture header mismatch".into());
    }
    let mut ids = BTreeSet::new();
    let mut results = Vec::new();
    for line in lines {
        let fields: Vec<_> = line.split('\t').collect();
        if fields.len() != 16 || fields[0].is_empty() || !ids.insert(fields[0]) {
            return Err("invalid or duplicate fixture assay".into());
        }
        let values: Vec<f64> = fields[1..15]
            .iter()
            .map(|value| value.parse())
            .collect::<Result<_, _>>()?;
        let probabilities: Vec<Option<f64>> = fields[15]
            .split(',')
            .map(|p| {
                if p == "NA" {
                    Ok(None)
                } else {
                    p.parse().map(Some)
                }
            })
            .collect::<Result<_, _>>()?;
        let input = Hm450SummaryInput {
            methylated_unmethylated_medians: [values[0], values[1]],
            np_green_c_g: [values[2], values[3]],
            np_red_a_t: [values[4], values[5]],
            bisulfite_green_c1_c2_c3: [values[6], values[7], values[8]],
            bisulfite_red_c4_c5_c6: [values[9], values[10], values[11]],
            hybridization_green_high_low: [values[12], values[13]],
            detection_probabilities: &probabilities,
        };
        results.push((fields[0], summarize_hm450(&input)?));
    }
    if results.is_empty() {
        return Err("fixture has no assays".into());
    }
    let mut output = io::BufWriter::new(io::stdout().lock());
    writeln!(
        output,
        "assay_id\tmetric\tvalue\treference_threshold\tflagged\tdetection_total\tdetection_passing\tdetection_missing"
    )?;
    for (assay, summary) in results {
        let counts = summary.detection();
        for i in 0..5 {
            writeln!(
                output,
                "{}\t{}\t{:.17e}\t{:.17e}\t{}\t{}\t{}\t{}",
                assay,
                METRIC_NAMES[i],
                summary.values()[i],
                HM450_THRESHOLDS[i],
                if summary.flagged()[i] {
                    "TRUE"
                } else {
                    "FALSE"
                },
                counts.total,
                counts.passing,
                counts.missing,
            )?;
        }
    }
    output.flush()?;
    Ok(())
}
