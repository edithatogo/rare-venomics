# Qualification Parser Fuzzing Harness

This directory provides an Atheris-compatible fuzzing harness targeting
public statistical configuration, genomic binning, multiplicity, and
cross-modal record validators in `scripts/`.

Inputs are synthetic. Decoder rejections, including the runtime's integer
digit limit, are discarded before dispatch. Numeric adapters reject nonfinite
values and integers that cannot be represented as floats. Unexpected target
exceptions remain visible to the fuzzer.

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

Run the deterministic corpus and byte-mutation suite in the pinned project
environment:

```bash
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest scripts/tests/test_fuzz_qualification_parsers.py -v
```

These tests do not require Atheris. They check numeric rejection at every
adapter and preserve unexpected exceptions from the targets.

## Optional Atheris Execution

Use a separate environment with an Atheris-supported Python version and
`atheris` installed. The inspected [upstream documentation][atheris] supports
Python 3.11-3.14; the repository's Python 3.15.2 test runtime stays unchanged.

The entry point invokes `atheris.instrument_all()` before `Setup`, following
the documented route for already imported Python targets and callbacks.
For a bounded native smoke run:

```bash
python fuzz/fuzz_qualification_parsers.py -atheris_runs=1000
```

Retain the actual runtime versions, source and input hashes, command,
coverage-feedback output and runtime warnings with the run receipt. A bounded
smoke does not establish exhaustive coverage, sanitizer operation or provider
alert closure. Passing deterministic tests alone does not prove native fuzzing
execution.

[atheris]: https://github.com/google/atheris/blob/e36da74cf42b5834c4e31d7cabb58d796695d29f/README.md
