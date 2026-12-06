#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/bundled.json" <<'JSON'
{"gene":"CYP3A5","version":"2026-07-13-11-40","diplotypes":[{"diplotype":"*1/*1","diplotypekey":{"*1":2},"phenotype":"Invented A"},{"diplotype":"*1/*3","diplotypekey":{"*1":1,"*3":1},"phenotype":"Indeterminate"}]}
JSON
cat > "$work/primary.json" <<'JSON'
[{"genesymbol":"CYP3A5","diplotype":"*3/*1","diplotypekey":{"CYP3A5":{"*3":1,"*1":1}},"generesult":"Indeterminate"},{"genesymbol":"CYP3A5","diplotype":"*1/*1","diplotypekey":{"CYP3A5":{"*1":2}},"generesult":"Invented A"}]
JSON
compare() {
  jq -e --slurpfile primary "$1" -f "$root/scripts/pgx_reference_compare.jq" "${2:-$work/bundled.json}"
}
compare "$work/primary.json" | jq -e '.status == "exact_source_agreement" and .shared_keys == 2 and .matching_labels == 2 and .different_labels == 0 and .primary_only == 0 and .bundled_only == 0 and .scientific_acceptance == false' > /dev/null
jq '.[0].generesult = "Invented B"' "$work/primary.json" > "$work/changed.json"
compare "$work/changed.json" | jq -e '.status == "source_disagreement" and .matching_labels == 1 and .different_labels == 1' > /dev/null
jq '.[0] = {genesymbol:"CYP3A5",diplotype:"*1/*7",diplotypekey:{CYP3A5:{"*1":1,"*7":1}},generesult:"Invented B"}' "$work/primary.json" > "$work/changed.json"
compare "$work/changed.json" | jq -e '.status == "source_disagreement" and .shared_keys == 1 and .primary_only == 1 and .bundled_only == 1' > /dev/null
for mutation in '. + [.[0]]' '.[0].diplotypekey = {CYP3A5:{"*1":2}}' '.[0].genesymbol = "OTHER"' '.[0].diplotype = "*1/."' '.[0].generesult = " "' '[]' '.[0].diplotypekey = .[0].diplotypekey.CYP3A5' '.[0].diplotypekey.OTHER = {"*1":2}' '.[0].diplotypekey = {OTHER: .[0].diplotypekey.CYP3A5}' '.[0].diplotypekey.CYP3A5["*1"] = "1"'; do
  jq "$mutation" "$work/primary.json" > "$work/changed.json"
  if compare "$work/changed.json" > /dev/null 2>&1; then
    printf 'Unexpected acceptance: %s\n' "$mutation" >&2
    exit 1
  fi
done
jq '.diplotypes[0].diplotypekey = {CYP3A5: .diplotypes[0].diplotypekey}' "$work/bundled.json" > "$work/changed-bundled.json"
if compare "$work/primary.json" "$work/changed-bundled.json" > /dev/null 2>&1; then
  printf '%s\n' 'Unexpected acceptance of nested bundled key' >&2
  exit 1
fi
# A dated primary workbook is not the bundled source edition.
jq '.version = "2026-10-26"' "$work/bundled.json" > "$work/dated.json"
jq -e --arg reference_version '2026-10-26' --slurpfile primary "$work/primary.json" \
  -f "$root/scripts/pgx_reference_compare.jq" "$work/dated.json" \
  | jq -e '.status == "exact_source_agreement" and .matching_labels == 2' > /dev/null
if compare "$work/primary.json" "$work/dated.json" > /dev/null 2>&1; then
  printf '%s\n' 'Unexpected acceptance of changed reference version' >&2
  exit 1
fi
if jq -e --arg reference_version '2026-10-25' --slurpfile primary "$work/primary.json" \
  -f "$root/scripts/pgx_reference_compare.jq" "$work/dated.json" > /dev/null 2>&1; then
  printf '%s\n' 'Unexpected acceptance of wrong dated reference version' >&2
  exit 1
fi
printf '%s\n' '17 invented-input comparison checks passed'
