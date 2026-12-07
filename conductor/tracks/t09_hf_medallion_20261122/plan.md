# T09 plan

- [x] Consume reviewed T08 catalogue and original three-archive receipts.
- [x] Prepare minimal medallion release manifest, exact source notices and official Hub publisher.
- [x] Test manifest/failure checks and trusted local workflow definitions; distinguish configuration from an actual owner-device run.
- [x] Independent Ponytail review and GitHub source publication (PR #7); subsequently correct the two card metadata fields rejected by the live Hub validator and rehash/recheck the prospective release.
- [x] Publish and verify the 13-object metadata subset plus its manifest through the Hub editor and official read-only API, at `3f1cb8e64d8e31e7e40773441ba6266714569d05`.
- [x] Register the canonical metadata-only estate entry at `bc551011281caabca9cc2d6e37a72459d8367242`, preserving all 78 existing entries.
- [ ] Transfer the three original archives and verify the complete release. The owner-authorised source-bound hosted OIDC route is now configured for qualification through the existing publication workflow. Require actual complete byte verification and immutable read-back. Historical HTTP 402 and browser transport failures remain recorded; an official owner runner is a conditional fallback.
- [ ] Reconcile notices to the actual full release, verify immutable Hub paths/hashes and update the estate status.
- [ ] Archive full T09 only after its original full-publication acceptance passes. Metadata-only publication does not satisfy raw mirroring.

Evidence: [publication and remaining task](../../../research/qualification/hf-metadata-publication-2026-11-22.md), [14-object read-back](../../../research/qualification/hf-metadata-publication-2026-11-22.json), [estate read-back](../../../research/qualification/hf-estate-publication-2026-11-22.json). No scientific or official owner-device admission follows from this infrastructure work.

## Remaining executable batch

**Owner:** the T09 implementer owns the registered-manifest source acquisition, native Trusted Publisher execution, immutable read-back and estate receipt. The actual V01 OIDC canary has passed. Use the free standard hosted route for the exact approved GEO originals; retain the official-device route only for a demonstrated fallback need. Do not buy remote compute.

1. Pin reviewed main and run the strict verification command from [tracks.md](../../tracks.md#executing-one-ready-batch). Confirm `research/releases/2026-12-08-geo-originals/manifest.json` against the original three archive objects in `research/releases/2026-11-22/manifest.json`: source URLs, byte counts and SHA-256 are unchanged. Preserve the historical published metadata subset at its immutable revision; reconcile only the explicitly selected current notices against their known preimages.
2. In the selected trusted environment, run the existing `publisher.py` default dry-run using `--manifest research/releases/2026-12-08-geo-originals/manifest.json --root . --data-root <explicit-cache-root> --receipt <outside-inputs-dry-run.json>`, through `uv run --project tools/hf-release --frozen --python 3.15.2 python`. If originals are absent, use its existing `--fetch-sources` path. Pass only when all allowlisted inputs match; a download listing or partial transfer is insufficient.
3. Invoke the existing `publish-hf.yml` trusted hosted pipeline on reviewed main, using the new source-bound GEO-originals supplement to preserve the differing metadata notices already published. Its publisher receives the exact source revision, uses the official Hub client and guards the parent commit. Retain the job's publication/failure artifact. A failed run with an observed Hub commit must be investigated by immutable read-back before any retry; do not claim that no mutation occurred.
4. Verify every allowlisted destination and both generated release records at the returned immutable Hub revision. Match sizes and LFS SHA-256 or Git blob IDs as implemented, and retain local SHA-256 provenance. Record the reviewed GitHub SHA, Hub SHA, full object count, source archive outcomes and check command in the new publication receipt. Pass only if all three original raw archives, the complete supplement release and the preserved historical catalogue verify; assess the separately reviewed current notice release independently. Do not require replacement by the intentionally different metadata bytes in the old full-manifest draft.
5. Update only the existing canonical estate entry from metadata-only to the observed complete release, preserving unrelated entries. Check the estate schema and read back the new commit. Reconcile notices to what was actually published; do not label biological Silver matrices or Gold analyses as present.
6. Review the complete release against `spec.md`; only then mark the remaining boxes complete and archive T09 using `conductor/workflow.md`. Leave T00 device/scientific milestones open unless their own evidence independently passes.

The values in angle brackets are environment-specific paths chosen by the operator, not literal runnable arguments. The exact full publisher command is already documented in `tools/hf-release/README.md`; this plan does not introduce a second publication interface.

## 7 December — publisher hardening and retained publication hold

The [dated engineering review](../../../research/qualification/engineering-acceptance-2026-12-07.md)
and [actual publisher receipt](../../../research/qualification/publisher-hardening-2026-12-07/publisher-hardening.json)
record strict manifest parsing, exclusive local archive finalisation and 35
passing focused tests. Historical release bytes and the published metadata
subset are preserved. Small Git regression fixtures do not satisfy default HF
preservation or full transfer; the existing authenticated release/read-back,
source-rights/dataset-licence and notice/estate criteria above remain required.


### 7 December — acquisition and preservation follow-up

- [ ] Reconcile the expiring native reference artifact and eligible source-specific Hub releases using [the acquisition and retention plan](../../../research/acquisition-orchestration-2026-12-07.md). Preserve source-linked Bronze and credential/rights holds until exact remote read-back; do not treat this as full raw mirror acceptance.

## 8 December — arrival and experiment lifecycle

- [x] Receive [actual V01 OIDC publication and six-object read-back](../../../research/qualification/hf-trusted-publisher-2026-12-08/README.md).
- [ ] Qualify [registered input release acquisition, bounded DAG/factor planning and generated output publication](../../../research/experiments/README.md) with actual trusted-main execution and immutable HF read-back.
- [ ] Replay the complete retained T07 synthetic input from HF through the existing receiver/projector, retaining run/attempt identity, complete Gold, report and output-bound interpretation in both requested forms.
- [ ] Confirm scheduled reconciliation is idempotent, preserves failed/held cells and cannot trigger from its own Gold outputs.
- [ ] Reconcile current notices/estate and source dispositions against the actual accepted releases. Scientific admission remains with the consuming tracks.
