# Notices and modifications

This repository distributes a modified, quantized form of
`abhinand/MedEmbed-small-v0.1`.

## Upstream work

**MedEmbed-small-v0.1**

- Author: Abhinand Balachandran
- Source:
  <https://huggingface.co/abhinand/MedEmbed-small-v0.1>
- Source revision:
  `40a5850d046cfdb56154e332b4d7099b63e8d50e`
- Declared license: Apache License 2.0

The upstream model card reports `BAAI/bge-small-en-v1.5` as its base model.
That base model is declared under the MIT License. The applicable MIT
copyright and permission notice is retained in `LICENSE-BGE-MIT.txt`.

## Modifications

Saleh Mostafa / MedBrevia made the following changes on July 29, 2026:

- exported the pinned PyTorch encoder to ONNX opset 17;
- reproduced the upstream Sentence Transformers CLS pooling configuration;
- included L2 normalization in the ONNX graph;
- used dynamic batch and sequence axes;
- dynamically quantized model weights to per-channel signed INT8 with reduced
  range and symmetric weights using ONNX Runtime 1.23.2;
- omitted the reproducible FP32 intermediate from distribution to reduce size;
  and
- added provenance, integrity, reproduction, and numerical parity records.

No upstream author or project endorses this derivative, Smart Search for
Anki — Medical, MedBrevia, or Saleh Mostafa.
