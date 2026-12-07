#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export FIXTURE="$work"
mkdir "$work/bin"
cat > "$work/bin/curl" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
out= headers= offset=0
while (( $# )); do
  case "$1" in
    --output) out=$2; shift 2 ;;
    --dump-header) headers=$2; shift 2 ;;
    offset=*) offset=${1#offset=}; shift ;;
    *) url=$1; shift ;;
  esac
done
[[ $url == 'https://api.cpicpgx.org/v1/diplotype' ]] || exit 99
if [[ $offset == 0 ]]; then
  cp "$FIXTURE/first.json" "$out"
  printf 'Content-Range: 0-0/2\r\n' > "$headers"
else
  cp "$FIXTURE/last.json" "$out"
  printf 'Content-Range: %s\r\n' "${RANGE_OVERRIDE:-1-1/2}" > "$headers"
fi
printf 206
MOCK
chmod +x "$work/bin/curl"
export PATH="$work/bin:$PATH"
cat > "$work/workbook.json" <<'JSON'
{"gene":"EXAMPLE","version":"2000-01-01","rows":[{"diplotype":"*1/*2","source_label":"EXAMPLE invented A"},{"diplotype":"literal A","source_label":"EXAMPLE invented B"}]}
JSON
printf '%s\n' '[{"genesymbol":"EXAMPLE","diplotype":"*2/*1","diplotypekey":{"EXAMPLE":{"*1":1,"*2":1}},"generesult":"invented A"}]' > "$work/first.json"
printf '%s\n' '[{"genesymbol":"EXAMPLE","diplotype":"literal A","diplotypekey":{},"generesult":"invented B"}]' > "$work/last.json"
run() { bash "$root/scripts/pgx_cpic_fidelity.sh" EXAMPLE 2000-01-01 "$work/workbook.json" "$work/receipt.json"; }
run >/dev/null
jq -e '.status=="exact_reference_agreement" and .primary_rows==2 and (.pages|length)==2 and .query_complete_at_retrieval==true and .comparison.simple.matching_labels==1 and .comparison.literal_only.matching_labels==1' "$work/receipt.json" >/dev/null
for range in '1-1/3' '0-0/2' '1-1/*' '01-1/2'; do
  if RANGE_OVERRIDE="$range" run >/dev/null 2>&1; then printf 'Unexpected range acceptance: %s\n' "$range" >&2; exit 1; fi
  jq -e '.status=="held_primary_pagination" and (.pages|length)==1 and .query_complete_at_retrieval==false' "$work/receipt.json" >/dev/null
done
jq '.[0].generesult="changed"' "$work/last.json" > "$work/changed.json"; mv "$work/changed.json" "$work/last.json"
run >/dev/null
jq -e '.status=="reference_disagreement_or_hold" and .comparison.literal_only.different_labels==1' "$work/receipt.json" >/dev/null
jq '.[0].genesymbol="OTHER"' "$work/last.json" > "$work/changed.json"; mv "$work/changed.json" "$work/last.json"
if run >/dev/null 2>&1; then printf 'Unexpected primary identity acceptance\n' >&2; exit 1; fi
jq -e '.status=="held_primary_comparison" and .query_complete_at_retrieval==true' "$work/receipt.json" >/dev/null
printf '%s\n' '7 invented paginated fidelity cases passed'
