"""Replay the fixed diagnostic job totals and original failures without network access."""

import hashlib
import json
import unittest
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECEIPT = ROOT / "research/qualification/resource-counter-scope-2026-12-27/hosted.json"


class PerformanceHistoryTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(RECEIPT.read_bytes())
        self.failed = self.record["original_failures"]

    def test_all_job_clocks_and_stored_bytes(self):
        self.assertIs(self.record["scientific_admission"], False)
        self.assertIs(self.record["production_accepted"], False)
        self.assertEqual(self.record["qualifying_days"], 0)
        self.assertEqual(len(self.record["lanes"]), 9)
        runs = self.record["runs"]
        # Frozen from the source job and artifact records checked against upload logs.
        source = [self.record["source_pull_request"], self.record["source_tree"], runs]
        payload = json.dumps(source, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(
            hashlib.sha256(payload).hexdigest(),
            "5bd89ebc0d68885570898ec503f57f8e3a693b98f4918feaf38a2e773d28f750",
        )
        self.assertEqual(len(runs), 6)
        self.assertEqual(len({r["id"] for r in runs}), 6)
        self.assertEqual(len({(r["workflow"], r["code_sha256"]) for r in runs}), 3)
        jobs = set()
        uploads = set()
        counts = []
        for event in ("pull_request", "push"):
            by_lane = defaultdict(list)
            outputs = Counter()
            names = set()
            for run in runs:
                if run["event"] != event:
                    continue
                self.assertEqual(run["repository_id"], 1467227964)
                self.assertEqual(run["attempt"], 1)
                self.assertEqual(run["head"] == run["source"], event == "push")
                for job in run["jobs"]:
                    self.assertNotIn(job["job"], jobs)
                    jobs.add(job["job"])
                    self.assertNotIn(job["name"], names)
                    names.add(job["name"])
                    self.assertEqual(job["status"], "success")
                    lane = job["name"].split(" (")[0]
                    spec = self.record["lanes"][lane]
                    self.assertEqual(run["workflow"], spec["workflow"])
                    start = datetime.fromisoformat(job["started"])
                    end = datetime.fromisoformat(job["ended"])
                    elapsed = (end - start).total_seconds()
                    self.assertEqual(job["wall_seconds"], elapsed)
                    self.assertGreater(elapsed, 0)
                    by_lane[lane].append(job["wall_seconds"])
                    self.assertEqual(len(job["artifacts"]), spec["artifacts_per_job"])
                    for artifact in job["artifacts"]:
                        self.assertNotIn(artifact["id"], uploads)
                        uploads.add(artifact["id"])
                        self.assertIn(run["source"], artifact["name"])
                        self.assertRegex(artifact["sha256"], r"^[a-f0-9]{64}$")
                        created = datetime.fromisoformat(artifact["created"])
                        expires = datetime.fromisoformat(artifact["expires"])
                        self.assertLessEqual(start, created)
                        self.assertLessEqual(created, end)
                        days = spec["retention_days"]
                        self.assertEqual(days, 14)
                        self.assertIn(
                            (expires - created).total_seconds(),
                            range(days * 86400 - 3, days * 86400 + 1),
                        )
                        self.assertGreater(artifact["size_bytes"], 0)
                        outputs[lane] += artifact["size_bytes"]
            self.assertEqual(set(by_lane), set(self.record["lanes"]))
            for name, durations in by_lane.items():
                spec = self.record["lanes"][name]
                self.assertEqual(len(durations), spec["instances_per_event"])
                self.assertEqual(
                    spec["by_event"][event],
                    {
                        "jobs": len(durations),
                        "job_seconds": sum(durations),
                        "stored_bytes": outputs[name],
                        "min_seconds": min(durations),
                        "max_seconds": max(durations),
                    },
                )
            counts.append(
                {
                    "event": event,
                    "jobs": len(names),
                    "job_seconds": sum(map(sum, by_lane.values())),
                    "stored_bytes": outputs.total(),
                    "artifacts": sum(
                        len(times) * self.record["lanes"][name]["artifacts_per_job"]
                        for name, times in by_lane.items()
                    ),
                }
            )
        self.assertEqual(counts, self.record["counts"])
        self.assertEqual((len(jobs), len(uploads)), (38, 76))
        self.assertEqual([c["job_seconds"] for c in counts], [13278, 12547])
        self.assertEqual([c["stored_bytes"] for c in counts], [76541235, 76540572])

    def test_original_sesame_and_limma_families(self):
        sources = []
        for pin in self.failed["sources"]:
            raw = (ROOT / pin["path"]).read_bytes()
            self.assertEqual(len(raw), pin["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), pin["sha256"])
            sources.append(json.loads(raw))
        audit, comparison, exchange, manifest = sources
        self.assertIs(audit["rust_replacement_authorized"], False)
        self.assertIs(comparison["per_probe_values_retained"], False)
        self.assertIs(comparison["supplementary_overrides_primary"], False)
        self.assertIs(comparison["all_parity_passed"], False)
        sesame = self.failed["sesame"]
        for key in ("per_probe_values_retained", "supplementary_overrides_primary"):
            self.assertIs(sesame[key], comparison[key])
        primary = []
        for name, size in (("EPIC", 866553), ("EPICv2", 937690)):
            observed = sesame["platforms"][name]
            self.assertEqual(observed["rows_per_stage"], size)
            stages = comparison["platforms"][name]
            self.assertEqual(list(stages), ["raw", "Q", "QC", "QCD", "QCDP", "QCDPB"])
            self.assertEqual(set(stages), set(observed["primary_pairs"]))
            for stage, results in stages.items():
                self.assertEqual(results["rows"], size)
                pairs = observed["primary_pairs"][stage]
                self.assertEqual(set(pairs), {"C_vs_R", "C_vs_Rust"})
                for pair, row in pairs.items():
                    prior = results["pairs"][pair]
                    for key in ("parity_passed", "mask_mismatches", "channel_mismatches"):
                        self.assertEqual(row[key], prior[key])
                    primary.append(row["parity_passed"])
        self.assertEqual(len(primary), sesame["primary_pairs"])
        self.assertEqual(primary.count(False), sesame["failed_primary_pairs"])
        self.assertEqual((len(primary), primary.count(False)), (24, 15))

        limma = self.failed["limma"]
        self.assertIs(exchange["current_all_existing_tolerances_met"], False)
        self.assertEqual(exchange["run"]["id"], limma["receiving_run"])
        self.assertEqual(exchange["total_feature_rows"], limma["technical_comparison_rows"])
        self.assertEqual(exchange["current_failed_pairs"], limma["failed_pairs"])
        for original, copy, failures in zip(
            exchange["families"], limma["families"], (20, 722), strict=True
        ):
            self.assertEqual(copy["rows"], 408966)
            self.assertEqual(copy["mismatches"]["t"], failures)
            self.assertEqual(sum(copy["mismatches"].values()), failures)
            for key in (
                "samples",
                "archive_sha256",
                "archive_bytes",
                "numeric_comparisons",
                "rows",
                "artifact_id",
                "mismatches",
                "prior_comparison",
            ):
                self.assertEqual(original[key], copy[key])
        self.assertEqual(
            sum(f["numeric_comparisons"] for f in limma["families"]),
            exchange["total_numeric_comparisons"],
        )
        self.assertEqual(sum(f["rows"] for f in limma["families"]), exchange["total_feature_rows"])
        archives = limma["separate_preservation_manifest_artifacts"]
        self.assertEqual(len(archives), 6)
        ids = {f["artifact_id"] for f in limma["families"]}
        for record, source in zip(archives, manifest["source_artifacts"], strict=True):
            self.assertNotIn(record["artifact_id"], ids)
            ids.add(record["artifact_id"])
            for key in ("run_id", "artifact_id", "sha256", "size_bytes"):
                self.assertEqual(record[key], source[key])

    def test_artifact_payloads(self):
        raw = RECEIPT.with_name("verified-uploads.json").read_bytes()
        record = json.loads(raw)
        self.assertEqual(record["source_tree"], self.record["source_tree"])
        for key in (
            "performance_acceptance",
            "scientific_admission",
            "production_default_changed",
            "replacement_qualified",
        ):
            self.assertIs(record[key], False)
        self.assertEqual(record["qualifying_days"], 0)
        observed = record["transport"]
        self.assertEqual(
            observed["ledger_sha256"], hashlib.sha256(RECEIPT.read_bytes()).hexdigest()
        )
        jobs = {j["job"]: j for run in self.record["runs"] for j in run["jobs"]}
        uploads = {f["id"]: f for j in jobs.values() for f in j["artifacts"]}
        self.assertEqual(len(jobs), 38)
        self.assertEqual(len(uploads), 76)
        self.assertCountEqual([r["id"] for r in observed["uploads"]], list(uploads))
        self.assertEqual(sum(f["size_bytes"] for f in uploads.values()), observed["stored_bytes"])
        kinds = Counter()
        checked = 0
        for row in observed["uploads"]:
            artifact = uploads[row["id"]]
            method = {".json": "single_json", ".zip": "single_zip"}.get(
                Path(artifact["name"]).suffix, "artifact_zip"
            )
            self.assertEqual(row["method"], method)
            kinds[method] += 1
            self.assertRegex(row["members_sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(row["files"], 0)
            if method == "single_json":
                self.assertEqual(row["files"], 1)
                self.assertEqual(row["unpacked"], artifact["size_bytes"])
            else:
                checked += row["files"]
        self.assertEqual(kinds, observed["transport_counts"])
        self.assertEqual(checked, observed["crc_checked"])
        self.assertEqual(checked + kinds["single_json"], observed["member_count"])
        self.assertEqual(
            sum(row["unpacked"] for row in observed["uploads"]), observed["unpacked_bytes"]
        )
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "6153f88beb547edcc9de5c1fa6343e3332b4c144a8587b544601fcea90b7836c",
        )

    def test_repeated_synthetic_oracle(self):
        work = json.loads(RECEIPT.with_name("verified-uploads.json").read_bytes())["workload"]
        by_run = {r["id"]: r for r in self.record["runs"]}
        self.assertEqual(work["distinct_experiments"], 1)
        self.assertEqual(work["primary"], "inconclusive")
        self.assertEqual(work["diagnostic_differences"], 14522)
        self.assertEqual(work["native_calls_per_run"], 3072)
        self.assertEqual(work["planned_outcomes"], 33792)
        self.assertEqual([r["run"] for r in work["receiving"]], [52144757996, 52150970522])
        shared = work["inputs"]["shared"]
        specific = work["inputs"]["batch_specific"]
        self.assertEqual(len(shared), 17)
        self.assertEqual(len(specific), 8)
        self.assertEqual(work["options"]["batch_indices"], list(range(8)))
        for record in work["receiving"]:
            run = by_run[record["run"]]
            self.assertEqual(record["revision"], run["source"])
            names = {f["id"]: f["name"] for j in run["jobs"] for f in j["artifacts"]}
            tag = f"{run['source']}-{run['id']}-{run['attempt']}"
            self.assertEqual(names[record["anchor"]], f"en07-native-anchor-{tag}.json")
            self.assertEqual(names[record["final"]], f"en07-receiving-{tag}")
            self.assertEqual(set(record["batches"]), set(map(str, range(8))))
            for i, tail in enumerate(specific):
                self.assertEqual(len(tail), 8)
                self.assertTrue(shared.keys().isdisjoint(tail))
                group = record["batches"][str(i)]
                self.assertEqual(names[group["payload"]], f"en07-payload-{tag}-{i}.zip")
                self.assertEqual(names[group["receipt"]], f"en07-receipt-{tag}-{i}.json")
            self.assertEqual(
                set(record["bound_files"]),
                {"metadata.tsv", "known-truth-assembly.json", "sha256sums.txt"},
            )
        outputs = work["matching_outputs"]
        self.assertEqual(len(outputs), 27)
        self.assertEqual(shared, {k: outputs[k] for k in shared})
        reference = work["reference"]
        self.assertEqual(
            reference["path"],
            "research/qualification/t07-evaluator-rollback-2026-12-27/qualification.json",
        )
        earlier = (ROOT / reference["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(earlier).hexdigest(), reference["sha256"])
        originals = json.loads(earlier)["en07_receiving"]["identical_tables"]
        self.assertEqual(len(originals), reference["identical_tables"])
        self.assertEqual(
            {k: v["sha256"] for k, v in outputs.items() if k.endswith(".tsv")}, originals
        )

    def test_synthetic_foundation_inputs_and_receipts(self):
        record = json.loads(RECEIPT.with_name("verified-uploads.json").read_bytes())
        work = record["foundations"]
        jobs = {
            j["job"]: (r, j)
            for r in self.record["runs"]
            for j in r["jobs"]
            if j["name"] == "synthetic-integration"
        }
        uploads = {r["id"]: r for r in record["transport"]["uploads"]}
        self.assertEqual(set(jobs), {161241653906, 161261558517})
        self.assertEqual([x["run_id"] for x in work["runs"]], [52144758021, 52150970644])
        self.assertEqual(len(work["source_files"]), 44)
        for path in (
            "scripts/named_artifact_receiving.py",
            "scripts/t03_cross_disease_meta_harness.py",
            "scripts/model_eval.py",
            "scripts/repo_context.py",
            "scripts/tests/technical_array_reference.R",
            "tools/sesame-rs/crates/meth-io/Cargo.toml",
        ):
            self.assertRegex(work["source_files"][path], r"^[0-9a-f]{64}$")
        self.assertEqual(work["inputs"]["mapping_build_jobs"], 2)
        self.assertEqual(len(work["shared"]), 30)
        self.assertEqual(work["inputs"]["native_receipt"]["verified_files"], 26)
        self.assertEqual(work["inputs"]["exchange"]["purpose"], "synthetic_qualification")
        self.assertEqual(work["inputs"]["build_jobs"], 2)
        self.assertIsNone(work["inputs"]["observed_runtime_threads"])
        self.assertEqual(work["inputs"]["limma_pin"], "c08c53943a7acb9c6a1152df8d79e27cffe7199b")
        self.assertEqual(work["distinct_input_sets"], 1)
        self.assertEqual(work["independent_trials_added"], 0)
        self.assertEqual(work["qualifying_days"], 0)
        for field in (
            "numerical_replacement",
            "scientific_admission",
            "production_ingestion",
            "raw_array_parity",
            "timing_acceptance",
        ):
            self.assertIs(work[field], False)
        distinct = set(work["build_log_lines"]) | set(work["distinct_receipt_keys"])
        self.assertEqual(len(distinct), 5)
        self.assertTrue(distinct.isdisjoint(work["shared"]))
        self.assertEqual(
            work["typed_exchange"],
            dict(
                cells=64,
                analysed_cells=47,
                held_measured_cells=8,
                missing_cells=9,
                estimable_features=6,
                held_features=2,
                closed_form_comparisons=24,
                producer_adjusted_p_family_size=6,
                receiving_bh=dict(family_size=8, tested_count=6, missing_count=2),
                rejection_observed=True,
            ),
        )
        self.assertEqual(work["mapping"]["legacy_differences"], 1)
        self.assertEqual(work["mapping"]["reference_result_cells_each"], 22)
        self.assertEqual(work["mapping"]["rust_result_cells"], 36)
        self.assertIs(work["mapping"]["native_binary_retained"], False)
        for key, n in (("regions", 5), ("pathways", 3), ("cross_study", 5)):
            self.assertEqual(
                work["synthetic_receiving"][key], dict(computed=2, held=n - 2, total=n)
            )
        for entry in work["runs"]:
            run, job = jobs[entry["job_id"]]
            self.assertEqual(
                (entry["run_id"], entry["checkout"], entry["event"]),
                (run["id"], run["source"], run["event"]),
            )
            start, end = map(datetime.fromisoformat, (entry["started"], entry["ended"]))
            self.assertLessEqual(datetime.fromisoformat(job["started"]), start)
            self.assertLess(start, end)
            (asset,) = job["artifacts"]
            self.assertLessEqual(end, datetime.fromisoformat(asset["created"]))
            self.assertEqual(
                (entry["artifact_id"], entry["sha256"], entry["size_bytes"]),
                (asset["id"], asset["sha256"], asset["size_bytes"]),
            )
            self.assertEqual(set(entry["distinct"]), distinct)
            files = {**work["shared"], **entry["distinct"]}
            meta = uploads[entry["artifact_id"]]
            self.assertEqual(meta["files"], len(files))
            self.assertEqual(meta["unpacked"], 136190)
            self.assertEqual(sum(f["size"] for f in files.values()), meta["unpacked"])
            members = [
                dict(path=k, bytes=v["size"], sha256=v["sha256"], crc=v["crc"])
                for k, v in sorted(files.items())
            ]
            encoded = json.dumps(members, sort_keys=True, separators=(",", ":")).encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), entry["member_digest"])
            self.assertEqual(entry["member_digest"], meta["members_sha256"])
        earlier, later = work["runs"]
        self.assertTrue(
            all(
                earlier["distinct"][k]["sha256"] != later["distinct"][k]["sha256"] for k in distinct
            )
        )

    def test_technical_comparison_covers_each_observed_output(self):
        original = json.loads(RECEIPT.with_name("receiver-profile.json").read_bytes())
        self.assertEqual(original["source_tree"], self.record["source_tree"])
        self.assertFalse(original["raw_arrays_downloaded_for_this_review"])
        self.assertFalse(original["standalone_input_recheck"])
        self.assertIs(original["performance_acceptance"], False)
        self.assertIs(original["scientific_admission"], False)
        self.assertIs(original["production_admission"], False)
        self.assertEqual(original["qualifying_days"], 0)
        shared = original["shared"]
        cases = shared["inputs_and_stages"]["cases"]
        self.assertEqual(set(cases), {"EPIC", "EPICv2"})
        self.assertEqual(shared["stages"], ["raw", "Q", "QC", "QCD", "QCDP", "QCDPB"])
        tables = {f"{s}/{engine}" for s in shared["stages"] for engine in ("C", "R", "Rust")}
        total = 0
        for name, size, masks in [("EPIC", 866553, 24), ("EPICv2", 937690, 25)]:
            item = cases[name]
            self.assertEqual((item["rows"], item["mask_tracks"]), (size, masks))
            self.assertEqual(len(item["input_sha256"]), 7)
            self.assertEqual(set(item["tables"]), tables)
            total += sum(row["bytes"] for row in item["tables"].values())
        self.assertEqual(total, shared["table_bytes"])
        self.assertEqual(total, 2697612316)
        rows = sum(item["rows"] for item in cases.values()) * len(shared["stages"])
        counts = shared["counts"]
        self.assertEqual(counts["numeric"], rows * 3 * 5)
        self.assertEqual(counts["discrete"], rows * 3 * 2)
        self.assertEqual(counts["numeric"], counts["finite"] + counts["missing"])
        self.assertLessEqual(counts["minimum_equal"], counts["finite"])
        self.assertEqual(counts["fields"], len(tables) * len(cases) * 5)
        self.assertEqual(
            counts["fields"], counts["all_missing"] + counts["zero_error"] + counts["nonzero_error"]
        )
        jobs = {
            job["job"]: (run, job)
            for run in self.record["runs"]
            for job in run["jobs"]
            if job["name"] == "sesame-repair-parity"
        }
        self.assertEqual([o["event"] for o in original["runs"]], ["pull_request", "push"])
        self.assertEqual([o["record_calls"] for o in original["runs"]], [180, None])
        for observation in original["runs"]:
            run, job = jobs[observation["job"]]
            self.assertEqual(observation["run"], run["id"])
            self.assertEqual(observation["source"], run["source"])
            self.assertEqual(observation["event"], run["event"])
            (asset,) = job["artifacts"]
            self.assertEqual(observation["artifact"], asset["id"])
            self.assertEqual(observation["archive_sha256"], asset["sha256"])
            self.assertLess(observation["elapsed_seconds"], job["wall_seconds"])
            self.assertEqual(observation["retained"], 256)
            self.assertEqual(observation["python_functions"], 737)
            calls = {f["function"]: f["calls"] for f in observation["functions"]}
            self.assertEqual(calls["compare_stage"], 12)
            self.assertEqual(calls["parse_row"], rows * 3)
            self.assertEqual(calls["number"], counts["numeric"])
            self.assertEqual(calls["add"], counts["numeric"])
            observed = observation["platforms"]
            seconds = 0
            for key in cases:
                detail = observed[key]
                self.assertEqual(len(detail["stage_wall_seconds"]), 6)
                self.assertEqual(len(detail["command_wall_seconds"]), 4)
                seconds += sum(detail["stage_wall_seconds"])
            self.assertAlmostEqual(seconds, observation["comparison_wall_seconds"])
            self.assertLess(seconds, observation["python_seconds"])

    def test_invented_receiver_blocks_retain_warmups_and_unstable_arms(self):
        spec = RECEIPT.with_name("receiver-protocol.json").read_bytes()
        plan = json.loads(spec)
        measured = json.loads(RECEIPT.with_name("receiver-bench.json").read_bytes())
        profile = json.loads(RECEIPT.with_name("receiver-profile.json").read_bytes())
        self.assertEqual(hashlib.sha256(spec).hexdigest(), measured["protocol_sha256"])
        self.assertEqual(plan["baseline_sha256"], profile["shared"]["source_sha256"]["receiver"])
        self.assertNotEqual(plan["baseline_sha256"], plan["candidate_sha256"])
        self.assertEqual(plan["order"], ["equal", "mixed", "unequal", "missing"])
        self.assertEqual(list(measured["workloads"]), plan["order"])
        self.assertEqual(plan["schedule"]["max_spread_basis_points"], 2000)
        self.assertEqual(plan["schedule"]["warmups"], 1)
        self.assertEqual(plan["schedule"]["repetitions"], 9)
        self.assertIs(measured["performance_acceptance"], False)
        self.assertIs(measured["scientific_admission"], False)
        self.assertIs(measured["production_default_changed"], False)
        commands = 0
        for case, result in measured["workloads"].items():
            spec_case = plan["workloads"][case]
            self.assertEqual(result["stdout_sha256"], spec_case["expected_stdout_sha256"])
            self.assertEqual(result["first_arm"], spec_case["first_arm"])
            self.assertEqual(result["classification"], "inconclusive")
            self.assertEqual(result["rejection_reasons"], ["within_block_spread"])
            wall = result["wall_ns_in_execution_order"]
            self.assertEqual(len(wall), 20)
            self.assertTrue(all(type(v) is int and 0 < v < 3_000_000_000 for v in wall))
            self.assertEqual(len(wall), result["completed_and_matched"])
            commands += len(wall)
            over = []
            for arm in ("baseline", "candidate"):
                offset = int(arm != result["first_arm"])
                samples = sorted(wall[2 * i + ((offset + i) % 2)] for i in range(1, 10))
                self.assertEqual(samples[4], result["median_ns"][arm])
                if (samples[-1] - samples[0]) * 5 > samples[4]:
                    over.append(arm)
            self.assertTrue(over)
            self.assertEqual(over, result["over_spread"])
        self.assertEqual(commands, 80)
        self.assertEqual(
            measured["totals"],
            dict(
                commands=commands,
                warmups=8,
                matched=commands,
                independent_blocks_verified=0,
                qualifying_days=0,
                stable_workloads=0,
            ),
        )

    def test_fixture_annotations_keep_both_driver_identities(self):
        spec = json.loads(RECEIPT.with_name("receiver-protocol.json").read_bytes())
        note = json.loads(RECEIPT.with_name("receiver-review.json").read_bytes())
        data = RECEIPT.with_name("receiver-fixture.py").read_bytes()
        self.assertEqual(data.count(b": receiver.Record ="), 2)
        old = data.replace(b": receiver.Record =", b" =")
        replay = note["repair"]["typed_replay"]
        self.assertEqual(replay["original"], hashlib.sha256(old).hexdigest())
        self.assertEqual(replay["driver"], hashlib.sha256(data).hexdigest())
        self.assertEqual(
            replay["original"],
            spec["shared_sources"][
                RECEIPT.with_name("receiver-fixture.py").relative_to(ROOT).as_posix()
            ],
        )
        self.assertEqual(replay["matched"], replay["commands"])
        self.assertEqual(
            (replay["inputs"], replay["commands"], replay["timings_added"]), (12, 8, 0)
        )
        self.assertEqual(note["reviewed"]["receiver_sha256"], spec["candidate_sha256"])
        for kind in ("profile", "bench", "protocol"):
            record = RECEIPT.with_name(f"receiver-{kind}.json").read_bytes()
            self.assertEqual(note["reviewed"][f"{kind}_sha256"], hashlib.sha256(record).hexdigest())
