#!/usr/bin/env bash
# Read-only public clinical reference acquisition; never execute or publish payloads.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
receipt=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
api='https://api.cpicpgx.org/v1/file_status'
edition="${2:-2026-10-26}"
case "$edition" in
  2026-10-26) pins="$root/research/registries/t06-cpic-corpus-pins-2026-12-06.json" ;;
  2026-12-11) pins="$root/research/registries/t06-cpic-corpus-pins-2026-12-19.json" ;;
  *) echo "Unknown pinned corpus edition" >&2; exit 2 ;;
esac
jq -n --arg revision "$GITHUB_SHA" --arg date "$(date -u +%FT%TZ)" --arg api "$api" \
  --arg edition "$edition" --arg pin_hash "$(sha256sum "$pins" | cut -d ' ' -f 1)" \
  '{schema_version:1,status:"held_catalogue",source_revision:$revision,retrieved_at:$date,api:$api,pin_edition:$edition,pin_register_sha256:$pin_hash,publication:false,scientific_acceptance:false,live_database_version_unverified:true,pages:[],files:[]}' > "$receipt"
offset=0
total=0
pages=0
while :; do
  page=$(printf '%s/page-%04d.json' "$work" "$pages")
  http=$(curl --fail --silent --show-error --proto '=https' --connect-timeout 15 --max-time 60 --max-filesize 2097152 \
    --get --data-urlencode 'select=id,entityids,type,filename,url,latest_change' \
    --data-urlencode 'order=id.asc' --data-urlencode 'limit=200' --data-urlencode "offset=$offset" \
    --header 'Prefer: count=exact' --dump-header "$work/headers" --output "$page" --write-out '%{http_code}' "$api") || exit 2
  if [[ $http != 200 && $http != 206 ]]; then exit 2; fi
  rows=$(jq -er 'if type=="array" and length>0 and length<=200 then length else error("page shape") end' "$page")
  range=$(awk 'tolower($1)=="content-range:" {sub(/\r$/, "", $NF); value=$NF} END {print value}' "$work/headers")
  if [[ ! $range =~ ^(0|[1-9][0-9]{0,4})-(0|[1-9][0-9]{0,4})/([1-9][0-9]{0,4})$ ]]; then exit 2; fi
  start=${BASH_REMATCH[1]}; end=${BASH_REMATCH[2]}; reported=${BASH_REMATCH[3]}
  if (( offset == 0 )); then total=$reported; fi
  if (( total < 1 || total > 5000 || reported != total || start != offset || end != offset + rows - 1 || end >= total )); then exit 2; fi
  jq --arg range "$range" --arg hash "$(sha256sum "$page" | cut -d ' ' -f 1)" '.pages += [{content_range:$range,sha256:$hash}]' "$receipt" > "$work/receipt.json"
  mv "$work/receipt.json" "$receipt"
  offset=$((end + 1)); pages=$((pages + 1))
  if (( offset == total )); then break; fi
done
jq -s 'add' "$work"/page-*.json > "$work/catalogue.json"
test "$(jq 'length' "$work/catalogue.json")" -eq "$total"
jq -e -f "$root/scripts/pgx_cpic_catalogue.jq" "$work/catalogue.json" > "$work/selection.json"
jq --argjson count "$total" --slurpfile files "$work/selection.json" '.status="catalogue_complete_at_retrieval" | .catalogue_count=$count | .files=$files[0]' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
# Keep a single catalogue row and separate dated observations. The earlier
# public file is a reviewed static endpoint, not a replay of the October API.
jq -c '.[] |
  if .status=="eligible_reference_workbook" then .
  elif .status=="eligible_storage_only" then
    {id,status,edition:"2026-10-26",expected_bytes:5436,
     url:"https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx"},
    {id,status,edition:"2026-12-11",expected_bytes:5437,url}
  else empty end' "$work/selection.json" > "$work/queue.jsonl"

record_workbook() {
  jq --argjson item "$item" --slurpfile result "$work/file.json" '
    (.files[] | select(.id==$item.id)) |=
      if $item.status=="eligible_storage_only" then
        .storage_observations += [($item | {edition,url}) + $result[0]]
        | .status = (if (.storage_observations|length)==2 and
              all(.storage_observations[]; .status=="reference_bytes_observed_not_admitted")
            then "storage_pair_observed" else "held_storage_pair" end)
      else . + $result[0] end' "$receipt" > "$work/receipt.json"
  mv "$work/receipt.json" "$receipt"
}

# ponytail: sequential bounded downloads; expand only for a measured source budget need.
bytes=0
attempted=0
while IFS= read -r item; do
  purpose=$(jq -er '.status' <<< "$item")
  url=$(jq -er '.url' <<< "$item")
  if (( attempted >= 128 || bytes >= 33554432 - 2097152 )); then
    printf '%s\n' '{"status":"held_batch_budget"}' > "$work/file.json"
    record_workbook
    continue
  fi
  attempted=$((attempted + 1))
  path="$work/source.xlsx"
  rm -f "$path" "$work/literal-reference.json" "$work/fidelity.json" "$work/native-replay.json"
  if ! http=$(curl --fail --silent --show-error --proto '=https' --connect-timeout 15 --max-time 60 --max-filesize 2097152 --output "$path" --write-out '%{http_code}' "$url") || [[ $http != 200 ]]; then
    printf '%s\n' '{"status":"held_transfer"}' > "$work/file.json"
    record_workbook
    continue
  fi
  size=$(wc -c < "$path")
  bytes=$((bytes + size))
  python3 - "$path" "$work/file.json" "$purpose" <<'PY'
import hashlib
import json
import sys
import zipfile
from pathlib import Path, PurePosixPath

source, output = map(Path, sys.argv[1:3])
data = source.read_bytes()
result = {"status": "held_workbook_structure", "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
try:
    with zipfile.ZipFile(source) as book:
        entries = book.infolist()
        names = [entry.filename for entry in entries]
        expanded = sum(entry.file_size for entry in entries)
        if not (0 < len(data) <= 2 * 1024 * 1024 and 0 < len(entries) <= 512 and
                len(set(names)) == len(names) and expanded <= 16 * 1024 * 1024 and
                all(not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts and
                    "\\" not in name and not name.lower().endswith("vbaproject.bin") and
                    not name.lower().startswith("xl/externallinks/") for name in names) and
                {"[Content_Types].xml", "xl/workbook.xml"}.issubset(names) and
                any(name.startswith("xl/worksheets/sheet") and name.endswith(".xml") for name in names) and
                book.testzip() is None):
            raise ValueError("workbook archive contract")
        if sys.argv[3] == "eligible_storage_only":
            result["embedded_assets"] = sum(
                name.lower().startswith(("xl/media/", "xl/embeddings/", "xl/drawings/"))
                for name in names
            )
            if result["embedded_assets"]:
                raise ValueError("separate embedded asset review required")
        result.update(status="reference_bytes_observed_not_admitted", zip_members=len(entries), uncompressed_bytes=expanded)
except (zipfile.BadZipFile, ValueError, RuntimeError, OSError) as exc:
    result["structure_hold"] = type(exc).__name__
output.write_text(json.dumps(result), encoding="utf-8")
PY
  if [[ "$purpose" == eligible_storage_only ]]; then
    if [[ "$size" != "$(jq -er '.expected_bytes' <<< "$item")" ]]; then
      jq '.status="held_storage_size"' "$work/file.json" > "$work/size.json"
      mv "$work/size.json" "$work/file.json"
    fi
    record_workbook
    continue
  fi
  id=$(jq -er '.id' <<< "$item")
  if jq -e '.status == "reference_bytes_observed_not_admitted"' "$work/file.json" >/dev/null; then
    if jq -e --argjson item "$item" --slurpfile result "$work/file.json" '
      any(.files[]; .id == $item.id and .gene == $item.gene and .url == $item.url and
        .latest_change == $item.latest_change and .size_bytes == $result[0].size_bytes and
        .sha256 == $result[0].sha256)
    ' "$pins" >/dev/null; then
      PYTHONPATH="$root/scripts" python3 - "$path" "$work/file.json" "$(jq -er '.gene' <<< "$item")" "$work/literal-reference.json" "$edition" <<'PYPROFILE'
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from itertools import islice
from pathlib import Path

from lysosomal_workbook_design import iter_rows, literal, prepare
from lysosomal_workbook_structure import sheet_targets, xml
from pgx_workbook_reference import profile_diplotypes

source, output = map(Path, sys.argv[1:3])
gene = sys.argv[3]
literal_reference = Path(sys.argv[4])
edition = sys.argv[5]
result = json.loads(output.read_text())
try:
    with zipfile.ZipFile(source) as book:
        sheets, strings = prepare(book)
        selected = [target for name, state, target in sheet_targets(book)
                    if name == "Diplotypes" and state == "visible"]
        if len(selected) != 1 or sheets.get("Diplotypes") != selected[0]:
            raise ValueError("unexpected visible worksheet")
        target = selected[0]
        xml(book, target)
        rows = list(islice(iter_rows(book, target, strings), 100001))
        if len(rows) > 100000 or any(token[2] is not None or token[0] == "e"
                                     for _, cells in rows for token in cells.values()):
            raise ValueError("worksheet budget, formula or error-cell hold")
        projected = []
        for number, cells in rows:
            row = {column: literal(token) for column, token in cells.items()}
            score = cells.get(2)
            if number > 1 and score is not None and score[1] not in (None, ""):
                row[2] = "present"
            projected.append((number, row))
        profile = profile_diplotypes(projected, gene)
        # Ephemeral literal projection only; no genotype inference or score calculation.
        if not any(profile[field] for field in (
            "missing_pairs", "invalid_label_rows", "unexpected_column_rows", "noncontiguous_rows"
        )):
            literal_reference.write_text(json.dumps({
                "gene": gene, "version": edition,
                "rows": [{"diplotype": row.get(1), "source_label": row.get(3)}
                         for _, row in projected[1:]],
            }), encoding="utf-8")
except (ValueError, KeyError, ET.ParseError, zipfile.BadZipFile, RuntimeError, OSError) as exc:
    profile = {"status": "held_workbook_profile", "error_type": type(exc).__name__,
               "native_support_admitted": False, "scientific_acceptance": False}
profile["pinned_source_verified"] = True
result["source_profile"] = profile
output.write_text(json.dumps(result), encoding="utf-8")
PYPROFILE
      if [[ -f "$work/literal-reference.json" ]] && jq -e '
        .source_profile.status == "simple_literal_shape_observed" or
        .source_profile.status == "held_non_simple_or_invalid_shape"
      ' "$work/file.json" >/dev/null; then
        # A failed primary request or comparison leaves a scoped disposition, not a successful result.
        if ! bash "$root/scripts/pgx_cpic_fidelity.sh" "$(jq -er '.gene' <<< "$item")" "$edition" \
          "$work/literal-reference.json" "$work/fidelity.json"; then
          echo "Primary comparison held for artifact $id" >&2
        fi
        if ! jq -e 'type == "object" and (.status | type == "string")' "$work/fidelity.json" >/dev/null 2>&1; then
          printf '%s\n' '{"status":"held_fidelity_execution","scientific_acceptance":false,"native_support_admitted":false}' > "$work/fidelity.json"
        fi
        jq --slurpfile fidelity "$work/fidelity.json" '.reference_fidelity=$fidelity[0]' \
          "$work/file.json" > "$work/profile.json"
        mv "$work/profile.json" "$work/file.json"
        if ! bash "$root/scripts/pgx_cpic_native_replay.sh" "$(jq -er '.gene' <<< "$item")" "$edition" \
          "$work/literal-reference.json" "$work/fidelity.json" "${PGX_REFERENCE_BINARY:-}" "$work/native-replay.json"; then
          echo "Native reference replay held for artifact $id" >&2
        fi
        if ! jq -e 'type == "object" and (.status | type == "string")' "$work/native-replay.json" >/dev/null 2>&1; then
          printf '%s\n' '{"status":"held_native_execution","scientific_acceptance":false,"native_support_admitted":false}' > "$work/native-replay.json"
        fi
        jq --slurpfile replay "$work/native-replay.json" '.native_reference_replay=$replay[0]' \
          "$work/file.json" > "$work/profile.json"
        mv "$work/profile.json" "$work/file.json"
        rm -f "$work/literal-reference.json"
      else
        jq '.reference_fidelity={status:"held_projection",scientific_acceptance:false,native_support_admitted:false}' \
          "$work/file.json" > "$work/profile.json"
        mv "$work/profile.json" "$work/file.json"
      fi
    else
      jq '.source_profile={status:"held_unpinned_source",native_support_admitted:false,scientific_acceptance:false}' "$work/file.json" > "$work/profile.json"
      mv "$work/profile.json" "$work/file.json"
    fi
  fi
  record_workbook
done < "$work/queue.jsonl"
jq --argjson attempted "$attempted" --argjson bytes "$bytes" '.status="corpus_acquisition_observed" | .attempted=$attempted | .downloaded_bytes=$bytes | .status_counts=(.files|group_by(.status)|map({key:.[0].status,value:length})|from_entries) | .profile_counts=([.files[]|.source_profile.status // empty]|group_by(.)|map({key:.[0],value:length})|from_entries) | .fidelity_counts=([.files[]|.reference_fidelity.status // empty]|group_by(.)|map({key:.[0],value:length})|from_entries) | .native_replay_counts=([.files[]|.native_reference_replay.status // empty]|group_by(.)|map({key:.[0],value:length})|from_entries)' "$receipt" > "$work/receipt.json"
mv "$work/receipt.json" "$receipt"
jq '{status,catalogue_count,attempted,downloaded_bytes,status_counts,profile_counts,fidelity_counts,native_replay_counts}' "$receipt"
