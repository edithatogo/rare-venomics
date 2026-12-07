# Source-table fidelity only; no clinical or scientific acceptance.
def index_table($label; $key_gene):
  if type != "array" or length == 0 then error("empty or invalid reference table") else . end
  | map(
      . as $row
      | if type != "object" or (.diplotype | type) != "string" or (.[$label] | type) != "string"
        then error("invalid reference row") else . end
      | if (.[$label] | test("\\S") | not) then error("empty reference label") else . end
      | (.diplotype | split("/") | sort) as $pair
      | if ($pair | length) != 2 or any($pair[]; test("^\\*[0-9]+$") | not)
        then error("unsupported reference pair") else . end
      | (reduce $pair[] as $allele ({}; .[$allele] = ((.[$allele] // 0) + 1))) as $counts
      # CPIC wraps allele counts in the gene symbol; PharmCAT stores flat counts.
      | (if $key_gene == null then $counts else {($key_gene): $counts} end) as $expected
      | if $row.diplotypekey != $expected then error("reference key mismatch") else . end
      | {key: ($pair | join("/")), value: $row[$label]}
    )
  | if (map(.key) | unique | length) != length then error("duplicate reference key") else from_entries end;

if .gene != "CYP3A5" or .version != ($ARGS.named.reference_version // "2026-07-13-11-40")
then error("unexpected reference identity or version") else . end
| (.diplotypes | index_table("phenotype"; null)) as $bundled
| ($primary | if length != 1 then error("expected one primary response") else .[0] end
   | if type != "array" or any(.[]; .genesymbol != "CYP3A5") then error("unexpected primary gene or shape") else . end
   | index_table("generesult"; "CYP3A5")) as $current
| ($bundled | keys) as $bk
| ($current | keys) as $pk
| [$pk[] | select($bundled[.] != null)] as $shared
| ([$shared[] | select($current[.] == $bundled[.])] | length) as $matches
| {bundled_keys: ($bk | length), primary_keys: ($pk | length), shared_keys: ($shared | length),
   matching_labels: $matches, different_labels: (($shared | length) - $matches),
   primary_only: (($pk | length) - ($shared | length)), bundled_only: (($bk | length) - ($shared | length)),
   scientific_acceptance: false, independent_clinical_validation: false}
| .status = (if .different_labels == 0 and .primary_only == 0 and .bundled_only == 0 then "exact_source_agreement" else "source_disagreement" end)
