#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/workbook.json" <<'JSON'
{"gene":"EXAMPLE","version":"2000-01-01","rows":[{"diplotype":"*1/*2","source_label":"EXAMPLE invented A"},{"diplotype":"*1/*1","source_label":"EXAMPLE invented B"},{"diplotype":"literalA/literalB","source_label":"EXAMPLE invented C"},{"diplotype":"another literal","source_label":"EXAMPLE invented D"}]}
JSON
cat > "$work/primary.json" <<'JSON'
[{"genesymbol":"EXAMPLE","diplotype":"*2/*1","diplotypekey":{"EXAMPLE":{"*1":1,"*2":1}},"generesult":"invented A"},{"genesymbol":"EXAMPLE","diplotype":"*1/*1","diplotypekey":{"EXAMPLE":{"*1":2}},"generesult":"invented B"},{"genesymbol":"EXAMPLE","diplotype":"literalA/literalB","diplotypekey":{},"generesult":"invented C"},{"genesymbol":"EXAMPLE","diplotype":"another literal","diplotypekey":{},"generesult":"invented D"}]
JSON
compare() {
  jq -e --arg gene EXAMPLE --arg edition 2000-01-01 --slurpfile primary "$1" -f "$root/scripts/pgx_cpic_literal_compare.jq" "${2:-$work/workbook.json}"
}
compare "$work/primary.json" | jq -e '.status=="exact_reference_agreement" and .simple.matching_labels==2 and .literal_only.matching_labels==2 and .native_support_admitted==false and ([..|strings|select(contains("invented") or contains("literalA"))]|length)==0' >/dev/null
jq '.[2].diplotype="literalB/literalA" | .[0].generesult="changed"' "$work/primary.json" > "$work/changed.json"
compare "$work/changed.json" | jq -e '.status=="reference_disagreement_or_hold" and .simple.different_labels==1 and .literal_only.primary_only==1 and .literal_only.workbook_only==1' >/dev/null
jq '. + [.[2]]' "$work/primary.json" > "$work/changed.json"
compare "$work/changed.json" | jq -e '.literal_only.ambiguous_key_groups==1 and .literal_only.held_primary_rows==2 and .literal_only.held_workbook_rows==1 and .simple.matching_labels==2' >/dev/null
jq '.rows += [.rows[0]]' "$work/workbook.json" > "$work/changed-workbook.json"
compare "$work/primary.json" "$work/changed-workbook.json" | jq -e '.simple.ambiguous_key_groups==1 and .simple.held_workbook_rows==2 and .simple.held_primary_rows==1 and .literal_only.matching_labels==2' >/dev/null
for mutation in '.[0].genesymbol="OTHER"' '.[0].diplotypekey={}' '.[0].diplotypekey.EXAMPLE["*1"]="1"' '.[0].generesult=" "' '.[0].diplotype=null' '[]'; do
  jq "$mutation" "$work/primary.json" > "$work/changed.json"
  if compare "$work/changed.json" >/dev/null 2>&1; then printf 'Unexpected acceptance: %s\n' "$mutation" >&2; exit 1; fi
done
for mutation in '.gene="OTHER"' '.version="1999-01-01"' '.rows[0].source_label="OTHER invented A"' '.rows[0].source_label="EXAMPLE "' '.rows[0].diplotype=" "' '.rows=[]'; do
  jq "$mutation" "$work/workbook.json" > "$work/changed-workbook.json"
  if compare "$work/primary.json" "$work/changed-workbook.json" >/dev/null 2>&1; then printf 'Unexpected acceptance: %s\n' "$mutation" >&2; exit 1; fi
done
printf '%s\n' '16 invented literal comparison checks passed'
