#!/usr/bin/env bash
# Compare public therapeutic reference exports, not patient calls or clinical predictions.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
gene=$1 edition=$2 workbook=$3 receipt=$4
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
api='https://api.cpicpgx.org/v1/diplotype'
jq -n --arg gene "$gene" --arg edition "$edition" --arg url "$api" --arg date "$(date -u +%FT%TZ)" \
  '{schema_version:1,status:"held_reference_identity",gene:$gene,edition:$edition,primary_url:$url,retrieved_at:$date,pages:[],query_complete_at_retrieval:false,live_database_version_unverified:true,native_support_admitted:false,scientific_acceptance:false,publication:false}' > "$receipt"
[[ $gene =~ ^[A-Z][A-Z0-9]{0,19}$ && $edition =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || exit 2
jq -e --arg gene "$gene" --arg edition "$edition" '.gene==$gene and .version==$edition and (.rows | type=="array" and length>0 and length<=100000)' "$workbook" >/dev/null
jq '.status="held_primary_pagination"' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
offset=0 total=0 pages=0 bytes=0
while :; do
  page=$(printf '%s/page-%04d.json' "$work" "$pages")
  http=$(curl --fail --silent --show-error --proto '=https' --connect-timeout 15 --max-time 30 --max-filesize 2097152 \
    --get --data-urlencode "genesymbol=eq.$gene" --data-urlencode 'select=genesymbol,diplotype,diplotypekey,generesult' \
    --data-urlencode 'order=diplotype.asc' --data-urlencode 'limit=1000' --data-urlencode "offset=$offset" \
    --header 'Prefer: count=exact' --dump-header "$work/headers" --output "$page" --write-out '%{http_code}' "$api") || exit 2
  if [[ $http != 200 && $http != 206 ]]; then exit 2; fi
  rows=$(jq -er 'if type=="array" and length>0 and length<=1000 then length else error("page shape") end' "$page")
  range=$(awk 'tolower($1)=="content-range:" {sub(/\r$/, "", $NF); value=$NF} END {print value}' "$work/headers")
  if [[ ! $range =~ ^(0|[1-9][0-9]{0,5})-(0|[1-9][0-9]{0,5})/([1-9][0-9]{0,5})$ ]]; then exit 2; fi
  start=${BASH_REMATCH[1]}; end=${BASH_REMATCH[2]}; reported=${BASH_REMATCH[3]}
  if (( offset == 0 )); then total=$reported; fi
  size=$(wc -c < "$page"); bytes=$((bytes + size))
  if (( total < 1 || total > 100000 || reported != total || start != offset || end != offset + rows - 1 || end >= total || bytes > 33554432 || pages >= 128 )); then exit 2; fi
  jq --arg range "$range" --arg hash "$(sha256sum "$page" | cut -d ' ' -f 1)" --argjson size "$size" '.pages += [{content_range:$range,sha256:$hash,bytes:$size}]' "$receipt" > "$work/receipt.json"
  mv "$work/receipt.json" "$receipt"
  offset=$((end + 1)); pages=$((pages + 1))
  if (( offset == total )); then break; fi
done
jq -s 'add' "$work"/page-*.json > "$work/primary.json"
test "$(jq 'length' "$work/primary.json")" -eq "$total"
jq --argjson total "$total" --argjson bytes "$bytes" --arg hash "$(sha256sum "$work/primary.json" | cut -d ' ' -f 1)" \
  '.status="held_primary_comparison" | .query_complete_at_retrieval=true | .primary_rows=$total | .primary_bytes=$bytes | .primary_assembled_sha256=$hash' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
jq -e --arg gene "$gene" --arg edition "$edition" --slurpfile primary "$work/primary.json" \
  -f "$root/scripts/pgx_cpic_literal_compare.jq" "$workbook" > "$work/comparison.json" || exit 2
jq --slurpfile comparison "$work/comparison.json" '.status=$comparison[0].status | .comparison=$comparison[0]' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
