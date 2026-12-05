"""One-off T01 metadata-only preflight; not Searchright's runtime.

No arbitrary source URL dereference, sample metadata, molecular files or credentials.
Only fixed provider hosts and accession-level aggregate receipts. Run from repo root.
"""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "research/registries/lysosomal-discovery-seeds-2026-12-05.json"
QUERY = ROOT / "research/registries/lysosomal-methylation-query-manifest-2026-12-05.json"
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
GEO = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi"
PRIDE = "https://www.ebi.ac.uk/pride/ws/archive/v3/projects/"
OMICS = "https://www.omicsdi.org/ws/dataset/search"
ZENODO = "https://zenodo.org/api/records/"
ALLOWED = {"eutils.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov", "www.ebi.ac.uk", "www.omicsdi.org", "zenodo.org"}
MAX_BYTES = 16 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_id(value, pattern=r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}"):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("invalid public project identifier")
    return value


def esearch(payload):
    result = payload["esearchresult"]
    if "error" in payload or "errorlist" in result:
        raise ValueError("NCBI reported error")
    count = int(result["count"])
    ids = [safe_id(value, r"[0-9]+") for value in result["idlist"]]
    if count < len(ids) or len(ids) != len(set(ids)) or count < 0:
        raise ValueError("inconsistent search count or duplicate UID")
    return count, ids


def summary_accessions(payload, ids):
    result = payload["result"]
    if set(result["uids"]) != set(ids) or len(result["uids"]) != len(ids):
        raise ValueError("summary UID mismatch")
    return [safe_id(result[uid]["accession"], r"GSE[0-9]+")
            for uid in ids if result[uid]["entrytype"] == "GSE"]


def omics_page(payload, limit):
    count = payload["count"]
    rows = payload["datasets"]
    if type(count) is not int or count < 0 or not isinstance(rows, list) or len(rows) != min(limit, count):
        raise ValueError("OmicsDI count/page mismatch")
    ids = [(safe_id(row["source"]), safe_id(row["id"])) for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate source-qualified identity")
    return count, [{"source": source, "accession": accession} for source, accession in ids]


def geo_file_declarations(text, accession):
    if f"^SERIES = {accession}" not in text.splitlines():
        raise ValueError("GEO series mismatch")
    values = [line.split(" = ", 1)[1] for line in text.splitlines()
              if line.startswith("!Series_supplementary_file = ")]
    return sum(value.strip().upper() != "NONE" for value in values)


def pride_file_declarations(payload, accession):
    if not isinstance(payload, list):
        raise ValueError("PRIDE file list not an array")
    names = set()
    sizes = checksums = 0
    categories = {}
    for row in payload:
        if accession not in row["projectAccessions"]:
            raise ValueError("PRIDE membership mismatch")
        name = row["fileName"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("invalid or duplicate PRIDE filename")
        names.add(name)
        sizes += isinstance(row.get("fileSizeBytes"), int) and row["fileSizeBytes"] >= 0
        checksums += bool(row.get("checksum"))
        category = (row.get("fileCategory") or {}).get("value")
        # Fixed output classes only; never echo filenames or untrusted labels.
        key = category if category in {"RAW", "SEARCH", "RESULT", "PEAK", "OTHER"} else "other_or_unknown"
        categories[key] = categories.get(key, 0) + 1
    return {"declared_files": len(names), "with_size": sizes, "with_source_checksum": checksums,
            "category_counts": categories}


def explicit_license(value):
    # Keep only a narrow controlled vocabulary. Unknown is not a prohibition.
    if isinstance(value, dict):
        value = value.get("id") or value.get("name") or value.get("value")
    if isinstance(value, str):
        key = value.strip().lower().replace(" ", "-")
        mapping = {"cc-by-4.0": "CC-BY-4.0", "cc0-1.0": "CC0-1.0",
                   "cc-by-nc-4.0": "CC-BY-NC-4.0", "cc-by-sa-4.0": "CC-BY-SA-4.0",
                   "creative-commons-attribution-4.0-international": "CC-BY-4.0",
                   "creative-commons-cc0-1.0-universal": "CC0-1.0"}
        return mapping.get(key)
    return None


def self_test():
    def require(condition):
        if not condition:
            raise ValueError("synthetic preflight regression")

    require(esearch({"esearchresult": {"count": "1", "idlist": ["1"]}}) == (1, ["1"]))
    require(summary_accessions({"result": {"uids": ["1"], "1": {"entrytype": "GSE", "accession": "GSE1"}}}, ["1"]) == ["GSE1"])
    require(omics_page({"count": 1, "datasets": [{"source": "geo", "id": "GSE1", "description": "not exported"}]}, 5) == (1, [{"source": "geo", "accession": "GSE1"}]))
    require(geo_file_declarations("^SERIES = GSE1\n!Series_supplementary_file = NONE\n", "GSE1") == 0)
    require(pride_file_declarations([{"projectAccessions": ["PXD1"], "fileName": "synthetic", "fileSizeBytes": 7, "checksum": "abc", "fileCategory": {"value": "RAW"}}], "PXD1")["declared_files"] == 1)
    require(explicit_license("cc-by-4.0") == "CC-BY-4.0" and explicit_license("unrecognised") is None)
    negatives = [
        lambda: esearch({"esearchresult": {"count": "1", "idlist": ["1", "1"]}}),
        lambda: summary_accessions({"result": {"uids": ["2"]}}, ["1"]),
        lambda: omics_page({"count": 3, "datasets": []}, 5),
        lambda: omics_page({"count": 2, "datasets": [{"source": "geo", "id": "GSE1"}] * 2}, 5),
        lambda: geo_file_declarations("^SERIES = GSE2", "GSE1"),
        lambda: pride_file_declarations([{"projectAccessions": ["PXD2"], "fileName": "x"}], "PXD1"),
    ]
    for call in negatives:
        try:
            call()
        except (ValueError, KeyError, TypeError):
            pass
        else:
            raise ValueError("negative fixture accepted")
    print("12 synthetic preflight checks passed")


def run(output):
    seed_raw, query_raw = SEED.read_bytes(), QUERY.read_bytes()
    seed, manifest = json.loads(seed_raw), json.loads(query_raw)
    if any(row["scientific_admission"] != "held" for row in seed["datasets"]):
        raise ValueError("seed scientific admission is not held")
    report = {
        "schema_version": 1, "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "seed_sha256": digest(seed_raw), "query_manifest_sha256": digest(query_raw),
        "checked_at": datetime.now(timezone.utc).isoformat(), "scientific_admission": False,
        "scope": "public project metadata and aggregate file declarations only",
        "actual_molecular_file_downloads": 0, "raw_response_retention": "ephemeral",
        "source_rights_not_automatically_inferred": True,
        "records": [], "searches": [],
    }

    def save():
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "response"

        def get(url, row, json_mode=True):
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED or parsed.username or parsed.password or parsed.port is not None:
                raise ValueError("unapproved endpoint")
            time.sleep(0.45)
            path.unlink(missing_ok=True)
            process = subprocess.run(
                ["curl", "--silent", "--fail", "--proto", "=https", "--connect-timeout", "8",
                 "--max-time", "20", "--max-filesize", str(MAX_BYTES), "--output", str(path),
                 "--write-out", "%{http_code}", url],
                capture_output=True, text=True, check=False,
            )
            status = process.stdout.strip()
            receipt = {"url": url, "http_status": status if re.fullmatch(r"[0-9]{3}", status) else None,
                       "curl_exit": process.returncode}
            row["requests"].append(receipt)
            if process.returncode or status != "200":
                raise ValueError("source unavailable")
            data = path.read_bytes()
            path.unlink()
            if len(data) > MAX_BYTES:
                raise ValueError("response exceeds byte cap")
            receipt.update(bytes=len(data), sha256=digest(data))
            return json.loads(data) if json_mode else data.decode("utf-8")

        for item in seed["datasets"]:
            accession = safe_id(item["accession"], r"(GSE|PXD)[0-9]+")
            row = {"accession": accession, "status": "held", "requests": [],
                   "research_use": "requires source-specific review", "file_bytes_verified": False}
            report["records"].append(row)
            try:
                if accession.startswith("GSE"):
                    url = GEO + "?" + urlencode({"acc": accession, "targ": "self", "form": "text", "view": "quick"})
                    row["declared_series_supplementary_files"] = geo_file_declarations(get(url, row, False), accession)
                    row["repository_reuse_basis"] = "https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html"
                    row["dataset_license"] = None
                else:
                    project = get(PRIDE + accession, row)
                    if project["accession"] != accession:
                        raise ValueError("PRIDE project mismatch")
                    row["dataset_license"] = explicit_license(project.get("license"))
                    row.update(pride_file_declarations(get(PRIDE + accession + "/files/all", row), accession))
                    row["repository_reuse_basis"] = "https://www.ebi.ac.uk/about/terms-of-use/"
                row["status"] = "file_declarations_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

        for identifier in ("14827155", "13905094", "17296003"):
            row = {"accession": "Zenodo:" + identifier, "status": "held", "requests": [], "file_bytes_verified": False}
            report["records"].append(row)
            try:
                obj = get(ZENODO + identifier, row)
                if str(obj["id"]) != identifier:
                    raise ValueError("Zenodo record identity mismatch")
                row["dataset_license"] = explicit_license(obj["metadata"].get("license"))
                files = obj["files"]
                if not isinstance(files, list):
                    raise ValueError("Zenodo file list not an array")
                row["declared_files"] = len(files)
                row["with_size"] = sum(isinstance(f.get("size"), int) and f["size"] >= 0 for f in files)
                row["with_source_checksum"] = sum(bool(f.get("checksum")) for f in files)
                row["status"] = "file_declarations_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

        for query in manifest["queries"]:
            row = {"id": query["id"], "provider": query["source"], "native_query": query["query"],
                   "status": "held", "requests": []}
            report["searches"].append(row)
            try:
                limit = query["max_records"]
                if type(limit) is not int or not 1 <= limit <= 100:
                    raise ValueError("invalid query cap")
                if query["source"] == "ncbi-gds":
                    url = NCBI + "esearch.fcgi?" + urlencode({"db": "gds", "term": query["query"],
                              "retmode": "json", "retmax": limit, "tool": "rare_omics_atlas_catalogue"})
                    count, ids = esearch(get(url, row))
                    if len(ids) != min(limit, count):
                        raise ValueError("search returned incomplete first page")
                    accessions = []
                    if ids:
                        url = NCBI + "esummary.fcgi?" + urlencode({"db": "gds", "id": ",".join(ids),
                                  "retmode": "json", "tool": "rare_omics_atlas_catalogue"})
                        accessions = summary_accessions(get(url, row), ids)
                    row.update(total_reported=count, returned=len(ids), candidates=sorted(set(accessions)),
                               non_gse_results=len(ids) - len(accessions), truncated=count > len(ids))
                elif query["source"] == "omicsdi":
                    url = OMICS + "?" + urlencode({"query": query["query"], "start": 0, "size": limit})
                    count, ids = omics_page(get(url, row), limit)
                    row.update(total_reported=count, returned=len(ids), candidates=ids, truncated=count > len(ids))
                else:
                    raise ValueError("unsupported provider")
                row["status"] = "bounded_page_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

    report["verified_file_declarations"] = sum(row["status"] == "file_declarations_verified" for row in report["records"])
    report["verified_search_pages"] = sum(row["status"] == "bounded_page_verified" for row in report["searches"])
    report["search_pages_truncated"] = sum(row.get("truncated", False) for row in report["searches"])
    report["search_pages_failed"] = len(report["searches"]) - report["verified_search_pages"]
    save()
    print(json.dumps({key: report[key] for key in ("verified_file_declarations", "verified_search_pages", "search_pages_truncated", "search_pages_failed", "scientific_admission")}))
    return 2 if report["verified_file_declarations"] != len(report["records"]) or report["search_pages_failed"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.output:
        raise SystemExit(run(args.output))
    else:
        parser.error("choose --self-test or --output")
