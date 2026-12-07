# Reference-export fidelity only. Non-simple strings remain uninterpreted literals.
def index($is_primary):
  if type != "array" or length == 0 then error("empty reference rows") else . end
  | map(
      . as $row
      | if type != "object" or (.diplotype | type) != "string" or (.diplotype | test("\\S") | not)
        then error("invalid reference row") else . end
      | (if $is_primary then
           if .genesymbol != $gene then error("wrong primary gene") else .generesult end
         else
           if (.source_label | type) != "string" or (.source_label | startswith($gene + " ") | not)
           then error("wrong source label prefix") else .source_label | ltrimstr($gene + " ") end
         end) as $label
      | if ($label | type) != "string" or ($label | test("\\S") | not)
        then error("invalid reference label") else . end
      | (.diplotype | test("^\\*[0-9]+/\\*[0-9]+$")) as $simple
      | (if $simple then (.diplotype | split("/") | sort) else null end) as $pair
      | if $is_primary and $simple then
          (reduce $pair[] as $allele ({}; .[$allele] = ((.[$allele] // 0) + 1))) as $counts
          | if $row.diplotypekey != {($gene):$counts} then error("simple key mismatch") else . end
        else . end
      | (if $simple then "simple" else "literal_only" end) as $kind
      | {key: ([$kind, (if $simple then $pair | join("/") else .diplotype end)] | tojson), kind:$kind, label:$label}
    )
  | group_by(.key)
  | map({key:.[0].key, value:{kind:.[0].kind, rows:length, label:(if length == 1 then .[0].label else null end)}})
  | from_entries;
def summarize($left; $right; $kind):
  ([($left | keys_unsorted[]), ($right | keys_unsorted[])] | unique) as $keys
  | reduce $keys[] as $key (
      {workbook_rows:0, primary_rows:0, matching_labels:0, different_labels:0, workbook_only:0, primary_only:0, ambiguous_key_groups:0, held_workbook_rows:0, held_primary_rows:0};
      ($left[$key] // {rows:0}) as $a | ($right[$key] // {rows:0}) as $b
      | if ($a.kind // $b.kind) != $kind then . else
          .workbook_rows += $a.rows | .primary_rows += $b.rows
          | if $a.rows > 1 or $b.rows > 1 then
              .ambiguous_key_groups += 1 | .held_workbook_rows += $a.rows | .held_primary_rows += $b.rows
            elif $a.rows == 0 then .primary_only += 1
            elif $b.rows == 0 then .workbook_only += 1
            elif $a.label == $b.label then .matching_labels += 1
            else .different_labels += 1 end
        end
    );
if .gene != $gene or .version != $edition then error("wrong source identity") else . end
| (.rows | index(false)) as $left
| ($primary | if length != 1 then error("expected one primary response") else .[0] end | index(true)) as $right
| {simple:summarize($left; $right; "simple"), literal_only:summarize($left; $right; "literal_only"),
   native_support_admitted:false, scientific_acceptance:false, literal_semantics_interpreted:false}
| .status = (if ([.simple,.literal_only] | all(.different_labels == 0 and .workbook_only == 0 and .primary_only == 0 and .ambiguous_key_groups == 0)) then "exact_reference_agreement" else "reference_disagreement_or_hold" end)
