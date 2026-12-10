#!/usr/bin/env bash
# Verify known reference-table lookups only; do not interpret novel or complex calls.
set -euo pipefail
umask 077
gene=$1 edition=$2 literal=$3 fidelity=$4 binary=$5 receipt=$6
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
jq -n --arg gene "$gene" --arg edition "$edition" '{status:"held_fidelity",gene:$gene,edition:$edition,native_support_admitted:false,scientific_acceptance:false,publication:false}' > "$receipt"
if ! jq -e --arg gene "$gene" --arg edition "$edition" '
  .gene==$gene and .edition==$edition and .status=="exact_reference_agreement" and .query_complete_at_retrieval==true and
  all(.comparison.simple,.comparison.literal_only; (.workbook_rows|type)=="number" and .workbook_rows>=0 and .workbook_rows==.primary_rows and .workbook_rows==.matching_labels)
' "$fidelity" >/dev/null; then exit 0; fi
simple=$(jq -er '.comparison.simple.workbook_rows' "$fidelity")
held=$(jq -er '.comparison.literal_only.workbook_rows' "$fidelity")
jq --argjson simple "$simple" --argjson held "$held" --arg hash "$(sha256sum "$fidelity" | cut -d ' ' -f 1)" '.status="held_projection" | .simple_rows=$simple | .literal_only_rows_held=$held | .fidelity_receipt_sha256=$hash' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
if ! jq -e --arg gene "$gene" --arg edition "$edition" --argjson simple "$simple" --argjson held "$held" '
  if .gene!=$gene or .version!=$edition or (.rows|type)!="array" or (.rows|length)!=($simple+$held) then error("reference identity") else . end
  | {gene,version,diplotypes:[.rows[] | select(.diplotype|test("^\\*[0-9]+/\\*[0-9]+$")) | . as $row
      | if (.source_label|startswith($gene+" ")|not) then error("label prefix") else . end
      | {diplotype,phenotype:(.source_label|ltrimstr($gene+" ")),diplotypekey:(reduce ($row.diplotype|split("/")[]) as $allele ({}; .[$allele]=((.[$allele]//0)+1)))}]}
  | if (.diplotypes|length)!=$simple then error("row count mismatch") else . end
' "$literal" > "$work/simple.json"; then exit 0; fi
if (( simple == 0 )); then
  jq '.status="held_no_simple_rows"' "$receipt" > "$work/receipt.json"
  mv "$work/receipt.json" "$receipt"
  exit 0
fi
if [[ ! -x $binary ]]; then
  jq '.status="held_native_binary_unavailable"' "$receipt" > "$work/receipt.json"
  mv "$work/receipt.json" "$receipt"
  exit 0
fi
hash=$(sha256sum "$work/simple.json" | cut -d ' ' -f 1)
jq --arg hash "$hash" '.status="held_native_replay" | .projection_sha256=$hash' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
if ! "$binary" --reference "$work/simple.json" --sha256 "$hash" --gene "$gene" --source-version "$edition" --replay > "$work/replay.json"; then exit 0; fi
if ! jq -e --arg gene "$gene" --arg edition "$edition" --arg hash "$hash" --argjson simple "$simple" '
  .status=="reference_replay_observed" and .gene==$gene and .source_version==$edition and .input_sha256==$hash and .reference_rows==$simple and .expected_lookups==($simple*2) and .matching_lookups==.expected_lookups and .mismatches==0 and .analysis_admitted==false and .source_claims_verified==false
' "$work/replay.json" >/dev/null; then exit 0; fi
jq --slurpfile replay "$work/replay.json" '.status="native_reference_replay_passed" | .replay=($replay[0]|{reference_rows,expected_lookups,matching_lookups,mismatches})' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
