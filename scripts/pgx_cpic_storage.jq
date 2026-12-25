# Two observations, one storage-only catalogue ID. No clinical projections.
def public_file($date):
  "https://files.cpicpgx.org/data/report/" + $date + "/diplotype_phenotype/MT-RNR1_Diplotype_Phenotype_Table.xlsx";

def observed($date; $size):
  keys == ["edition","embedded_assets","sha256","size_bytes","status","uncompressed_bytes","url","zip_members"]
  and .edition == $date and .url == public_file($date)
  and .status == "reference_bytes_observed_not_admitted"
  and .size_bytes == $size and .embedded_assets == 0
  and (.sha256 | type=="string" and test("^[a-f0-9]{64}\\z"))
  and (.zip_members | type=="number" and floor==. and .>0 and .<=512)
  and (.uncompressed_bytes | type=="number" and floor==. and .>0 and .<=16777216);

.status=="corpus_acquisition_observed" and .publication==false and .scientific_acceptance==false
and ([.files[]|select(.id==1405723)] | length==1 and
  (.[0] |
    keys == ["filename","gene","id","latest_change","status","storage_observations","type","url"]
    and .status=="storage_pair_observed" and .type=="DIPLOTYPE_PHENOTYPE" and .gene=="MT-RNR1"
    and .filename=="MT-RNR1_Diplotype_Phenotype_Table.xlsx" and .url==public_file("2026-12-11")
    and .latest_change=="2026-12-11T11:02:02.87803"
    and (.storage_observations | type=="array" and length==2
         and (.[0]|observed("2026-10-26";5436)) and (.[1]|observed("2026-12-11";5437))
         and .[0].sha256!=.[1].sha256)))
