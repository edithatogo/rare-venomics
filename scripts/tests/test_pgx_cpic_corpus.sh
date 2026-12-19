#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export FIXTURE="$work" GITHUB_SHA=synthetic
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
case "$url" in
  https://api.cpicpgx.org/v1/file_status)
    if [[ $offset == 0 ]]; then
      cp "$FIXTURE/first.json" "$out"
      printf 'Content-Range: 0-199/201\r\n' > "$headers"
    else
      cp "$FIXTURE/last.json" "$out"
      printf 'Content-Range: %s\r\n' "${RANGE_OVERRIDE:-200-200/201}" > "$headers"
    fi
    printf 206 ;;
  https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/CYP3A5_Diplotype_Phenotype_Table.xlsx)
    cp "$FIXTURE/valid.xlsx" "$out"; printf 200 ;;
  https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/NUDT15_Diplotype_Phenotype_Table.xlsx)
    printf bad > "$out"; printf 200 ;;
  *) exit 99 ;;
esac
MOCK
chmod +x "$work/bin/curl"
export PATH="$work/bin:$PATH"
jq -n '[range(1;201)|{id:.,type:"RECOMMENDATION"}] | .[0]={id:1,type:"DIPLOTYPE_PHENOTYPE",entityids:["CYP3A5"],filename:"CYP3A5_Diplotype_Phenotype_Table.xlsx",url:"https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/CYP3A5_Diplotype_Phenotype_Table.xlsx",latest_change:"2000-01-01"}' > "$work/first.json"
jq -n '[{id:201,type:"DIPLOTYPE_PHENOTYPE",entityids:["NUDT15"],filename:"NUDT15_Diplotype_Phenotype_Table.xlsx",url:"https://files.cpicpgx.org/data/report/2000-01-01/diplotype_phenotype/NUDT15_Diplotype_Phenotype_Table.xlsx",latest_change:"2000-01-01"}]' > "$work/last.json"
python3 - "$work/valid.xlsx" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w") as book:
    for name in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
        book.writestr(name, "<fixture/>")
PY
bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" >/dev/null
jq -e '.status=="corpus_acquisition_observed" and .catalogue_count==201 and (.pages|length)==2 and .attempted==2 and .status_counts.reference_bytes_observed_not_admitted==1 and .status_counts.held_workbook_structure==1 and .status_counts.metadata_only_other_type==199 and .profile_counts.held_unpinned_source==1 and .publication==false' "$work/receipt.json" >/dev/null
for range in '200-200/202' '199-199/201' '200-200/*' '0200-200/201'; do
  if RANGE_OVERRIDE="$range" bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" >/dev/null 2>&1; then
    printf 'Unexpected range acceptance: %s\n' "$range" >&2; exit 1
  fi
  jq -e '.status=="held_catalogue" and (.files|length)==0' "$work/receipt.json" >/dev/null
done
# Historical and successor selectors remain separate; neither trusts the invented source.
bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" 2026-12-11 >/dev/null
jq -e '.pin_edition=="2026-12-11" and .profile_counts.held_unpinned_source==1 and .scientific_acceptance==false' "$work/receipt.json" >/dev/null
if bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" unreviewed-edition >/dev/null 2>&1; then
  printf '%s\n' 'Unexpected pin-edition acceptance' >&2; exit 1
fi
printf '%s\n' '7 invented transport and edition cases passed'
