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
  https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx)
    if [[ "${STORAGE_FAILURE:-}" == transfer ]]; then exit 22; fi
    cp "$FIXTURE/older.xlsx" "$out"
    if [[ "${STORAGE_FAILURE:-}" == asset ]]; then cp "$FIXTURE/asset.xlsx" "$out"; fi
    if [[ "${STORAGE_FAILURE:-}" == size ]]; then printf 'x' >> "$out"; fi
    if [[ "${STORAGE_FAILURE:-}" == structure ]]; then rm -f "$out"; truncate -s 5436 "$out"; fi
    printf 200 ;;
  https://files.cpicpgx.org/data/report/2026-12-11/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx)
    cp "$FIXTURE/current.xlsx" "$out"; printf 200 ;;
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
# Include both fixed source dates for one storage-only identity. No clinical replay.
cat > "$work/last.json" <<'JSON'
[{"id":1405723,"entityids":["MT-RNR1"],"type":"DIPLOTYPE_PHENOTYPE","filename":"MT-RNR1_Diplotype_Phenotype_Table.xlsx","url":"https://files.cpicpgx.org/data/report/2026-12-11/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx","latest_change":"2026-12-11T11:02:02.87803"}]
JSON
python3 - "$work" <<'PYTEST'
import sys, zipfile
from pathlib import Path
work = Path(sys.argv[1])
for name, size in (("older.xlsx", 5436), ("current.xlsx", 5437), ("asset.xlsx", 5436)):
    data = (work / "valid.xlsx").read_bytes()
    target = work / name
    target.write_bytes(data)
    if name == "asset.xlsx":
        with zipfile.ZipFile(target, "a") as book:
            book.writestr("xl/media/figure.png", b"fixture")
    before = target.stat().st_size
    with zipfile.ZipFile(target, "a") as book:
        book.comment = b"x" * (size - before)
    assert target.stat().st_size == size
PYTEST
bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" 2026-12-11 >/dev/null
jq -e --arg first "$(sha256sum "$work/older.xlsx" | cut -d ' ' -f 1)" --arg last "$(sha256sum "$work/current.xlsx" | cut -d ' ' -f 1)" '
  .catalogue_count==201 and .attempted==3 and .status_counts.reference_bytes_observed_not_admitted==1
  and .publication==false and .scientific_acceptance==false and
  (.files[-1] | .id==1405723 and .status=="storage_pair_observed" and
   (has("source_profile")|not) and (has("native_reference_replay")|not) and
   all(.storage_observations[]; .embedded_assets==0) and
   [.storage_observations[].edition]==["2026-10-26","2026-12-11"] and
   [.storage_observations[].sha256]==[$first,$last] and
   [.storage_observations[].size_bytes]==[5436,5437])' "$work/receipt.json" >/dev/null
storage_pair() { jq -e -f "$root/scripts/pgx_cpic_storage.jq" "$1" >/dev/null; }
storage_pair "$work/receipt.json"
for mutation in '.files += [.files[-1]]' '.files[-1].source_profile={}' \
    '.files[-1].storage_observations |= reverse' '.files[-1].storage_observations[1].status="held_transfer"' \
    '.files[-1].storage_observations[1].sha256=null' '.files[-1].storage_observations[0].embedded_assets=1' \
    '.files[-1].storage_observations[0].sha256 += "\n"' '.files[-1].storage_observations[0].url += "?other"' \
    '.files[-1].storage_observations[0].reference_fidelity={}'; do
  jq "$mutation" "$work/receipt.json" > "$work/changed.json"
  if storage_pair "$work/changed.json"; then
    printf 'Unexpected storage evidence acceptance: %s\n' "$mutation" >&2
    exit 1
  fi
done
# jq can preserve an integral JSON number's decimal spelling. It must not
# change object scope, the storage size guard or the absence of profile fields.
sed -i 's/"id":1405723,/"id":1405723.0,/' "$work/last.json"
for failure in transfer size structure asset; do
  STORAGE_FAILURE="$failure" bash "$root/scripts/pgx_cpic_corpus.sh" "$work/receipt.json" 2026-12-11 >/dev/null
  jq -e '.files[-1] | .status=="held_storage_pair" and (.storage_observations|length)==2
    and all(.storage_observations[]; (has("source_profile") or has("reference_fidelity") or has("native_reference_replay"))|not)
    and (.storage_observations[0].status|startswith("held_"))
    and .storage_observations[1].status=="reference_bytes_observed_not_admitted"' "$work/receipt.json" >/dev/null
done
printf '%s\n' 'Transport, edition and independent storage checks passed'
