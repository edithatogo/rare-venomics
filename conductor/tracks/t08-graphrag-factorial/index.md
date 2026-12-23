# T08 — Medallion-first layered GraphRAG and factorial pipeline

Owner direction on 18 December 2026 establishes a hosted-only,
zero-local-persistence architecture: all datasets are backed up to Hugging
Face via GitHub Actions, and all workflows execute on GitHub Actions. In
keeping with the medallion approach, the Bronze backup, harmonized Silver
feature lake, and Layered Hybrid GraphRAG (Layers 0–2) are completed **before**
scaling automated factorial analyses.

- [Specification and architectural contract](spec.md)
- [Four-phase execution plan](plan.md)
- [Open-data toxinology and toxicology capability roadmap](open-toxinology-roadmap.md)
  (V01/V02/T06 discovery, analytics, economic synthesis and conditional Platinum)
- [Machine-readable milestone graph](../../dependencies.json)
- [Cross-stream capability crosswalk](../../capability-crosswalk.md)
- [Effective policy](../../policy/current.md)
- [Work-package delivery workflow](../../workflow.md)

This track defines the planned engineering sequence and architectural
boundaries. It does not change existing scientific admission, frozen
protocols, or milestone readiness in `dependencies.json`.
