"""Offline unit tests for T05 Sotos and ADNP reconciliation."""

from __future__ import annotations

import hashlib
import io
import json
import runpy
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t05_multiomics_reconcile as t05


def endpoint(url: str) -> str:
    """Route only the three fixed service paths in the offline fixtures."""
    parts = urllib.parse.urlsplit(url)
    return {
        ("https", "www.ncbi.nlm.nih.gov", "/geo/query/acc.cgi"): "geo",
        ("https", "www.ebi.ac.uk", "/ols4/api/search"): "ols4",
        ("https", "reactome.org", "/ContentService/search/query"): "reactome",
    }[parts.scheme, parts.netloc, parts.path]


def make_result(url: str, body_bytes: bytes, status: int = 200) -> t05.FetchResult:
    return t05.FetchResult(
        url=url,
        status=status,
        body=body_bytes,
        sha256=hashlib.sha256(body_bytes).hexdigest(),
        fetched_at_utc="2026-12-13T01:45:00+00:00",
    )


class T05ReconcileTests(unittest.TestCase):
    def test_reviewed_membership_matches_the_registered_catalogue(self):
        folder = t05.ROOT / "research/releases/2026-12-08-catalogue-refresh"
        manifest = json.loads((folder / "manifest.json").read_bytes())
        (entry,) = [o for o in manifest["objects"] if o["path_in_repo"].endswith("/assays.jsonl")]
        data = (folder / "tables/assays.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
        parents = {
            series: parent for _, meth, rna, parent in t05.COHORT_PAIRS for series in (meth, rna)
        }
        memberships = {gse: set() for gse in parents}
        for line in data.splitlines():
            row = json.loads(line)
            series = row["dataset_accession"]
            if series in memberships:
                self.assertEqual(set(row["source_series_memberships"]), {series, parents[series]})
                memberships[series].add(row["assay_accession"])
        self.assertEqual({g: len(v) for g, v in memberships.items()}, t05.EXPECTED_GSM_TOTALS)
        self.assertEqual(
            {
                g: hashlib.sha256(b"".join((x + "\n").encode() for x in sorted(ids))).hexdigest()
                for g, ids in memberships.items()
            },
            t05.EXPECTED_GSM_MEMBERSHIP,
        )

    def test_distinct_source_totals_gate_the_overlap_for_each_arm(self):
        baseline = json.loads(
            (t05.ROOT / t05.OUT_DIR_DEFAULT / "pairing-reconciliation.json").read_bytes()
        )["cohorts"]
        series = {
            row[f"{arm}_gse"]: row[f"{arm}_gsm_count"]
            for row in baseline
            for arm in ("methylation", "rna")
        }
        self.assertEqual(
            series, {"GSE191276": 7, "GSE191274": 25, "GSE152427": 57, "GSE152421": 36}
        )
        # Use a separate fixture reference. These invented links never use real assay IDs.
        pins = {}
        for n, (gse, count) in enumerate(series.items()):
            lines = sorted(f"GSM{n * 100 + i}\n" for i in range(1, count + 1))
            pins[gse] = hashlib.sha256("".join(lines).encode()).hexdigest()
        for changed in series:
            for case in (
                "expected",
                "reordered",
                "substituted",
                "extra",
                "missing",
                "duplicate",
                "missing_link",
            ):
                with (
                    self.subTest(changed=changed, case=case),
                    tempfile.TemporaryDirectory() as work,
                ):

                    def fetch(url, changed=changed, case=case):
                        if endpoint(url) != "geo":
                            return self._fake_fetcher(url)
                        gse = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["acc"][0]
                        ids = list(range(1, series[gse] + 1))
                        if changed == gse:
                            if case == "reordered":
                                ids.reverse()
                            elif case == "substituted":
                                ids[-1] = len(ids) + 1
                            elif case == "extra":
                                ids.append(len(ids) + 1)
                            elif case == "missing":
                                ids.pop()
                            elif case == "duplicate":
                                ids[-1] = ids[0]
                        # Only the two ADNP arms share an invented identifier.
                        offset = list(series).index(gse) * 100
                        records = []
                        for i in ids:
                            bio = 1 if gse.startswith("GSE152") and i == 1 else offset + i + 1
                            records.append(f"^SAMPLE = GSM{offset + i}\n")
                            if not (gse == changed and case == "missing_link" and i == ids[-1]):
                                records.append(f"!Sample_relation = BioSample: SAMN{bio}\n")
                        return make_result(url, "".join(records).encode())

                    folder = Path(work) / "out"
                    with patch.dict(t05.EXPECTED_GSM_MEMBERSHIP, pins):
                        t05.run_reconciliation(Path(work), out_dir=folder, fetcher=fetch)
                    raw = (folder / "pairing-reconciliation.json").read_text(encoding="utf-8")
                    summary = (folder / "README.md").read_text(encoding="utf-8")
                    self.assertNotRegex(raw + summary, r"GSM[0-9]|SAMN[0-9]")
                    self.assertEqual(
                        "Review required" in summary,
                        case in {"extra", "missing", "duplicate", "substituted"},
                    )
                    for row, original in zip(json.loads(raw)["cohorts"], baseline, strict=True):
                        drift = False
                        partial = False
                        substituted = False
                        for arm in ("methylation", "rna"):
                            gse = original[f"{arm}_gse"]
                            self.assertEqual(row[f"{arm}_gse"], gse)
                            self.assertEqual(row[f"expected_{arm}_gsm_count"], series[gse])
                            delta = 0
                            if gse == changed and case in {"extra", "missing", "duplicate"}:
                                drift = True
                                delta = 1 if case == "extra" else -1
                            missing = gse == changed and case == "missing_link"
                            partial |= missing
                            substituted |= gse == changed and case == "substituted"
                            self.assertIs(
                                row[f"{arm}_membership_match"],
                                not (delta or (gse == changed and case == "substituted")),
                            )
                            self.assertEqual(row[f"{arm}_gsm_count"], series[gse] + delta)
                            self.assertEqual(
                                row[f"{arm}_gsms_with_biosample"],
                                series[gse] + delta - int(missing),
                            )
                        shared = int(original["cohort"] == "ADNP")
                        self.assertIs(row["source_total_review_required"], drift)
                        held = drift or partial or substituted
                        self.assertEqual(row["observed_shared_biosample_count"], shared)
                        self.assertEqual(row["shared_biosample_count"], None if held else shared)
                        if held:
                            state = "observed_shared_partial" if shared else "unknown"
                        else:
                            state = "observed_shared" if shared else "observed_disjoint"
                        self.assertEqual(row["biosample_overlap"], state)
                        self.assertIs(row["sample_wise_correlation_admitted"], False)

    def test_offline_endpoint_uses_the_fixed_host_and_service_path(self):
        with self.assertRaises(KeyError):
            endpoint("https://example.invalid/ContentService/search/query")
        with self.assertRaises(KeyError):
            endpoint("https://reactome.org/different-service")

    def _fake_fetcher(self, url: str) -> t05.FetchResult:
        if endpoint(url) == "geo":
            if "GSE191276" in url:
                txt = "^SAMPLE = GSM1\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN1\n"
            elif "GSE191274" in url:
                txt = "^SAMPLE = GSM2\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN2\n"
            else:
                txt = "^SAMPLE = GSM3\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN3\n"
            return make_result(url, txt.encode("utf-8"))
        if endpoint(url) == "ols4":
            docs = [
                {
                    "obo_id": obo_id,
                    "label": query,
                    "iri": f"http://purl.obolibrary.org/obo/{obo_id.replace(':', '_')}",
                }
                for _, query, obo_id in t05.OLS_QUERIES
            ]
            return make_result(url, json.dumps({"response": {"docs": docs}}).encode("utf-8"))
        if endpoint(url) == "reactome":
            return make_result(
                url,
                json.dumps(
                    {
                        "results": [
                            {
                                "entries": [
                                    {"stId": "R-HSA-4839726", "name": "Chromatin organization"}
                                ]
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        raise AssertionError(f"Unexpected URL: {url}")

    def test_reconciliation_and_main(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(t05, "default_fetcher", side_effect=self._fake_fetcher):
                rc = t05.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            pairing = json.loads(
                (out_dir / "pairing-reconciliation.json").read_text(encoding="utf-8")
            )
            self.assertEqual(pairing["schema_version"], 4)
            for row, count, state in zip(
                pairing["cohorts"], (0, 1), ("unknown", "observed_shared_partial"), strict=True
            ):
                self.assertIs(row["source_total_review_required"], True)
                self.assertIsNone(row["shared_biosample_count"])
                self.assertEqual(row["observed_shared_biosample_count"], count)
                self.assertEqual(row["biosample_overlap"], state)
                self.assertIs(row["sample_wise_correlation_admitted"], False)
                self.assertIn(state, (out_dir / "README.md").read_text(encoding="utf-8"))

    def test_resolves_only_the_reviewed_pathway_across_ranked_groups(self):
        name = '<span class="highlighting" >Chromatin</span>  <span class="highlighting">organization</span>'
        target = {"stId": "R-HSA-4839726", "name": name}
        decoy = {"stId": "R-HSA-8964572", "name": "Lipid particle organization"}

        def serve(url: str) -> t05.FetchResult:
            if endpoint(url) == "reactome":
                groups = [{"entries": [decoy] * 4}, {"entries": [decoy, target]}]
                return make_result(url, json.dumps({"results": groups}).encode())
            result = self._fake_fetcher(url)
            if "Helsmoortel" in url:
                body = result.body.replace(
                    b"Helsmoortel-Van der Aa syndrome", t05.ADNP_LABEL.encode()
                )
                return make_result(url, body)
            return result

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / "out"
            t05.run_reconciliation(root, out_dir=out, fetcher=serve)
            data = json.loads((out / "ontology-freeze.json").read_bytes())
            self.assertEqual(data["schema_version"], 2)
            self.assertEqual(
                data["reactome_pathways"],
                [{"stId": "R-HSA-4839726", "name": "Chromatin organization"}],
            )
            self.assertIs(data["analysis_family_admitted"], False)
            self.assertEqual(data["ols4_terms"][1]["label"], t05.ADNP_LABEL)
            provenance = json.loads((out / "provenance.json").read_bytes())["requests"]
            self.assertEqual(len(provenance), 10)
            for item in provenance:
                self.assertEqual(item["sha256"], serve(item["url"]).sha256)
            for path in out.iterdir():
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"GSM[0-9]|SAMN[0-9]|<span|Lipid particle")

    def test_rejects_ambiguous_mismatched_or_missing_ontology_identity(self):
        target = {"stId": t05.REACTOME_ID, "name": t05.REACTOME_NAME}
        ontology = {
            "obo_id": "MONDO:0019349",
            "iri": "http://purl.obolibrary.org/obo/MONDO_0019349",
            "label": "Sotos syndrome",
        }
        cases = []
        for entries in (
            [],
            [None],
            [target, target],
            [dict(target, name=4)],
            [dict(target, name="unexpected")],
            [dict(target, name="<i>Chromatin organization</i>")],
            [dict(target, stId="R-HSA-1")],
        ):
            cases.append(("reactome", json.dumps({"results": [{"entries": entries}]}).encode()))
        for docs in (
            [ontology, ontology],
            [dict(ontology, iri="wrong")],
            [dict(ontology, label="wrong")],
            [dict(ontology, is_obsolete=True)],
        ):
            cases.append(("ols4", json.dumps({"response": {"docs": docs}}).encode()))
        cases.extend([("reactome", b'{"results":[],"results":[]}'), ("ols4", b"[]")])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / "out"
            for index, (service, body) in enumerate(cases):

                def serve(url: str, key=service, raw=body) -> t05.FetchResult:
                    return (
                        make_result(url, raw) if endpoint(url) == key else self._fake_fetcher(url)
                    )

                with self.subTest(case=index), self.assertRaises((RuntimeError, ValueError)):
                    t05.run_reconciliation(root, out_dir=out, fetcher=serve)
                self.assertFalse(out.exists())

    def test_rejects_inconsistent_fetches_before_writing_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for change in (
                {"url": "https://example.invalid/"},
                {"sha256": "x" * 64},
                {"status": 200.0},
                {"fetched_at_utc": "invalid"},
                {"fetched_at_utc": "2026-12-13T01:45:00"},
            ):

                def serve(url: str, fields=change) -> t05.FetchResult:
                    return replace(self._fake_fetcher(url), **fields)

                with self.subTest(field=list(change)), self.assertRaises(RuntimeError):
                    t05.run_reconciliation(root, out_dir=root / "out", fetcher=serve)
            with patch.object(t05, "MAX_RESPONSE_BYTES", 1), self.assertRaises(RuntimeError):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=self._fake_fetcher)
            self.assertFalse((root / "out").exists())

    def test_missing_and_partial_biosample_coverage(self):
        relation = "!Sample_relation = BioSample: "
        missing = "  ^SAMPLE =GSM7\n!Sample_relation = SRA: SRX7\n"
        partial = f"^SAMPLE = GSM8\n{relation}SAMN11\n{relation}SAMN12\n{missing}"
        shared = "\t^SAMPLE=\tGSM9\n  !Sample_relation= BioSample \t:SAMN11 \n"
        other = f"^SAMPLE = GSM10\n{relation}SAMN13\n"
        for meth, rna, coverage, count, state in (
            (missing, shared, "0/1 | 1/1", 0, "unknown"),
            (shared, missing, "1/1 | 0/1", 0, "unknown"),
            (missing, missing, "0/1 | 0/1", 0, "unknown"),
            (partial, other, "1/2 | 1/1", 0, "unknown"),
            (shared, partial, "1/1 | 1/2", 1, "observed_shared_partial"),
        ):
            with self.subTest(coverage=coverage), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                out = root / "out"

                def fetch(url: str, m: str = meth, r: str = rna) -> t05.FetchResult:
                    if "GSE191276" in url:
                        return make_result(url, m.encode())
                    if "GSE191274" in url:
                        return make_result(url, r.encode())
                    return self._fake_fetcher(url)

                t05.run_reconciliation(root, out_dir=out, fetcher=fetch)
                report = (out / "pairing-reconciliation.json").read_text(encoding="utf-8")
                row = json.loads(report)["cohorts"][0]
                self.assertEqual(row["biosample_overlap"], state)
                self.assertEqual(row["observed_shared_biosample_count"], count)
                self.assertIsNone(row["shared_biosample_count"])
                self.assertIs(row["sample_wise_correlation_admitted"], False)
                readme = (out / "README.md").read_text(encoding="utf-8")
                self.assertIn(f"| Sotos | {coverage} | {count} | {state} |", readme)
                self.assertNotRegex(report + readme, r"GSM[0-9]|SAMN[0-9]")

    def test_coverage_counts_distinct_gsms_not_relations(self):
        relation = "!Sample_relation = BioSample: SAMN1\n"
        text = (
            f"^SAMPLE = GSM1\n{relation}{relation}^SAMPLE = GSM1\n{relation}"
            f"^SAMPLE = GSM2\n{relation}^SAMPLE = GSM3\n^SERIES = GSE1\n{relation}"
        )
        self.assertEqual(t05.parse_geo_soft_biosamples(text), (3, 2, {"SAMN1"}))
        with self.assertRaisesRegex(RuntimeError, "Invalid GEO SOFT sample"):
            t05.parse_geo_soft_biosamples("^SAMPLE = invalid")

    def test_utf8_signature_cannot_hide_an_uncovered_record(self):
        covered = "^SAMPLE = GSM2\n!Sample_relation = BioSample: SAMN1\n"
        text = "\ufeff^SAMPLE = GSM1\n" + covered
        self.assertEqual(t05.parse_geo_soft_biosamples(text), (2, 1, {"SAMN1"}))
        for prefix in ("\ufeff", "\ufffd"):
            with self.subTest(prefix=prefix), self.assertRaisesRegex(RuntimeError, "encoding"):
                t05.parse_geo_soft_biosamples(covered + prefix + "^SAMPLE = GSM3")

    def test_second_relation_with_varied_whitespace_is_counted(self):
        text = (
            "^SAMPLE = GSM1\n!Sample_relation = BioSample: SAMN1\n"
            "  !Sample_relation\t=BioSample : https://example.invalid/biosample/SAMN2/ \n"
            "^SAMPLE =GSM2\n"
        )
        self.assertEqual(t05.parse_geo_soft_biosamples(text), (2, 1, {"SAMN1", "SAMN2"}))

    def test_contradictory_geo_record_cannot_inflate_coverage(self):
        record = "^SAMPLE = GSM9\n!Sample_geo_accession = GSM9\n"
        self.assertEqual(t05.parse_geo_soft_biosamples(record), (1, 0, set()))
        for bad in ("GSM10", "", "gsm9"):
            with self.assertRaisesRegex(RuntimeError, "disagrees"):
                t05.parse_geo_soft_biosamples(record + "!Sample_geo_accession = " + bad)

    def test_conflicting_source_identity_is_rejected(self):
        base = {
            "obo_id": "GO:0046975",
            "label": "test",
            "iri": "http://purl.obolibrary.org/obo/GO_0046975",
        }
        for key in ("ontology_name", "ontology_prefix", "short_form", "type"):
            body = {"response": {"docs": [dict(base, **{key: "conflict"})]}}
            with self.subTest(field=key), self.assertRaisesRegex(RuntimeError, "ontology term"):
                t05._ontology_term(json.dumps(body).encode(), "test", "GO:0046975")
        entry = dict(name=t05.REACTOME_NAME, stId=t05.REACTOME_ID)
        for field in ("typeName", "type", "exactType", "species", "id"):
            group = {"entries": [entry.copy()]}
            target = group if field == "typeName" else group["entries"][0]
            target[field] = ["Other"] if field == "species" else "Reaction"
            with self.subTest(field=field), self.assertRaisesRegex(RuntimeError, "identity"):
                t05._chromatin_pathway(json.dumps({"results": [group]}).encode())

    def test_exact_human_top_level_pathway_and_missing_declarations(self):
        # The live endpoint returns the more specific class and both stable IDs.
        item = {
            "id": "R-HSA-4839726",
            "stId": "R-HSA-4839726",
            "name": '<span class="highlighting" >Chromatin</span> <span class="highlighting" >organization</span>',
            "species": ["Homo sapiens"],
            "type": "Pathway",
            "exactType": "TopLevelPathway",
        }

        def resolve(group):
            return t05._chromatin_pathway(json.dumps({"results": [group]}).encode())

        for exact_type in ("Pathway", "TopLevelPathway"):
            group = {"typeName": "Pathway", "entries": [dict(item, exactType=exact_type)]}
            self.assertEqual(
                resolve(group), {"stId": "R-HSA-4839726", "name": "Chromatin organization"}
            )
        for field, wrong in (
            ("id", "R-HSA-1"),
            ("stId", "R-HSA-1"),
            ("species", ["Mus musculus"]),
            ("type", "Reaction"),
            ("exactType", "OtherPathway"),
            ("name", "Different name"),
            ("typeName", "Reaction"),
        ):
            for absent in (True, False):
                # Older generic Pathway fixtures have no subtype.
                if field == "exactType" and absent:
                    continue
                group = {"typeName": "Pathway", "entries": [item.copy()]}
                target = group if field == "typeName" else group["entries"][0]
                if absent:
                    del target[field]
                else:
                    target[field] = wrong
                with self.subTest(field=field, absent=absent), self.assertRaises(RuntimeError):
                    resolve(group)

    def test_live_command_reports_only_fixed_service_and_bounded_failure_details(self):
        for bad_service, error, expected in (
            ("geo", OSError("GSM777 private"), "transport"),
            ("ols4", None, "HTTP 503"),
            ("reactome", None, "validation"),
        ):

            def serve(url, service=bad_service, problem=error):
                if endpoint(url) != service:
                    return self._fake_fetcher(url)
                if problem:
                    raise problem
                return make_result(
                    url,
                    b'{"results":[],"private":"SAMN888"}',
                    status=503 if service == "ols4" else 200,
                )

            with self.subTest(service=bad_service), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "out"
                with (
                    patch.object(sys, "argv", ["tool", "--out-dir", str(out)]),
                    patch.object(t05, "default_fetcher", side_effect=serve),
                    patch.object(sys, "stderr", new_callable=io.StringIO) as log,
                ):
                    self.assertEqual(t05._cli(), 1)
                report = log.getvalue()
                self.assertIn(bad_service.upper(), report.upper())
                self.assertIn(expected, report)
                self.assertNotRegex(report, r"private|https?://|GSM777|SAMN888|" + str(out))
                self.assertFalse(out.exists())

    def test_unreviewed_service_and_unbounded_status_are_not_logged(self):
        with (
            patch.object(t05, "default_fetcher") as get,
            patch.object(sys, "stderr", new_callable=io.StringIO) as log,
        ):
            with self.assertRaisesRegex(RuntimeError, "service"):
                t05._cli_fetch("https://example.invalid/withheld")
            get.assert_not_called()
            endpoint_url = "https://reactome.org/ContentService/search/query"
            get.return_value = make_result(endpoint_url, b"withheld", status=999888)
            self.assertEqual(t05._cli_fetch(endpoint_url).status, 999888)
            self.assertEqual(log.getvalue().splitlines(), ["Requesting Reactome metadata"])

    def test_bounded_transport_and_safe_diagnostics(self):
        url = "https://example.invalid/expected"
        wrong = "https://example.invalid/withheld"
        with patch.object(t05.urllib.request, "urlopen") as transport:
            response = transport.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b"{}"
            for final, lengths in ((wrong, []), (url, ["1000"]), (url, ["2", "2"])):
                response.geturl.return_value = final
                response.headers.get_all.return_value = lengths
                with self.assertRaisesRegex(RuntimeError, "metadata"):
                    t05.default_fetcher(url)
            response.headers.get_all.return_value = []
            self.assertEqual(t05.default_fetcher(url).body, b"{}")
            response.read.assert_called_with(t05.MAX_RESPONSE_BYTES + 1)
        err = urllib.error.HTTPError(wrong, 404, "missing", {}, io.BytesIO())
        with (
            patch.object(t05.urllib.request, "urlopen", side_effect=err),
            self.assertRaisesRegex(RuntimeError, "redirect"),
        ):
            t05.default_fetcher(url)
        self.assertTrue(err.closed)
        with (
            patch.object(t05, "main", side_effect=OSError(wrong)),
            patch.object(t05.sys, "stderr", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(t05._cli(), 1)
            self.assertNotIn(wrong, output.getvalue())
        with patch.object(t05, "main", return_value=0):
            self.assertEqual(t05._cli(), 0)

    def test_malformed_records_cannot_hide_behind_covered_gsm(self):
        covered = "^SAMPLE = GSM1\n!Sample_relation = BioSample: SAMN1\n"
        for malformed in (
            "^SAMPLE =",
            "  ^SAMPLE",
            "^SAMPLE GSM2",
            "\t^SAMPLE=GSM2 extra",
            "!Sample_relation = BioSample:",
            "!Sample_relation = BioSample: not-an-accession",
            "!Sample_relation BioSample: SAMN2",
            "!Sample_relation = BioSample SAMN2",
            "!Sample_relation = SAMN2",
            "  !Sample_relation=BioSample: SAMN2 SAMN3",
            "!Sample_relation = BioSample: SAMN2/SAMN3",
        ):
            with self.subTest(malformed=malformed):
                with self.assertRaisesRegex(RuntimeError, "Invalid GEO SOFT") as error:
                    t05.parse_geo_soft_biosamples(covered + malformed)
                self.assertNotRegex(str(error.exception), r"GSM[0-9]|SAMN[0-9]")

    def test_command_line_holds_existing_output_without_exposing_the_path(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(t05.__file__)
            with (
                patch.object(sys, "argv", [str(script), "--out-dir", folder]),
                patch.object(sys, "stderr", new_callable=io.StringIO) as output,
                patch.object(t05.urllib.request, "urlopen") as fetch,
                self.assertRaises(SystemExit) as stop,
            ):
                runpy.run_path(str(script), run_name="__main__")
            self.assertEqual(stop.exception.code, 1)
            self.assertNotIn(folder, output.getvalue())
            fetch.assert_not_called()

    def test_historical_receipt_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt = Path(folder) / t05.OUT_DIR_DEFAULT / "pairing-reconciliation.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_bytes(b"original")
            with patch.object(t05, "default_fetcher") as fetch, self.assertRaises(FileExistsError):
                t05.main(["--root", folder])
            fetch.assert_not_called()
            self.assertEqual(receipt.read_bytes(), b"original")

    def test_existing_output_paths_rejected_before_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            empty = root / "empty"
            empty.mkdir()
            existing = root / "existing"
            existing.mkdir()
            readme = existing / "README.md"
            readme.write_bytes(b"original")
            dangling = root / "dangling"
            dangling.symlink_to(root / "absent", target_is_directory=True)
            for path in (empty, existing, readme, dangling):
                with self.subTest(path=path), patch.object(t05, "default_fetcher") as fetch:
                    with self.assertRaises(FileExistsError):
                        t05.run_reconciliation(root, out_dir=path)
                    fetch.assert_not_called()
            self.assertEqual(readme.read_bytes(), b"original")

    def test_output_created_during_fetch_not_reused(self):
        for with_receipt in (False, True):
            with self.subTest(with_receipt=with_receipt), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                out = root / "out"
                receipt = out / "pairing-reconciliation.json"

                def fetch(
                    url: str, target: Path = receipt, create: bool = with_receipt
                ) -> t05.FetchResult:
                    if endpoint(url) == "reactome":
                        target.parent.mkdir()
                        if create:
                            target.write_bytes(b"original")
                    return self._fake_fetcher(url)

                with self.assertRaises(FileExistsError):
                    t05.run_reconciliation(root, out_dir=out, fetcher=fetch)
                self.assertEqual(list(out.iterdir()), [receipt] if with_receipt else [])
                if with_receipt:
                    self.assertEqual(receipt.read_bytes(), b"original")

    def test_files_created_after_mkdir_not_replaced(self):
        mkdir = Path.mkdir
        for name in (
            "pairing-reconciliation.json",
            "ontology-freeze.json",
            "provenance.json",
            "README.md",
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                out = root / "out"

                def race(path: Path, *args, filename: str = name, **kwargs):
                    mkdir(path, *args, **kwargs)
                    (path / filename).write_bytes(b"original")

                with patch.object(Path, "mkdir", race), self.assertRaises(FileExistsError):
                    t05.run_reconciliation(root, out_dir=out, fetcher=self._fake_fetcher)
                self.assertEqual((out / name).read_bytes(), b"original")

    def test_rejects_empty_geo_soft_and_unmatched_ols_and_http_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, b"{}", status=503)  # noqa: E731
            with self.assertRaises(RuntimeError):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=bad)

            def empty_geo(url: str) -> t05.FetchResult:
                if endpoint(url) == "geo":
                    return make_result(url, b"<html>error</html>", status=200)
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "zero \\^SAMPLE records"):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=empty_geo)

            def wrong_ols(url: str) -> t05.FetchResult:
                if endpoint(url) == "ols4":
                    return make_result(
                        url,
                        json.dumps(
                            {
                                "response": {
                                    "docs": [
                                        {"obo_id": "WRONG:1", "label": "bad", "iri": "http://x"}
                                    ]
                                }
                            }
                        ).encode("utf-8"),
                    )
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "did not return expected ontology term"):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=wrong_ols)

            for needle in ("ols4", "reactome"):

                def fail_at(url: str, target: str = needle) -> t05.FetchResult:
                    if endpoint(url) == target:
                        return make_result(url, b"{}", status=502)
                    return self._fake_fetcher(url)

                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    t05.run_reconciliation(root, out_dir=root / "out", fetcher=fail_at)

        resp = MagicMock()
        resp.geturl.return_value = "https://example.invalid/ok"
        resp.headers.get_all.return_value = ["2"]
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(t05.urllib.request, "urlopen", return_value=cm):
            self.assertEqual(t05.default_fetcher("https://example.invalid/ok").status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with patch.object(t05.urllib.request, "urlopen", side_effect=http_err):
            self.assertEqual(t05.default_fetcher("https://example.invalid/err").status, 404)


if __name__ == "__main__":
    unittest.main()
