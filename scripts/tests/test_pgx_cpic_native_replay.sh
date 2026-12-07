#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/literal.json" <<'JSON'
{"gene":"SYNTHETIC","version":"2000-01-01","rows":[{"diplotype":"*1/*1","source_label":"SYNTHETIC invented A"},{"diplotype":"*3/*1","source_label":"SYNTHETIC invented B"},{"diplotype":"other/literal","source_label":"SYNTHETIC invented C"}]}
JSON
cat > "$work/fidelity.json" <<'JSON'
{"gene":"SYNTHETIC","edition":"2000-01-01","status":"exact_reference_agreement","query_complete_at_retrieval":true,"primary_assembled_sha256":"invented","comparison":{"simple":{"workbook_rows":2,"primary_rows":2,"matching_labels":2},"literal_only":{"workbook_rows":1,"primary_rows":1,"matching_labels":1}}}
JSON
cat > "$work/mock" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
file= hash= gene= version= replay=false
while (($#)); do
  case "$1" in
    --reference) file=$2; shift 2 ;;
    --sha256) hash=$2; shift 2 ;;
    --gene) gene=$2; shift 2 ;;
    --source-version) version=$2; shift 2 ;;
    --replay) replay=true; shift ;;
    *) exit 9 ;;
  esac
done
test "$replay" = true
test "$(sha256sum "$file" | cut -d ' ' -f 1)" = "$hash"
jq -e --arg gene "$gene" --arg version "$version" '.gene==$gene and .version==$version and .diplotypes==[{diplotype:"*1/*1",diplotypekey:{"*1":2},phenotype:"invented A"},{diplotype:"*3/*1",diplotypekey:{"*3":1,"*1":1},phenotype:"invented B"}]' "$file" >/dev/null
jq -n --arg gene "$gene" --arg version "$version" --arg hash "$hash" '{status:"reference_replay_observed",gene:$gene,source_version:$version,input_sha256:$hash,reference_rows:2,expected_lookups:4,matching_lookups:4,mismatches:0,analysis_admitted:false,source_claims_verified:false}'
MOCK
chmod +x "$work/mock"
run() {
  bash "$root/scripts/pgx_cpic_native_replay.sh" SYNTHETIC 2000-01-01 "$work/literal.json" "$1" "$2" "$work/receipt.json"
}
run "$work/fidelity.json" "$work/mock"
jq -e '.status=="native_reference_replay_passed" and .simple_rows==2 and .literal_only_rows_held==1 and .replay.matching_lookups==4 and .native_support_admitted==false' "$work/receipt.json" >/dev/null
for mutation in '.status="reference_disagreement_or_hold"' '.gene="OTHER"' '.query_complete_at_retrieval=false' '.comparison.simple.matching_labels=1'; do
  jq "$mutation" "$work/fidelity.json" > "$work/bad.json"
  run "$work/bad.json" "$work/mock"
  jq -e '.status=="held_fidelity" and .native_support_admitted==false' "$work/receipt.json" >/dev/null
done
jq '.comparison.simple={workbook_rows:0,primary_rows:0,matching_labels:0} | .comparison.literal_only={workbook_rows:3,primary_rows:3,matching_labels:3}' "$work/fidelity.json" > "$work/zero.json"
run "$work/zero.json" "$work/mock"
jq -e '.status=="held_projection"' "$work/receipt.json" >/dev/null
run "$work/fidelity.json" "$work/absent"
jq -e '.status=="held_native_binary_unavailable"' "$work/receipt.json" >/dev/null
jq '.rows=[.rows[2]]' "$work/literal.json" > "$work/only-literal.json"
jq '.comparison.simple={workbook_rows:0,primary_rows:0,matching_labels:0} | .comparison.literal_only={workbook_rows:1,primary_rows:1,matching_labels:1}' "$work/fidelity.json" > "$work/only-literal-fidelity.json"
bash "$root/scripts/pgx_cpic_native_replay.sh" SYNTHETIC 2000-01-01 "$work/only-literal.json" "$work/only-literal-fidelity.json" "$work/mock" "$work/receipt.json"
jq -e '.status=="held_no_simple_rows" and .literal_only_rows_held==1' "$work/receipt.json" >/dev/null
sed 's/matching_lookups:4,mismatches:0/matching_lookups:3,mismatches:1/' "$work/mock" > "$work/bad-native"
chmod +x "$work/bad-native"
run "$work/fidelity.json" "$work/bad-native"
jq -e '.status=="held_native_replay" and .native_support_admitted==false' "$work/receipt.json" >/dev/null
printf '%s\n' '9 invented native replay boundary cases passed'
