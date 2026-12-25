#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/catalogue.json" <<'JSON'
[{"id":1,"entityids":["CYP3A5"],"type":"DIPLOTYPE_PHENOTYPE","filename":"CYP3A5_Diplotype_Phenotype_Table.xlsx","url":"https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/CYP3A5_Diplotype_Phenotype_Table.xlsx","latest_change":"2000-01-01T00:00:00"},{"id":2,"entityids":["NUDT15"],"type":"DIPLOTYPE_PHENOTYPE","filename":"NUDT15_Diplotype_Phenotype_Table.xlsx","url":"https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/NUDT15_Diplotype_Phenotype_Table.xlsx","latest_change":"2000-01-01T00:00:00"},{"id":3,"type":"RECOMMENDATION","url":"https://example.invalid/not-fetched"}]
JSON
catalogue() { jq -e -f "$root/scripts/pgx_cpic_catalogue.jq" "$1"; }
catalogue "$work/catalogue.json" | jq -e 'length == 3 and ([.[]|select(.status=="eligible_reference_workbook")] | length)==2 and .[2].status=="metadata_only_other_type" and (.[2]|has("url")|not)' >/dev/null
for mutation in '.[0].entityids=["OTHER"]' '.[0].entityids=["CYP3A5","OTHER"]' '.[0].entityids=null' '.[0].url |= sub("files.cpicpgx.org";"other.example")' '.[0].url |= sub("2000-01-01";"current")' '.[0].url += "?other=true"' '.[0].latest_change=""' '.[0].filename="OTHER.xlsx"'; do
  jq "$mutation" "$work/catalogue.json" > "$work/changed.json"
  catalogue "$work/changed.json" | jq -e '.[0].status == "held_reference_identity" and (.[0]|has("url")|not) and .[1].status=="eligible_reference_workbook"' >/dev/null
done
for mutation in '. + [.[0]]' '.[0].id=0' '.[0].id="1"' '.[0].type=null' '[]' '{invalid:true}' 'reverse'; do
  jq "$mutation" "$work/catalogue.json" > "$work/changed.json"
  if catalogue "$work/changed.json" >/dev/null 2>&1; then
    printf 'Unexpected catalogue acceptance: %s\n' "$mutation" >&2
    exit 1
  fi
done
# The only additional identity is one fixed storage-only CPIC record.
cat > "$work/storage.json" <<'JSON'
[{"id":1405723,"entityids":["MT-RNR1"],"type":"DIPLOTYPE_PHENOTYPE","filename":"MT-RNR1_Diplotype_Phenotype_Table.xlsx","url":"https://files.cpicpgx.org/data/report/2026-12-11/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx","latest_change":"2026-12-11T11:02:02.87803"}]
JSON
catalogue "$work/storage.json" | jq -e '.[0].status=="eligible_storage_only" and .[0].gene=="MT-RNR1"' >/dev/null
for mutation in '.[0].entityids=["MT-RNR2"]' '.[0].id=1405724' '.[0].entityids=["MT-RNR1","OTHER"]' \
    '.[0].filename="OTHER.xlsx"' '.[0].url += "?alias=1"' '.[0].latest_change=null' \
    '.[0].url |= sub("2026-12-11";"2026-10-26")' '.[0].url |= sub("files.cpicpgx.org";"other.example")' \
    '.[0] |= (tostring | gsub("MT-RNR1";"ABCD") | fromjson)'; do
  jq "$mutation" "$work/storage.json" > "$work/changed.json"
  catalogue "$work/changed.json" | jq -e '.[0].status=="held_reference_identity" and (.[0]|has("url")|not)' >/dev/null
done
printf '%s\n' 'Catalogue and fixed storage identity checks passed'
