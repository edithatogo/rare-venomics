# Catalogue identity only; no clinical inference or blanket redistribution clearance.
if type != "array" or length == 0 then error("empty or invalid catalogue") else . end
| if any(.[]; type != "object" or (.id | type) != "number" or .id <= 0 or (.id | floor) != .id or (.type | type) != "string" or (.type | length) == 0)
  then error("invalid catalogue identity") else . end
| if (map(.id) | unique) != map(.id) then error("duplicate or unordered catalogue IDs") else . end
| map(
    if .type != "DIPLOTYPE_PHENOTYPE" then {id, type, status:"metadata_only_other_type"}
    # This exact hyphenated identity is for storage, outside the clinical selector.
    elif .id == 1405723 then
      if .entityids == ["MT-RNR1"] and .filename == "MT-RNR1_Diplotype_Phenotype_Table.xlsx"
        and .url == ("https://files.cpicpgx.org/data/report/2026-12-11/diplotype_phenotype/" + .filename)
        and .latest_change == "2026-12-11T11:02:02.87803"
      then {id,type,gene:.entityids[0],filename,url,latest_change,status:"eligible_storage_only"}
      else {id,type,status:"held_reference_identity"} end
    else
      .
      | (if (.entityids | type) == "array" and (.entityids | length) == 1 and (.entityids[0] | type) == "string" and (.entityids[0] | test("^[A-Z][A-Z0-9]{0,19}$")) then .entityids[0] else null end) as $gene
      | if $gene != null and .filename == ($gene + "_Diplotype_Phenotype_Table.xlsx") and (.latest_change | type) == "string" and (.latest_change | length) > 0 and (.url | type) == "string" and (.url | test("^https://files\\.cpicpgx\\.org/data/report/[0-9]{4}-[0-9]{2}-[0-9]{2}/diplotype_phenotype/" + $gene + "_Diplotype_Phenotype_Table\\.xlsx$"))
        then {id, type, gene:$gene, filename, url, latest_change, status:"eligible_reference_workbook"}
        else {id, type, status:"held_reference_identity"} end
    end
  )
