"""Closed methylation source coverage and disclosure tests."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import methylation_silver as ms  # noqa: E402


def qualification_example(plan):
    groups = {}
    for o in plan["objects"]:
        if not (p := o["profile"]):
            continue
        w = p["columns"] - int(p["corner"]) - p.get("auxiliary_columns", 0)
        roles = [*p["channels"]]
        if "neutral_exception" in p:
            roles.append("reported_value")
        n = w // len(p["channels"]) if "neutral_exception" not in p else w
        groups.setdefault(p["shard"], []).append(
            {
                **(
                    {"public_preflight": {"status": "held"}}
                    if o["accession"] == "GSE299394"
                    else {}
                ),
                "filename": o["filename"],
                "source_sha256": o["sha256"],
                "source_bytes": o["size_bytes"],
                "expanded_sha256": p.get("expanded_sha256", "b" * 64),
                "expanded_bytes": p.get("expanded_bytes", 500),
                "unpaired_columns": 0 if n != w or len(roles) == 1 else w,
                "nulls": {k: 0 for k in roles},
                "measurement_columns": w,
                "measurement_cells": 10 * w,
                "features": 10 * n,
                "joined_rows": 10 * n,
                "join_batches": 1,
                "largest_join": 10 * n,
                "samples": n,
                "probes": 10,
                "probe_classes": {"cg": 9, "ch": 1, "rs": 0, "other": 0},
                "files": {f: {"size_bytes": 100, "sha256": "d" * 64} for f in ms.PARQUET_FILES},
                "elapsed_ms": 123,
                "attempts": 1,
                "free_bytes_before": 120 * 1024**3,
                "free_bytes_after": 3 * 1024**3,
                "status": "verified",
                "publication_verified": False,
                "scientific_admission": False,
            }
        )
    return [
        {
            "schema_version": 1,
            "process_max_rss_kib": 75000,
            "shard": k,
            "projection_profile": plan["projection_profile"],
            "revision": "a" * 40,
            "run_id": "12",
            "attempt": "1",
            "bronze_receipt_sha256": ms.BRONZE_SHA256,
            "registry_sha256": ms.REGISTRY_SHA256,
            "hub_revision": plan["hub_revision"],
            "runtime": {"python": "3.15.2", "duckdb": "2.0.1", "pyarrow": "26.0.1"},
            "participant_publication": False,
            "scientific_admission": False,
            "tables": v,
        }
        for k, v in groups.items()
    ]


class TestMethylationSilver(unittest.TestCase):
    def test_observed_measurement_inventory(self) -> None:
        plan = ms.plan()
        sources = plan["objects"]
        self.assertEqual(len(sources), 50)
        self.assertEqual(plan["projection_profile"], "methylation_source_observations_v1")
        self.assertEqual(len({r["path_in_repo"] for r in sources}), 50)
        self.assertEqual(plan["hub_revision"], "42f7d933dd0174238435f8d5727088e69a4681b9")
        self.assertEqual(sum(r["size_bytes"] for r in sources), 35_481_316_270)
        self.assertEqual(
            Counter(o["format"] for o in sources),
            {"array_matrix": 24, "array_raw": 20, "sequencing": 6},
        )
        arrays = [r for r in sources if r["format"] != "sequencing"]
        self.assertEqual(len({r["accession"] for r in arrays}), 23)
        self.assertEqual(sum(r["size_bytes"] for r in arrays), 31_513_029_240)
        self.assertEqual(sum(o["scope"] == "primary" for o in sources), 10)
        self.assertEqual(sum(o["scope"] == "additional" for o in sources), 12)
        self.assertNotIn("GSE301386", str(plan))
        self.assertNotIn("GSE152427_RAW.tar", str(plan))
        self.assertFalse(plan["scientific_admission"])
        self.assertNotIn("GSM", json.dumps(plan))
        self.assertEqual(len([s for s in sources if s["accession"] == "GSE218186"]), 2)
        for s in sources:
            self.assertFalse(s["publication_verified"])
            self.assertTrue(s["notice_sha256"])
            self.assertEqual(s["state"], "pending" if s["format"] == "array_matrix" else "held")
            self.assertTrue(s["source_url"].startswith("https://ftp.ncbi.nlm.nih.gov/"))

    def test_raw_archives_have_exact_prior_technical_counts_only(self) -> None:
        sources = ms.plan()["objects"]
        archives = {
            s["accession"]: s["archive_evidence"] for s in sources if s["format"] == "array_raw"
        }
        self.assertEqual(len(archives), 20)
        self.assertEqual(sum(e["idat_members"] for e in archives.values()), 2964)
        self.assertEqual(archives["GSE218186"]["idat_members"], 124)
        self.assertEqual(archives["GSE299394"]["idat_members"], 34)
        self.assertEqual(archives["GSE132181"]["idat_members"], 784)
        self.assertTrue(
            all(e["idat_members"] > 0 and len(e["receipt_sha256"]) == 64 for e in archives.values())
        )
        self.assertTrue(
            all(not o["archive_evidence"] for o in sources if o["format"] != "array_raw")
        )
        self.assertNotIn("GSE152427", archives)

    def test_file_level_dispositions_and_source_units_are_explicit(self):
        plan = ms.plan()
        policy = Counter(row["numerical_scope"] for row in plan["objects"])
        self.assertEqual(
            policy,
            {
                "technical_receipt_only": 23,
                "raw_method_held": 20,
                "sequencing_method_held": 6,
                "reviewed_cell_line": 1,
            },
        )
        self.assertIn("NA", plan["source_null_markers"])
        for row in plan["objects"]:
            if row["format"] != "array_matrix":
                self.assertIsNone(row["channel_units"])
                continue
            roles = row["profile"]["channels"] + (
                ["reported_value"] if "neutral_exception" in row["profile"] else []
            )
            self.assertEqual(list(row["channel_units"]), roles)
            if row["numerical_scope"] == "reviewed_cell_line":
                self.assertEqual(row["accession"], "GSE299394")
                self.assertEqual(
                    row["channel_units"],
                    {"beta_value": "fraction", "detection_p_value": "probability"},
                )
            if row["accession"] == "GSE125367":
                self.assertEqual(row["channel_units"]["reported_value"], "source_unspecified")

    def test_memberships_are_not_people_or_biological_links(self) -> None:
        records = ms.plan()["series"]
        self.assertEqual(len(records), 25)
        self.assertEqual(records["GSE299394"]["assay_memberships"], 17)
        self.assertEqual(records["GSE299394"]["platforms"], ["GPL21145"])
        self.assertEqual(records["GSE167230"]["platforms"], ["GPL13534", "GPL23976"])
        self.assertIsNone(records["GSE132181"]["assay_memberships"])
        self.assertNotIn("GSE154566", records)
        self.assertEqual(
            sum(
                r["assay_memberships"]
                for r in records.values()
                if r["scope"] in ("core", "primary")
            ),
            1039,
        )
        self.assertEqual(
            sum(r["assay_memberships"] for r in records.values() if r["scope"] == "primary"), 527
        )
        for record in records.values():
            self.assertIsNone(record["independent_participant_count"])

    def test_pinned_inputs_fail_closed(self) -> None:
        for file in (
            ms.REGISTRY,
            ms.BRONZE,
            "research/releases/2026-12-08-catalogue-refresh/tables/assays.jsonl",
            "research/releases/2026-12-08-geo-originals/NOTICE.md",
            "research/releases/2026-12-08-geo-originals/manifest.json",
        ):
            read = Path.read_bytes

            def altered(p, target=ROOT / file, read=read):
                return read(p) + (b" " if p == target else b"")

            with self.subTest(file=file), patch.object(Path, "read_bytes", altered):
                with self.assertRaisesRegex(ValueError, "identity"):
                    ms.plan()

    def test_unregistered_or_changed_manifest_rejected(self) -> None:
        pipeline = json.loads((ROOT / ms.PIPELINE).read_bytes())
        releases = pipeline["input_releases"]
        item = next(r for r in releases if r["id"] == "2026-12-08-geo-originals")
        for mutant in (
            [],
            [item, item],
            [item | {"mode": "reuse"}],
            [item | {"manifest": "untrusted.json"}],
            [item | {"manifest_sha256": "0" * 64}],
        ):
            with self.assertRaisesRegex(ValueError, "registration"):
                ms.manifest(ROOT, mutant, item["id"], item["manifest_sha256"])

    def test_incomplete_profile_and_wrong_repository_fail(self) -> None:
        registry = json.loads((ROOT / ms.REGISTRY).read_bytes())
        registry["tables"].popitem()
        original = ms.pinned

        def read_profile(path, expected):
            if path == ROOT / ms.REGISTRY:
                return json.dumps(registry).encode()
            return original(path, expected)

        with (
            patch.object(ms, "pinned", read_profile),
            self.assertRaisesRegex(ValueError, "coverage"),
        ):
            ms.plan()
        rows = json.loads((ROOT / ms.PIPELINE).read_bytes())["input_releases"]
        with patch.object(ms, "pinned", return_value=b'{"repo_id":"different"}'):
            with self.assertRaisesRegex(ValueError, "identity"):
                ms.manifest(ROOT, rows, *next(iter(registry["releases"].items())))

    def test_receipt_is_a_set_of_exact_members(self) -> None:
        rows = ms.plan()["objects"]
        for k in ("sha256", "size_bytes", "release_id", "path_in_repo"):
            with self.assertRaisesRegex(ValueError, "membership"):
                ms.check_members([rows[0] | {k: "changed"}, *rows[1:]], ms.plan()["selection"])
        with self.assertRaisesRegex(ValueError, "membership"):
            ms.check_members([rows[1], *rows[1:]], ms.plan()["selection"])

    def test_hosted_result_requires_every_exact_file_and_axis(self) -> None:
        plan = ms.plan()
        docs = qualification_example(plan)
        summary = ms.qualify_receipts(plan, docs, "a" * 40, "12", "1")
        self.assertEqual(summary["matrix_count"], 24)
        self.assertEqual(summary["public_preflight"], {"status": "held"})
        self.assertEqual(summary["series_count"], 16)
        self.assertTrue(summary["technical_receipt_verified"])
        self.assertFalse(summary["publication_verified"])
        self.assertFalse(summary["scientific_admission"])
        self.assertGreater(summary["measurement_cells"], 0)
        with self.assertRaises(ValueError):
            ms.qualify_receipts(plan, docs, "a" * 40, "12", "0")
        for bad in (docs[:-1], [docs[1], *docs[1:]]):
            with self.assertRaises(ValueError):
                ms.qualify_receipts(plan, bad, "a" * 40, "12", "1")

    def test_revision_runtime_source_and_disclosure_fail_closed(self) -> None:
        plan = ms.plan()
        docs = qualification_example(plan)
        for key, value in (
            ("shard", "other"),
            ("unreviewed_label", "PRIVATE"),
            ("process_max_rss_kib", -1),
            ("process_max_rss_kib", True),
            ("registry_sha256", "f" * 64),
            ("revision", "b" * 40),
            ("run_id", "32"),
            ("attempt", "2"),
            ("scientific_admission", True),
            ("participant_publication", True),
            ("hub_revision", "main"),
            ("runtime", {"pyarrow": "other"}),
            ("projection_profile", "not-a-profile"),
        ):
            mutant = docs[0] | {key: value}
            with self.subTest(field=key), self.assertRaises(ValueError):
                ms.qualify_receipts(plan, [mutant, *docs[1:]], "a" * 40, "12", "1")
        first = docs[0]["tables"][0]
        for key, value in (
            ("filename", "changed"),
            ("status", "failed"),
            ("source_bytes", float(first["source_bytes"])),
            ("unreviewed_label", "PRIVATE"),
            ("elapsed_ms", "PRIVATE"),
            ("attempts", 4),
            ("free_bytes_before", 32),
            ("free_bytes_after", 0),
            ("free_bytes_after", 3.0 * 1024**3),
            ("expanded_bytes", 32 * 1024**3 + 1),
            ("expanded_bytes", 3.75),
            ("files", {}),
            ("files", first["files"] | {"unreviewed": {}}),
            ("features", 0),
            ("features", True),
            ("probes", -1),
            ("measurement_cells", 1),
            ("samples", 0),
            ("source_sha256", "0" * 64),
            ("source_bytes", 32),
            ("probe_classes", {"unknown": 1}),
            ("nulls", {}),
            ("nulls", {"other": 1}),
            ("unpaired_columns", 5),
            ("joined_rows", 1),
            ("largest_join", 262145),
            ("largest_join", 0),
            ("largest_join", 1),
            ("join_batches", -1),
            ("join_batches", first["features"] + 1),
            ("publication_verified", True),
            ("expanded_sha256", "wrong"),
            ("expanded_bytes", 0),
            ("scientific_admission", True),
            ("measurement_columns", 0),
        ):
            mutant = docs[0] | {"tables": [first | {key: value}, *docs[0]["tables"][1:]]}
            with self.subTest(field=key), self.assertRaises(ValueError):
                ms.qualify_receipts(plan, [mutant, *docs[1:]], "a" * 40, "12", "1")

    def test_release_preflight_is_a_separate_bounded_disposition(self):
        plan = ms.plan()
        docs = qualification_example(plan)
        item = next(o for o in plan["objects"] if o["accession"] == "GSE299394" and o["profile"])
        core = next(t for d in docs for t in d["tables"] if t["source_sha256"] == item["sha256"])
        query = {
            "row_limit": 18,
            "technical_keys": 17,
            "joined_rows": core["features"],
            "result_sha256": "a" * 64,
        }
        files = core["files"] | {
            k: {"size_bytes": 100, "sha256": "f" * 64}
            for k in ("NOTICE.md", "source_index.parquet")
        }
        preflight = {"status": "verified", "query": query, "files": files}
        core["public_preflight"] = preflight
        result = ms.qualify_receipts(plan, docs, "a" * 40, "12", "1")
        self.assertEqual(result["public_preflight"], preflight)
        self.assertFalse(result["publication_verified"])
        for bad in (
            {},
            {"status": "held", "raw_label": "PRIVATE"},
            preflight | {"raw_label": "PRIVATE"},
            preflight | {"files": files | {"extra": {}}},
            preflight | {"files": files | {"features.parquet": files["NOTICE.md"]}},
            preflight | {"query": query | {"joined_rows": 3}},
            preflight | {"query": query | {"row_limit": 18.0}},
            preflight | {"query": query | {"result_sha256": "PRIVATE"}},
            preflight | {"query": query | {"raw_label": "PRIVATE"}},
        ):
            with self.assertRaises(ValueError):
                ms.validate_conversion(item, core | {"public_preflight": bad})
        for key, value in (
            ("samples", 34),
            ("unpaired_columns", 34),
            ("probe_classes", {"cg": 8, "ch": 1, "rs": 0, "other": 1}),
            ("features", 0),
        ):
            with self.assertRaises(ValueError):
                ms.validate_conversion(item, core | {key: value})

    def test_same_run_handoff_requires_all_exact_artifacts(self) -> None:
        plan = ms.plan()
        docs = qualification_example(plan)
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            tokens = {}
            for i, doc in enumerate(docs):
                body = json.dumps(doc).encode()
                (folder / f"methylation-{doc['shard']}.json").write_bytes(body)
                tokens[doc["shard"].replace("-", "_")] = f"{100 + i}:{ms.digest(body)}"
            encoded = json.dumps(tokens)
            received = ms.handoff(plan, encoded)
            self.assertEqual(len(received), 6)
            result = ms.receive(plan, encoded, folder, "a" * 40, "12", "1")
            self.assertTrue(result["technical_receipt_verified"])
            self.assertFalse(result["publication_verified"])
            self.assertEqual(result["run_id"], "12")
            self.assertEqual(set(result["shards"]), {d["shard"] for d in docs})
            for k in (0, None, "", "12", "1:abc", "0:" + "a" * 64, tokens["core"]):
                with self.assertRaises(ValueError):
                    ms.handoff(plan, json.dumps(tokens | {"primary": k}))
            with self.assertRaises(ValueError):
                ms.handoff(plan, "{}")
            target = folder / "methylation-primary.json"
            with self.assertRaises(ValueError):
                ms.handoff(plan, '{"core": "duplicate", ' + encoded[1:])
            clean = target.read_bytes()
            for bad in (
                b"",
                b" " * (128 * 1024 + 1),
                (folder / "methylation-core.json").read_bytes(),
            ):
                target.write_bytes(bad)
                changed = json.dumps(tokens | {"primary": f"999:{ms.digest(bad)}"})
                with self.assertRaises(ValueError):
                    ms.receive(plan, changed, folder, "a" * 40, "12", "1")
            dup = b'{"scientific_admission": false, ' + clean[1:]
            target.write_bytes(dup)
            changed = json.dumps(tokens | {"primary": f"999:{ms.digest(dup)}"})
            with self.assertRaises(ValueError):
                ms.receive(plan, changed, folder, "a" * 40, "12", "1")
            target.write_bytes(target.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                ms.receive(plan, encoded, folder, "a" * 40, "12", "1")
            target.unlink()
            with self.assertRaises(ValueError):
                ms.receive(plan, encoded, folder, "a" * 40, "12", "1")
            env = {"METHYLATION_ARTIFACTS": encoded}
            with patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()) as report:
                ms.main(["artifact-ids"])
                self.assertEqual(
                    set(report.getvalue().strip().split(",")), {str(i) for i in range(100, 106)}
                )
            with (
                patch.object(ms, "receive", return_value=result) as reader,
                patch.dict(
                    os.environ,
                    env
                    | {"GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "12", "GITHUB_RUN_ATTEMPT": "1"},
                ),
                contextlib.redirect_stdout(io.StringIO()) as report,
            ):
                ms.main(["receive", directory])
                self.assertEqual(json.loads(report.getvalue()), result)
                reader.assert_called_once()
        with contextlib.redirect_stdout(io.StringIO()) as report:
            ms.main([])
            self.assertEqual(json.loads(report.getvalue()), plan)
        with self.assertRaises(ValueError):
            ms.main(["other"])

    def test_retained_matrix_receipts_and_separate_public_preflight(self):
        directory = ROOT / "research/qualification/methylation-silver-2026-12-26"
        proof = json.loads(
            (directory / "verified-matrices.json").read_bytes(), object_pairs_hook=ms.unique
        )
        profile = json.loads(
            (directory / "normalization.json").read_bytes(), object_pairs_hook=ms.unique
        )
        report = proof["summary"]["receipt"]
        self.assertEqual(proof["repository"], "edithatogo/rare-venomics")
        self.assertEqual(len(proof["shards"]), 6)
        self.assertEqual(len({s["artifact_id"] for s in proof["shards"]}), 6)
        self.assertEqual(
            ms.digest((json.dumps(report, sort_keys=True, indent=2) + "\n").encode()),
            proof["summary"]["file_sha256"],
        )
        plan = ms.plan()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            refs = {}
            for part in proof["shards"]:
                receipt = part["receipt"]
                shard = receipt["shard"]
                body = (json.dumps(receipt, sort_keys=True) + "\n").encode()
                self.assertTrue(ms.is_digest(part["artifact_sha256"]))
                self.assertEqual(ms.digest(body), part["file_sha256"])
                refs[shard.replace("-", "_")] = f"{part['artifact_id']}:{ms.digest(body)}"
                (folder / f"methylation-{shard}.json").write_bytes(body)
            check = ms.receive(
                plan,
                json.dumps(refs),
                folder,
                report["source_revision"],
                report["run_id"],
                report["attempt"],
            )
        self.assertEqual(check, report)
        self.assertFalse(check["publication_verified"])
        self.assertFalse(check["scientific_admission"])
        self.assertEqual(check["matrix_count"], 24)
        self.assertEqual(check["series_count"], 16)
        self.assertEqual(check["source_bytes"], 9_939_356_280)
        self.assertLessEqual(check["largest_join"], 262144)
        preflight = check["public_preflight"]
        self.assertEqual(preflight["status"], "verified")
        self.assertEqual(preflight["files"], profile["files"])
        self.assertEqual(preflight["query"], profile["query"])
        self.assertEqual(profile["source_sha256"], ms.PUBLIC_SOURCE)
        self.assertFalse(profile["participant_measurements"])
        self.assertFalse(profile["scientific_admission"])
        self.assertEqual(profile["source"]["hub_revision"], plan["hub_revision"])
        self.assertEqual(profile["runtime"], proof["shards"][0]["receipt"]["runtime"])
        public = next(
            r
            for s in proof["shards"]
            for r in s["receipt"]["tables"]
            if r["source_sha256"] == ms.PUBLIC_SOURCE
        )
        self.assertEqual(profile["features"], public["features"])
        for key, value in profile["output_counts"].items():
            self.assertEqual(public[key], value)
        for name, sha in profile["derivation_sha256"].items():
            self.assertEqual(proof["input_sha256"][name], sha)
            self.assertEqual(ms.digest((ROOT / name).read_bytes()), sha)
        self.assertEqual(
            profile["files"]["NOTICE.md"]["sha256"],
            ms.digest((directory / "NOTICE.md").read_bytes()),
        )

    def test_receiving_matches_the_reviewed_head_and_files(self):
        directory = ROOT / "research/qualification/methylation-silver-2026-12-26"
        proof = json.loads(
            (directory / "conversion-receiving.json").read_bytes(), object_pairs_hook=ms.unique
        )
        raw = (directory / "verified-matrices.json").read_bytes()
        retained = json.loads(raw, object_pairs_hook=ms.unique)
        self.assertEqual(proof["retained_pr_receipts_sha256"], ms.digest(raw))
        self.assertEqual(
            proof["normalization_sha256"],
            ms.digest((directory / "normalization.json").read_bytes()),
        )
        conversion = proof["conversion"]
        self.assertEqual(conversion["head"], retained["source_head"])
        self.assertEqual(conversion["tree"], retained["merge_tree"])
        self.assertEqual(conversion["strict_pr"]["native_hook"]["tree"], conversion["tree"])
        self.assertEqual(
            conversion["strict_pr"]["source_tree_sha256"],
            conversion["strict_push"]["source_tree_sha256"],
        )
        self.assertEqual(conversion["strict_push"]["source_revision"], conversion["revision"])
        for field in ("publication_verified", "participant_publication", "scientific_admission"):
            self.assertIs(proof[field], False)
        for scope, key in (("pull_request_silver", "head"), ("main_silver", "revision")):
            report = proof[scope]
            self.assertEqual(report["head"], conversion[key])
            self.assertEqual(len(report["jobs"]), 8)
            self.assertTrue(all(r["conclusion"] == "success" for r in report["jobs"].values()))
        match = proof["comparison"]
        self.assertIs(match["counts_and_hashes_equal"], True)
        self.assertEqual(match["checkout"], conversion["revision"])
        self.assertEqual(match["run_id"], proof["main_silver"]["id"])
        omitted = set(proof["excluded_table_fields"])
        self.assertEqual(
            omitted, {"free_bytes_before", "free_bytes_after", "elapsed_ms", "attempts"}
        )
        tables = {
            r["source_sha256"]: {k: v for k, v in r.items() if k not in omitted}
            for s in retained["shards"]
            for r in s["receipt"]["tables"]
        }
        self.assertEqual(len(tables), match["tables"])
        self.assertEqual(
            sum(len(r["files"]) for r in tables.values()),
            match["all_numerical_artifact_identities"],
        )
        self.assertEqual(
            ms.digest(json.dumps(tables, sort_keys=True, separators=(",", ":")).encode()),
            match["matched_observations_sha256"],
        )
        summary = retained["summary"]["receipt"]
        self.assertEqual(set(summary["shards"]), set(proof["main_shards"]))
        summary.update(
            run_id=str(match["run_id"]),
            attempt=match["attempt"],
            source_revision=match["checkout"],
            shards={
                name: {"artifact_id": str(v["artifact_id"]), "receipt_sha256": v["file_sha256"]}
                for name, v in proof["main_shards"].items()
            },
        )
        self.assertEqual(
            ms.digest((json.dumps(summary, sort_keys=True, indent=2) + "\n").encode()),
            match["summary_sha256"],
        )

    def test_hosted_scope(self) -> None:
        workflow = (ROOT / ".github/workflows/reusable-silver-normalize.yml").read_text()
        self.assertIn("github.event.pull_request.head.repo.id == 1467227964", workflow)
        self.assertIn("methylation-silver-plan.json", workflow)
        self.assertNotIn("id-token:", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("runner.temp }}/*", workflow)
        self.assertIn("qualify_methylation == true", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("max-parallel: 3", workflow)
        self.assertIn("artifact-ids: ${{ steps.expected.outputs.ids }}", workflow)
        self.assertIn("steps.upload.outputs.artifact-id", workflow)
        self.assertIn("methylation_silver.py receive", workflow)
        replay = "research/qualification/methylation-silver-2026-12-26/check_replay.py"
        self.assertEqual(workflow.count(replay), 1)
        self.assertLess(workflow.index("methylation_silver.py receive"), workflow.index(replay))
        self.assertLess(workflow.index(replay), workflow.index("name: methylation-summary-"))
        self.assertIn(f'{replay} "$RUNNER_TEMP/matrix-receipts"', workflow)
        self.assertIn("toJSON(needs.methylation-tables.outputs)", workflow)
        self.assertNotIn("actions: write", workflow)

        self.assertIn("git diff --quiet HEAD^1 HEAD", workflow)
        self.assertIn("needs.silver-normalize.outputs.methylation == 'true'", workflow)
        self.assertIn("path: ${{ runner.temp }}/methylation-${{ matrix.shard }}.json", workflow)
        self.assertNotIn("path: ${{ runner.temp }}/\n", workflow)
        shards = set(
            next(line for line in workflow.splitlines() if line.strip().startswith("shard: ["))
            .split("[")[1][:-1]
            .split(", ")
        )
        self.assertEqual(
            shards,
            {s["profile"]["shard"] for s in ms.plan()["objects"] if s["format"] == "array_matrix"},
        )
