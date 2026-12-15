# Qualification Parser Fuzzing Harness

This directory provides an Atheris-compatible fuzzing harness targeting
public statistical configuration, genomic binning, multiplicity, and
cross-modal record validators in `scripts/`.

## Targets Covered

- `t02_regional_pathway_inference.validate_regional_config`
- `t02_regional_pathway_inference.validate_pathway_config`
- `t02_regional_pathway_inference.build_probe_list`
- `t02_dmr_pathway_harness.bin_probes_to_regions`
- `t02_dmr_pathway_harness.benjamini_hochberg`
- `t05_cross_modal_baselines.compute_frozen_mapping_fingerprint`
- `t05_cross_modal_baselines.partition_pairing_records`
- `t05_cross_modal_baselines.solve_linear_system`

## Local Execution

Run the deterministic corpus and byte-mutation suite with standard Python:

```bash
python3 -m unittest scripts/tests/test_fuzz_qualification_parsers.py -v
```

To run coverage-guided libFuzzer execution where `atheris` is installed:

```bash
python3 fuzz/fuzz_qualification_parsers.py -atheris_runs=10000
```
