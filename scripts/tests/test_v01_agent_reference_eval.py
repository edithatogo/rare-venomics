"""Invented synthetic fixtures only; no real clinical source or scientific admission."""

from __future__ import annotations

import contextlib
import copy
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_annotation_intake import prepare_packet, receive_reference
from clinical_extraction_eval import Document, benchmark_digest
from clinical_extraction_run import decode_response
from v01_agent_reference_eval import evaluate_agent_reference, main


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def write_json(path: Path, value: object) -> str:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return digest(path)


def agent_identity(
    suffix: str,
    *,
    provider: str = "PRIVATE-provider-alpha",
    model: str = "PRIVATE-model-alpha",
    model_revision: str | None = None,
    run_id: str | None = None,
    elapsed_seconds: float | None = None,
    session_id: str | None = None,
) -> dict[str, object]:
    return {
        "reviewer_id": "PRIVATE-agent-" + suffix,
        "kind": "agent",
        "provider": provider,
        "model": model,
        "model_revision": model_revision,
        "runtime": "PRIVATE-runtime",
        "session_id": session_id or ("PRIVATE-session-" + suffix),
        "run_id": run_id,
        "prompt_sha256": "a" * 64,
        "execution_record_sha256": "b" * 64,
        "elapsed_seconds": elapsed_seconds,
        "completed_at": "2026-01-02T10:00:00Z",
    }


def make_evidence(
    text: str,
    literal: str,
    *,
    assertion: str = "present",
    time: str = "current",
    subject: str = "patient",
) -> dict[str, object]:
    start = text.index(literal)
    return {
        "start": start,
        "end": start + len(literal),
        "literal": literal,
        "assertion": assertion,
        "time": time,
        "subject": subject,
    }


class AgentReferenceEvalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.headers = ["CSIRO_ID", "EVENT_TYPE", "SWEATING", "EVENT_COMMENTS", "PATIENT_COMMENTS"]
        # Invented rows covering development, two evaluation groups, exclusion, and no-text.
        self.source_rows = [
            ["PRIVATE-src-dev", "sting", "", "Patient had sweating at scene.", ""],
            [
                "PRIVATE-src-ev1",
                "sting",
                "",
                "Marked sweating noted.",
                "Denied chills; no sweat mention here.",
            ],
            [
                "PRIVATE-src-ev2",
                "sting",
                "",
                "Friend had sweating earlier.",
                "Possible diaphoresis reported.",
            ],
            ["PRIVATE-src-excl", "sting", "", "Corrupted duplicate note.", ""],
            ["PRIVATE-src-notext", "sting", "", " ", ""],
            ["PRIVATE-src-filled", "sting", "yes", "Sweating recorded.", ""],
        ]
        self.original = self.root / "original.csv"
        self.expanded = self.root / "expanded.csv"
        self.protocol = self.root / "protocol.json"
        self.instructions = self.root / "instructions.md"
        self.instructions.write_text(
            "Invented agent review instructions for sweating.\n", encoding="utf-8"
        )
        self.instructions_hash = digest(self.instructions)
        self._write_sources()

        self.packet_dir = self.root / "packet"
        prepare_packet(
            self.protocol,
            self.original,
            self.expanded,
            self.instructions,
            self.packet_dir,
            expected_protocol_sha256=self.protocol_hash,
            expected_instructions_sha256=self.instructions_hash,
            review_kind="agent",
        )
        self.packet_paths = {
            "packet": self.packet_dir / "private-index.json",
            "first_pass_a": self.packet_dir / "reviewer-a.json",
            "first_pass_b": self.packet_dir / "reviewer-b.json",
            "mapping": self.packet_dir / "mapping.json",
            "adjudication": self.packet_dir / "adjudication.json",
        }
        self.packet = json.loads(self.packet_paths["packet"].read_text(encoding="utf-8"))
        self.docs = {row["document_id"]: row for row in self.packet["documents"]}
        self.by_key_field = {
            (row["source_key"], row["source_field"]): row["document_id"]
            for row in self.packet["documents"]
        }
        self.received_dir, self.reference_sha256 = self._receive_default()

        self.rules_path = self.root / "rules.json"
        self.rules_data: dict[str, object] = {
            "schema": "v01-literal-rules-v1",
            "target": "sweating",
            "rules": [
                {
                    "literal": "sweating",
                    "assertion": "present",
                    "time": "current",
                    "subject": "patient",
                }
            ],
        }
        self.rules_sha256 = write_json(self.rules_path, self.rules_data)
        self.eval_counter = 0

    def _write_sources(self) -> None:
        snapshots: dict[str, object] = {}
        for name, path, rows, kind in (
            ("original_2017_csv", self.original, self.source_rows[:2], "original_published_csv"),
            ("expanded_2018_csv", self.expanded, self.source_rows, "expanded_original_csv"),
        ):
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerow(self.headers)
            writer.writerows(rows)
            path.write_bytes(stream.getvalue().encode("cp1252"))
            counts = Counter(row[1] for row in rows)
            snapshots[name] = {
                "kind": kind,
                "bytes": path.stat().st_size,
                "sha256": digest(path),
                "encoding": "cp1252",
                "ordered_headers": self.headers,
                "row_count": len(rows),
                "source_event_type_counts": {
                    key: counts[key] for key in ("sting", "specimen", "salp")
                },
            }
        self.protocol_hash = write_json(
            self.protocol,
            {
                "schema": "v01-eatlas-field-presence-protocol-v1",
                "source_key": {"field": "CSIRO_ID", "normalization": "strip_exterior_whitespace"},
                "presence_rule": "strip_exterior_whitespace_nonempty",
                "field_mapping": "exact_header_union_no_aliases",
                "snapshots": snapshots,
                "source_version_comparison": {
                    "shared_record_identifiers": 2,
                    "original_only_record_identifiers": 0,
                    "expanded_only_record_identifiers": len(self.source_rows) - 2,
                },
                "scientific_admission": False,
                "clinical_effects_fitted": False,
                "public_row_redistribution": False,
            },
        )

    def _receive_default(
        self,
        *,
        reuse_adjudication_session: bool = False,
        different_first_pass_models: bool = False,
        single_eval_group: bool = False,
        no_dev_or_excluded: bool = False,
        mapping_v3: bool = False,
        output_name: str = "received",
    ) -> tuple[Path, str]:
        a = json.loads(self.packet_paths["first_pass_a"].read_text(encoding="utf-8"))
        b = json.loads(self.packet_paths["first_pass_b"].read_text(encoding="utf-8"))
        mapping = json.loads(self.packet_paths["mapping"].read_text(encoding="utf-8"))
        adj = json.loads(self.packet_paths["adjudication"].read_text(encoding="utf-8"))

        a_id = agent_identity(
            "A",
            model_revision="PRIVATE-rev-a",
            run_id="PRIVATE-run-A",
            elapsed_seconds=12.5,
        )
        b_id = agent_identity(
            "B",
            provider="PRIVATE-provider-beta"
            if different_first_pass_models
            else "PRIVATE-provider-alpha",
            model="PRIVATE-model-beta" if different_first_pass_models else "PRIVATE-model-alpha",
            elapsed_seconds=None,
        )
        m_id = agent_identity("M", elapsed_seconds=4.0)
        c_id = agent_identity(
            "C",
            elapsed_seconds=6.0,
            session_id="PRIVATE-session-A" if reuse_adjudication_session else "PRIVATE-session-C",
        )
        a["reviewer"] = a_id
        b["reviewer"] = b_id
        mapping["reviewer"] = m_id
        adj["reviewer"] = c_id
        a["isolated_first_pass"] = True
        b["isolated_first_pass"] = True
        mapping["locked"] = True

        dev_id = self.by_key_field[("PRIVATE-src-dev", "EVENT_COMMENTS")]
        ev1_e = self.by_key_field[("PRIVATE-src-ev1", "EVENT_COMMENTS")]
        ev1_p = self.by_key_field[("PRIVATE-src-ev1", "PATIENT_COMMENTS")]
        ev2_e = self.by_key_field[("PRIVATE-src-ev2", "EVENT_COMMENTS")]
        ev2_p = self.by_key_field[("PRIVATE-src-ev2", "PATIENT_COMMENTS")]
        excl_id = self.by_key_field[("PRIVATE-src-excl", "EVENT_COMMENTS")]

        # Synthetic disagreement scenarios covering exact match, evidence mismatch,
        # status disagreement, ambiguous first pass, and adjudication alignment.
        def label_row(
            doc_id: str,
            status: str,
            evidence: dict[str, object] | None,
            reason: str,
            seconds: float | None,
        ) -> dict[str, object]:
            return {
                "document_id": doc_id,
                "status": status,
                "evidence": evidence,
                "reason": reason,
                "seconds": seconds,
            }

        dev_ev = make_evidence(self.docs[dev_id]["text"], "sweating")
        ev1_ev = make_evidence(self.docs[ev1_e]["text"], "sweating")
        ev2_e_a = make_evidence(self.docs[ev2_e]["text"], "sweating", subject="patient")
        ev2_e_b = make_evidence(
            self.docs[ev2_e]["text"], "sweating", time="historical", subject="other"
        )
        ev2_p_a = make_evidence(
            self.docs[ev2_p]["text"],
            "Possible diaphoresis",
            assertion="uncertain",
            time="unknown",
            subject="patient",
        )
        ev2_p_adj = make_evidence(
            self.docs[ev2_p]["text"],
            "Possible diaphoresis",
            assertion="uncertain",
            time="current",
            subject="unknown",
        )

        excl_status = "no_nominated_fact" if no_dev_or_excluded else "excluded"
        a_map = {
            dev_id: label_row(dev_id, "evidence", dev_ev, "PRIVATE-reason-a", 1.5),
            ev1_e: label_row(ev1_e, "evidence", ev1_ev, "PRIVATE-reason-a", 2.0),
            ev1_p: label_row(ev1_p, "no_nominated_fact", None, "PRIVATE-reason-a", 1.0),
            ev2_e: label_row(ev2_e, "evidence", ev2_e_a, "PRIVATE-reason-a", 2.5),
            ev2_p: label_row(ev2_p, "evidence", ev2_p_a, "PRIVATE-reason-a", 3.0),
            excl_id: label_row(excl_id, excl_status, None, "PRIVATE-reason-a", 0.5),
        }
        b_map = {
            dev_id: label_row(dev_id, "evidence", dev_ev, "PRIVATE-reason-b", None),
            ev1_e: label_row(ev1_e, "evidence", ev1_ev, "PRIVATE-reason-b", None),
            ev1_p: label_row(ev1_p, "no_nominated_fact", None, "PRIVATE-reason-b", None),
            ev2_e: label_row(ev2_e, "evidence", ev2_e_b, "PRIVATE-reason-b", None),
            ev2_p: label_row(ev2_p, "ambiguous", None, "PRIVATE-reason-b-ambig", None),
            excl_id: label_row(excl_id, "no_nominated_fact", None, "PRIVATE-reason-b", None),
        }
        adj_map = {
            dev_id: label_row(dev_id, "evidence", dev_ev, "PRIVATE-adj", None),
            ev1_e: label_row(ev1_e, "evidence", ev1_ev, "PRIVATE-adj", None),
            ev1_p: label_row(ev1_p, "no_nominated_fact", None, "PRIVATE-adj", None),
            ev2_e: label_row(ev2_e, "evidence", ev2_e_b, "PRIVATE-adj", None),
            ev2_p: label_row(ev2_p, "evidence", ev2_p_adj, "PRIVATE-adj", None),
            excl_id: label_row(excl_id, excl_status, None, "PRIVATE-adj-excl", None),
        }
        order = [row["document_id"] for row in self.packet["documents"]]
        a["units"] = [a_map[doc_id] for doc_id in order]
        b["units"] = [b_map[doc_id] for doc_id in order]
        adj["units"] = [adj_map[doc_id] for doc_id in order]

        for row in mapping["units"]:
            doc_id = row["document_id"]
            src = self.docs[doc_id]["source_key"]
            if doc_id == excl_id and not no_dev_or_excluded:
                row.update(
                    status="excluded",
                    reason="PRIVATE-excluded-reason",
                    uncertainty="PRIVATE-unc",
                    seconds=1.0,
                )
            elif doc_id == dev_id and not no_dev_or_excluded:
                row.update(
                    status="admitted",
                    event_id="PRIVATE-ev-dev",
                    group_id="PRIVATE-grp-dev",
                    group_basis="reviewed_event",
                    partition="development",
                    reason="PRIVATE-map-dev",
                    uncertainty="",
                    seconds=1.0,
                )
            elif src == "PRIVATE-src-ev1":
                row.update(
                    status="admitted",
                    report_id="PRIVATE-rep-ev1",
                    group_id="PRIVATE-grp-ev1",
                    group_basis="reviewed_report",
                    partition="evaluation",
                    reason="PRIVATE-map-ev1",
                    uncertainty="",
                    seconds=1.0,
                )
            else:
                row.update(
                    status="admitted",
                    group_id="PRIVATE-grp-ev1" if single_eval_group else "PRIVATE-grp-ev2",
                    group_basis="conservative_possible_overlap",
                    partition="evaluation",
                    reason="PRIVATE-map-ev2",
                    uncertainty="PRIVATE-possible-overlap",
                    seconds=None,
                )

        if mapping_v3:
            mapping["schema"] = "v01-source-mapping-v3"
            for row in mapping["units"]:
                report = row.pop("report_id")
                row["report_associations"] = (
                    []
                    if report is None
                    else [
                        {
                            "report_id": report,
                            "relationship": "supplied_citation",
                            "basis": "Invented supplied citation.",
                            "uncertainty": "External report unverified.",
                        },
                        {
                            "report_id": report + "-possible",
                            "relationship": "possible_report",
                            "basis": "Invented possible overlap.",
                            "uncertainty": "Candidate report not resolved.",
                        },
                    ]
                )
                row["uncertainty"] = row["uncertainty"] or "Report identity unresolved."
                if report is not None:
                    row["group_basis"] = "conservative_possible_overlap"

        run_dir = self.root / f"inputs-{output_name}"
        run_dir.mkdir()
        packet_copy = run_dir / "private-index.json"
        packet_copy.write_bytes(self.packet_paths["packet"].read_bytes())
        pins: dict[str, str] = {"packet": digest(packet_copy)}
        for key, value, filename in (
            ("first_pass_a", a, "reviewer-a.json"),
            ("first_pass_b", b, "reviewer-b.json"),
            ("mapping", mapping, "mapping.json"),
        ):
            value["packet_sha256"] = pins["packet"]
            pins[key] = write_json(run_dir / filename, value)
        adj["packet_sha256"] = pins["packet"]
        adj["first_pass_sha256"] = [pins["first_pass_a"], pins["first_pass_b"]]
        adj["mapping_sha256"] = pins["mapping"]
        pins["adjudication"] = write_json(run_dir / "adjudication.json", adj)

        out_dir = self.root / output_name
        receipt = receive_reference(
            packet_copy,
            run_dir / "reviewer-a.json",
            run_dir / "reviewer-b.json",
            run_dir / "mapping.json",
            run_dir / "adjudication.json",
            out_dir,
            expected_hashes=pins,
            review_kind="agent",
        )
        return out_dir, receipt["whole_file_sha256"]["private_reference"]

    def _next_output(self) -> Path:
        self.eval_counter += 1
        return self.root / f"eval-out-{self.eval_counter}"

    def _clone_received(self, name: str) -> tuple[Path, dict[str, object]]:
        dst = self.root / f"clone-{name}"
        dst.mkdir()
        for child in self.received_dir.iterdir():
            (dst / child.name).write_bytes(child.read_bytes())
        ref = json.loads((dst / "agent-reference.json").read_text(encoding="utf-8"))
        return dst, ref

    def _repin_and_run(
        self, dst: Path, ref: dict[str, object], file_updates: dict[str, object]
    ) -> dict[str, object]:
        key_for_file = {
            "private-index.json": "packet",
            "first-pass-a.json": "first_pass_a",
            "first-pass-b.json": "first_pass_b",
            "mapping.json": "mapping",
            "adjudication.json": "adjudication",
        }
        hashes: dict[str, str] = dict(ref["input_sha256"])  # type: ignore[arg-type]
        for fname, payload in file_updates.items():
            hashes[key_for_file[fname]] = write_json(dst / fname, payload)
        ref["input_sha256"] = hashes
        ref_sha = write_json(dst / "agent-reference.json", ref)
        return evaluate_agent_reference(
            dst,
            self.rules_path,
            self._next_output(),
            expected_reference_sha256=ref_sha,
            expected_rules_sha256=self.rules_sha256,
        )

    def test_malformed_preserved_schema_returns_generic_cli_failure(self) -> None:
        for i, schema in enumerate(([], {"PRIVATE-schema": "value"})):
            dst, ref = self._clone_received(f"schema-shape-{i}")
            mapping = json.loads((dst / "mapping.json").read_text())
            mapping["schema"] = schema
            ref["input_sha256"]["mapping"] = write_json(dst / "mapping.json", mapping)
            ref_sha = write_json(dst / "agent-reference.json", ref)
            output = self._next_output()
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = main(
                    [
                        "--received-dir",
                        str(dst),
                        "--reference-sha256",
                        ref_sha,
                        "--rules",
                        str(self.rules_path),
                        "--rules-sha256",
                        self.rules_sha256,
                        "--output-dir",
                        str(output),
                    ]
                )
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(stdout.getvalue())["status"], "failed")
            self.assertNotIn("PRIVATE", stdout.getvalue() + stderr.getvalue())
            self.assertFalse(output.exists())

    def test_v3_mapping_is_received_and_evaluated_with_exact_adjudication_binding(self) -> None:
        received, reference_sha = self._receive_default(mapping_v3=True, output_name="received-v3")
        result = evaluate_agent_reference(
            received,
            self.rules_path,
            self._next_output(),
            expected_reference_sha256=reference_sha,
            expected_rules_sha256=self.rules_sha256,
        )
        self.assertIsInstance(result, dict)
        mapping = json.loads((received / "mapping.json").read_text())
        self.assertEqual(mapping["schema"], "v01-source-mapping-v3")
        self.assertTrue(any(len(row["report_associations"]) == 2 for row in mapping["units"]))
        # A fresh outer pin cannot substitute for adjudication of the exact mapping bytes.
        mapping["units"][0]["uncertainty"] = "Changed after adjudication."
        mapping_sha = write_json(received / "mapping.json", mapping)
        ref = json.loads((received / "agent-reference.json").read_text())
        ref["input_sha256"]["mapping"] = mapping_sha
        ref_sha = write_json(received / "agent-reference.json", ref)
        with self.assertRaisesRegex(ValueError, "adjudication hash bindings"):
            evaluate_agent_reference(
                received,
                self.rules_path,
                self._next_output(),
                expected_reference_sha256=ref_sha,
                expected_rules_sha256=self.rules_sha256,
            )

    def test_end_to_end_agent_reference_evaluation_and_privacy(self) -> None:
        out_dir = self._next_output()
        result = evaluate_agent_reference(
            self.received_dir,
            self.rules_path,
            out_dir,
            expected_reference_sha256=self.reference_sha256,
            expected_rules_sha256=self.rules_sha256,
        )
        self.assertEqual(result["schema"], "v01-agent-reference-evaluation-v1")
        self.assertEqual(result["status"], "private_agent_reference_evaluated")
        self.assertEqual(result["target"], "sweating")
        self.assertEqual(result["agent_reference_sha256"], self.reference_sha256)
        self.assertEqual(result["agent_reference_schema"], "v01-agent-adjudicated-reference-v1")
        self.assertEqual(result["reference_kind"], "agent_adjudicated_source_documentation")
        self.assertEqual(result["comparison_interpretation"], "agreement_with_agent_reference")
        self.assertEqual(result["rules_sha256"], self.rules_sha256)
        self.assertEqual(result["rule_count"], 1)

        eval_file = out_dir / "agent-evaluation.json"
        self.assertEqual(out_dir.stat().st_mode & 0o777, 0o700)
        self.assertEqual(eval_file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(result["evaluation_sha256"], digest(eval_file))

        # Partition & grouping summary
        partition = result["partition_summary"]
        self.assertEqual(partition["packet_documents"], 6)
        self.assertEqual(partition["admitted_documents"], 5)
        self.assertEqual(partition["excluded_documents"], 1)
        self.assertEqual(partition["development_documents"], 1)
        self.assertEqual(partition["evaluation_documents"], 4)
        self.assertEqual(partition["development_groups"], 1)
        self.assertEqual(partition["evaluation_groups"], 2)
        self.assertEqual(partition["evaluation_reference_evidence"], 3)
        self.assertEqual(partition["evaluation_reference_no_nominated_fact"], 1)
        self.assertEqual(
            partition["grouping_basis_counts"],
            {
                "conservative_possible_overlap": 2,
                "reviewed_event": 1,
                "reviewed_report": 2,
            },
        )

        # Deterministic baseline metrics (evaluation partition = 4 units)
        s_only = result["scores"]["structured_only"]
        self.assertEqual(
            (s_only["tp"], s_only["fp"], s_only["fn"], s_only["missing"], s_only["abstained"]),
            (0, 0, 3, 4, 0),
        )
        lit = result["scores"]["literal_baseline"]
        self.assertEqual(
            (
                lit["tp"],
                lit["fp"],
                lit["fn"],
                lit["correct_empty"],
                lit["abstained"],
                lit["missing"],
            ),
            (1, 1, 2, 1, 2, 0),
        )
        self.assertEqual(
            (
                lit["span_errors"],
                lit["assertion_errors"],
                lit["time_errors"],
                lit["subject_errors"],
            ),
            (0, 0, 1, 1),
        )
        self.assertEqual(result["scores"]["supplemented_baseline"], lit)

        # Paired comparison separates additional exact evidence matches from correct-empty gains
        paired = result["paired_comparisons"]["structured_only_vs_literal_baseline"]
        self.assertEqual(paired["units"], 4)
        self.assertEqual(paired["declared_groups"], 2)
        self.assertEqual(paired["candidate_only_correct"], 2)
        self.assertEqual(paired["baseline_only_correct"], 0)
        self.assertEqual(paired["additional_exact_evidence_matches"], 1)
        self.assertEqual(paired["correct_empty_abstention_gains"], 1)
        self.assertAlmostEqual(paired["exact_agreement_delta"], 0.5)
        self.assertEqual(paired["leave_one_group_out_delta_range"], [0.0, 1.0])
        self.assertEqual(
            result["paired_comparisons"]["structured_only_vs_supplemented_baseline"], paired
        )

        # First-pass inter-agent agreement (all 6 packet docs & 4 eval docs)
        all_agree = result["inter_agent_agreement"]["all_packet_documents"]
        self.assertEqual(all_agree["documents"], 6)
        self.assertEqual(all_agree["exact_agreement"], 3)
        self.assertEqual(all_agree["status_agreement_evidence_mismatch"], 1)
        self.assertEqual(all_agree["status_disagreement"], 2)
        self.assertAlmostEqual(all_agree["exact_agreement_rate"], 0.5)
        self.assertEqual(
            all_agree["adjudication_alignment"],
            {
                "matched_both_first_passes": 3,
                "matched_first_pass_a_only": 1,
                "matched_first_pass_b_only": 1,
                "differed_from_both_first_passes": 1,
            },
        )
        eval_agree = result["inter_agent_agreement"]["evaluation_documents"]
        self.assertEqual(eval_agree["documents"], 4)
        self.assertEqual(eval_agree["exact_agreement"], 2)
        self.assertEqual(eval_agree["status_agreement_evidence_mismatch"], 1)
        self.assertEqual(eval_agree["status_disagreement"], 1)
        self.assertEqual(
            eval_agree["adjudication_alignment"],
            {
                "matched_both_first_passes": 2,
                "matched_first_pass_a_only": 0,
                "matched_first_pass_b_only": 1,
                "differed_from_both_first_passes": 1,
            },
        )

        # Agent execution resource summary
        resources = result["agent_resources"]
        self.assertTrue(resources["same_provider_and_model_first_passes"])
        self.assertFalse(resources["adjudication_session_reused"])
        self.assertEqual(resources["roles"]["first_pass_a"]["elapsed_seconds"], 12.5)
        self.assertEqual(resources["roles"]["first_pass_a"]["unit_seconds_observed_count"], 6)
        self.assertEqual(resources["roles"]["first_pass_a"]["unit_seconds_unavailable_count"], 0)
        self.assertAlmostEqual(resources["roles"]["first_pass_a"]["unit_seconds_total"], 10.5)
        self.assertTrue(resources["roles"]["first_pass_a"]["model_revision_available"])
        self.assertTrue(resources["roles"]["first_pass_a"]["run_id_available"])
        self.assertIsNone(resources["roles"]["first_pass_b"]["elapsed_seconds"])
        self.assertEqual(resources["roles"]["first_pass_b"]["unit_seconds_observed_count"], 0)
        self.assertEqual(resources["roles"]["first_pass_b"]["unit_seconds_unavailable_count"], 6)
        self.assertIsNone(resources["roles"]["first_pass_b"]["unit_seconds_total"])
        self.assertFalse(resources["roles"]["first_pass_b"]["model_revision_available"])
        self.assertFalse(resources["roles"]["first_pass_b"]["run_id_available"])
        self.assertEqual(resources["roles"]["mapping"]["unit_seconds_observed_count"], 4)
        self.assertEqual(resources["roles"]["mapping"]["unit_seconds_unavailable_count"], 2)
        self.assertIsNone(resources["roles"]["mapping"]["unit_seconds_total"])

        # Explicit non-claims
        for key in (
            "clinical_admission",
            "clinical_accuracy_validated",
            "human_workload_estimated",
            "independent_errors_proven",
            "agent_session_isolation_proven",
            "agent_execution_records_verified",
            "semantic_unsupportedness_measured",
            "public_release_approved",
        ):
            self.assertIs(result[key], False)

        # Zero disclosure sentinel check on both returned dict and written file
        encoded = json.dumps(result) + eval_file.read_text(encoding="utf-8")
        for sentinel in [
            "PRIVATE",
            "diaphoresis",
            "Marked",
            "Corrupted",
            "Patient had",
            "Friend had",
            str(self.root),
            *self.docs,
        ]:
            self.assertNotIn(sentinel, encoded)

    def test_zero_dev_zero_excluded_and_multi_rule_sentinel_privacy(self) -> None:
        received_dir, ref_sha = self._receive_default(
            no_dev_or_excluded=True,
            output_name="received-all-eval",
        )
        rules_path = self.root / "multi-rules.json"
        rules_sha = write_json(
            rules_path,
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [
                    {
                        "literal": "PRIVATE-inert-token",
                        "assertion": "present",
                        "time": "current",
                        "subject": "patient",
                    },
                    {
                        "literal": "Possible diaphoresis",
                        "assertion": "uncertain",
                        "time": "current",
                        "subject": "unknown",
                    },
                ],
            },
        )
        out_dir = self._next_output()
        result = evaluate_agent_reference(
            received_dir,
            rules_path,
            out_dir,
            expected_reference_sha256=ref_sha,
            expected_rules_sha256=rules_sha,
        )
        self.assertEqual(result["partition_summary"]["development_documents"], 0)
        self.assertEqual(result["partition_summary"]["excluded_documents"], 0)
        self.assertEqual(result["partition_summary"]["evaluation_documents"], 6)
        self.assertEqual(result["rule_count"], 2)
        self.assertEqual(result["scores"]["literal_baseline"]["tp"], 1)
        encoded = json.dumps(result) + (out_dir / "agent-evaluation.json").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("PRIVATE-inert-token", encoded)
        self.assertNotIn("Possible diaphoresis", encoded)

    def test_single_eval_group_session_reuse_and_different_models(self) -> None:
        received_dir, ref_sha = self._receive_default(
            reuse_adjudication_session=True,
            different_first_pass_models=True,
            single_eval_group=True,
            output_name="received-single-group",
        )
        result = evaluate_agent_reference(
            received_dir,
            self.rules_path,
            self._next_output(),
            expected_reference_sha256=ref_sha,
            expected_rules_sha256=self.rules_sha256,
        )
        self.assertTrue(result["agent_resources"]["adjudication_session_reused"])
        self.assertFalse(result["agent_resources"]["same_provider_and_model_first_passes"])
        self.assertIsNone(
            result["paired_comparisons"]["structured_only_vs_literal_baseline"][
                "leave_one_group_out_delta_range"
            ]
        )

    def test_tampered_reference_pins_schema_and_all_nonclaims_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_agent_reference(
                self.received_dir,
                self.rules_path,
                self._next_output(),
                expected_reference_sha256="f" * 64,
                expected_rules_sha256=self.rules_sha256,
            )
        ref_path = self.received_dir / "agent-reference.json"
        original_ref = json.loads(ref_path.read_text(encoding="utf-8"))
        mutations: list[tuple[str, object, str]] = [
            ("schema", lambda d: d.update(schema="v01-mechanical-reference-v1"), "contract"),
            ("target", lambda d: d.update(target="pain"), "contract"),
            ("ref-kind", lambda d: d.update(reference_kind="human_adjudicated"), "contract"),
            (
                "interp",
                lambda d: d.update(comparison_interpretation="clinical_accuracy"),
                "contract",
            ),
            ("timing", lambda d: d.update(timing_semantics="imputed"), "contract"),
            ("struct", lambda d: d.update(structured_observations=[{"unit": "bad"}]), "contract"),
            ("clin-adm", lambda d: d.update(clinical_admission=True), "non-claim"),
            ("clin-acc", lambda d: d.update(clinical_accuracy_validated=True), "non-claim"),
            ("workload", lambda d: d.update(human_workload_estimated=True), "non-claim"),
            ("indep-err", lambda d: d.update(independent_errors_proven=True), "non-claim"),
            ("iso-prov", lambda d: d.update(agent_session_isolation_proven=True), "non-claim"),
            ("exec-ver", lambda d: d.update(agent_execution_records_verified=True), "non-claim"),
            ("reuse-flip", lambda d: d.update(adjudication_session_reused=True), "reuse mismatch"),
            ("bench-sha", lambda d: d.update(benchmark_sha256="0" * 64), "benchmark digest"),
            (
                "dup-ref",
                lambda d: d["reference"].append(copy.deepcopy(d["reference"][0])),
                "duplicate reference",
            ),
            ("bad-field", lambda d: d["reference"][0].update(field="other"), "duplicate reference"),
            (
                "dup-excl",
                lambda d: d["excluded_document_ids"].append(d["excluded_document_ids"][0]),
                "duplicate excluded",
            ),
            (
                "prov-mismatch",
                lambda d: d["reviewer_provenance"]["first_pass_a"].update(provider="other"),
                "provenance mismatch",
            ),
        ]
        for label, mutate, regex in mutations:
            mutated = copy.deepcopy(original_ref)
            mutate(mutated)  # type: ignore[operator]
            new_sha = write_json(ref_path, mutated)
            with self.subTest(mutation=label), self.assertRaisesRegex(ValueError, regex):
                evaluate_agent_reference(
                    self.received_dir,
                    self.rules_path,
                    self._next_output(),
                    expected_reference_sha256=new_sha,
                    expected_rules_sha256=self.rules_sha256,
                )
        write_json(ref_path, original_ref)

    def test_tampered_and_symlinked_preserved_intake_files_fail_closed(self) -> None:
        for filename in (
            "private-index.json",
            "first-pass-a.json",
            "first-pass-b.json",
            "mapping.json",
            "adjudication.json",
        ):
            target = self.received_dir / filename
            original = target.read_bytes()
            target.write_bytes(original + b" ")
            with self.subTest(file=filename), self.assertRaises(ValueError):
                evaluate_agent_reference(
                    self.received_dir,
                    self.rules_path,
                    self._next_output(),
                    expected_reference_sha256=self.reference_sha256,
                    expected_rules_sha256=self.rules_sha256,
                )
            target.write_bytes(original)

        # Symlinked preserved file inside received_dir is rejected
        dst, ref = self._clone_received("symlink-preserved")
        external = self.root / "external-pass-a.json"
        external.write_bytes((dst / "first-pass-a.json").read_bytes())
        (dst / "first-pass-a.json").unlink()
        (dst / "first-pass-a.json").symlink_to(external)
        with self.assertRaisesRegex(ValueError, "regular private input"):
            evaluate_agent_reference(
                dst,
                self.rules_path,
                self._next_output(),
                expected_reference_sha256=digest(dst / "agent-reference.json"),
                expected_rules_sha256=self.rules_sha256,
            )

    def test_invalid_rules_non_utf8_and_nonfinite_json_fail_closed(self) -> None:
        base_rule = {
            "literal": "sweating",
            "assertion": "present",
            "time": "current",
            "subject": "patient",
        }
        bad_payloads: list[object] = [
            {"schema": "wrong", "target": "sweating", "rules": [base_rule]},
            {"schema": "v01-literal-rules-v1", "target": "wrong", "rules": [base_rule]},
            {"schema": "v01-literal-rules-v1", "target": "sweating", "rules": []},
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [base_rule, base_rule],
            },
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [{**base_rule, "literal": "  "}],
            },
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [{**base_rule, "assertion": "invalid"}],
            },
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [{**base_rule, "time": "future"}],
            },
            {
                "schema": "v01-literal-rules-v1",
                "target": "sweating",
                "rules": [{**base_rule, "subject": "animal"}],
            },
        ]
        for idx, payload in enumerate(bad_payloads):
            path = self.root / f"bad-rules-{idx}.json"
            sha = write_json(path, payload)
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                evaluate_agent_reference(
                    self.received_dir,
                    path,
                    self._next_output(),
                    expected_reference_sha256=self.reference_sha256,
                    expected_rules_sha256=sha,
                )
        dup_path = self.root / "dup-rules.json"
        dup_path.write_text(
            '{"schema":"v01-literal-rules-v1","schema":"v01-literal-rules-v1","target":"sweating","rules":[]}\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            evaluate_agent_reference(
                self.received_dir,
                dup_path,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=digest(dup_path),
            )
        # Non-standard JSON constant (NaN / Infinity) rejected at decode
        nan_path = self.root / "nan-rules.json"
        nan_path.write_text('{"schema": NaN}\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-finite JSON"):
            evaluate_agent_reference(
                self.received_dir,
                nan_path,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=digest(nan_path),
            )
        # Non-UTF8 input fails cleanly in API and CLI
        bad_utf8 = self.root / "bad-utf8.json"
        bad_utf8.write_bytes(b"\xff\xfe\xfd")
        bad_utf8_sha = digest(bad_utf8)
        with self.assertRaises(UnicodeDecodeError):
            evaluate_agent_reference(
                self.received_dir,
                bad_utf8,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=bad_utf8_sha,
            )
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(
                [
                    "--received-dir",
                    str(self.received_dir),
                    "--reference-sha256",
                    self.reference_sha256,
                    "--rules",
                    str(bad_utf8),
                    "--rules-sha256",
                    bad_utf8_sha,
                    "--output-dir",
                    str(self._next_output()),
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "failed")

    def test_private_output_and_symlink_guards(self) -> None:
        other_repo = self.root / "other-git-repo"
        other_repo.mkdir()
        (other_repo / ".git").write_text("gitdir: fake\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            evaluate_agent_reference(
                self.received_dir,
                self.rules_path,
                other_repo / "out",
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=self.rules_sha256,
            )
        linked_parent = self.root / "linked-parent"
        linked_parent.symlink_to(self.received_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "without linked parents"):
            evaluate_agent_reference(
                self.received_dir,
                self.rules_path,
                linked_parent / "out",
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=self.rules_sha256,
            )
        linked_dir = self.root / "linked-received"
        linked_dir.symlink_to(self.received_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "regular private directory"):
            evaluate_agent_reference(
                linked_dir,
                self.rules_path,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=self.rules_sha256,
            )
        existing = self._next_output()
        existing.mkdir()
        with self.assertRaises(FileExistsError):
            evaluate_agent_reference(
                self.received_dir,
                self.rules_path,
                existing,
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=self.rules_sha256,
            )

    def test_cli_returns_aggregate_receipt_and_generic_failure(self) -> None:
        out_dir = self._next_output()
        args = [
            "--received-dir",
            str(self.received_dir),
            "--reference-sha256",
            self.reference_sha256,
            "--rules",
            str(self.rules_path),
            "--rules-sha256",
            self.rules_sha256,
            "--output-dir",
            str(out_dir),
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(args), 0)
        parsed = json.loads(stdout.getvalue())
        self.assertEqual(parsed["status"], "private_agent_reference_evaluated")
        self.assertNotIn("PRIVATE", stdout.getvalue() + stderr.getvalue())
        self.assertNotIn(str(self.root), stdout.getvalue() + stderr.getvalue())

        # Re-running against existing output-dir fails with generic sanitized receipt
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(args), 1)
        failed = json.loads(stdout.getvalue())
        self.assertEqual(failed["status"], "failed")
        self.assertNotIn(str(self.root), stdout.getvalue() + stderr.getvalue())

    def test_p1_p2_p3_protocol_and_numeric_hardening(self) -> None:
        # P1: Dual-tampered source_coverage with leaking keys or broken conservation rejected
        dst, ref = self._clone_received("p1-coverage-leak")
        pkt = json.loads((dst / "private-index.json").read_text(encoding="utf-8"))
        bad_cov = {"PRIVATE_LEAK": "secret", "source_records": -1}
        pkt["source_coverage"] = bad_cov
        ref["source_coverage"] = bad_cov
        pkt_sha = write_json(dst / "private-index.json", pkt)
        updates: dict[str, object] = {"private-index.json": pkt}
        for fname in (
            "first-pass-a.json",
            "first-pass-b.json",
            "mapping.json",
            "adjudication.json",
        ):
            data = json.loads((dst / fname).read_text(encoding="utf-8"))
            data["packet_sha256"] = pkt_sha
            updates[fname] = data
        adj = updates["adjudication.json"]
        assert isinstance(adj, dict)
        pa_sha = write_json(dst / "first-pass-a.json", updates["first-pass-a.json"])
        pb_sha = write_json(dst / "first-pass-b.json", updates["first-pass-b.json"])
        m_sha = write_json(dst / "mapping.json", updates["mapping.json"])
        adj["first_pass_sha256"] = [pa_sha, pb_sha]
        adj["mapping_sha256"] = m_sha
        with self.assertRaisesRegex(ValueError, "unexpected object fields"):
            self._repin_and_run(dst, ref, updates)

        # P1b: Valid keys in source_coverage but broken count type / conservation
        for tag, patch_cov, regex in (
            ("cov-bool", {"source_records": True}, "invalid source denominator"),
            ("cov-conserve", {"selected_documents": 99}, "source denominator conservation failed"),
        ):
            dst, ref = self._clone_received(tag)
            pkt = json.loads((dst / "private-index.json").read_text(encoding="utf-8"))
            pkt["source_coverage"].update(patch_cov)
            ref["source_coverage"] = copy.deepcopy(pkt["source_coverage"])
            pkt_sha = write_json(dst / "private-index.json", pkt)
            updates = {"private-index.json": pkt}
            for fname in (
                "first-pass-a.json",
                "first-pass-b.json",
                "mapping.json",
                "adjudication.json",
            ):
                data = json.loads((dst / fname).read_text(encoding="utf-8"))
                data["packet_sha256"] = pkt_sha
                updates[fname] = data
            adj = updates["adjudication.json"]
            assert isinstance(adj, dict)
            pa_sha = write_json(dst / "first-pass-a.json", updates["first-pass-a.json"])
            pb_sha = write_json(dst / "first-pass-b.json", updates["first-pass-b.json"])
            m_sha = write_json(dst / "mapping.json", updates["mapping.json"])
            adj["first_pass_sha256"] = [pa_sha, pb_sha]
            adj["mapping_sha256"] = m_sha
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, updates)

        # P2: OverflowError (10**1000) in elapsed_seconds and unit-sum overflow (1e308+1e308)
        dst, ref = self._clone_received("huge-elapsed")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["reviewer"]["elapsed_seconds"] = 10**1000
        ref["reviewer_provenance"]["first_pass_a"] = copy.deepcopy(pa["reviewer"])  # type: ignore[index]
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            write_json(dst / "first-pass-a.json", pa),
            ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
        ]
        hashes = dict(ref["input_sha256"])  # type: ignore[arg-type]
        hashes["first_pass_a"] = digest(dst / "first-pass-a.json")
        hashes["adjudication"] = write_json(dst / "adjudication.json", adj)
        ref["input_sha256"] = hashes
        ref_sha = write_json(dst / "agent-reference.json", ref)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(
                [
                    "--received-dir",
                    str(dst),
                    "--reference-sha256",
                    ref_sha,
                    "--rules",
                    str(self.rules_path),
                    "--rules-sha256",
                    self.rules_sha256,
                    "--output-dir",
                    str(self._next_output()),
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "failed")

        dst, ref = self._clone_received("unit-sum-overflow")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        for row in pa["units"]:
            row["seconds"] = 1e308
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            write_json(dst / "first-pass-a.json", pa),
            ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
        ]
        with self.assertRaisesRegex(ValueError, "overflow"):
            self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        # P2: Missing reviewer key (no KeyError), blank model_revision/run_id, bad prompt_sha256
        for tag, mutate_rev, regex in (
            ("missing-session", lambda r: r.pop("session_id"), "unexpected object"),
            ("blank-modrev", lambda r: r.update(model_revision="   "), "nonblank text"),
            ("blank-runid", lambda r: r.update(run_id=""), "nonblank text"),
            ("bad-prompt-sha", lambda r: r.update(prompt_sha256="not-a-sha"), "invalid SHA-256"),
        ):
            dst, ref = self._clone_received(tag)
            pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
            mutate_rev(pa["reviewer"])
            ref["reviewer_provenance"]["first_pass_a"] = copy.deepcopy(pa["reviewer"])  # type: ignore[index]
            adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
            adj["first_pass_sha256"] = [
                write_json(dst / "first-pass-a.json", pa),
                ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
            ]
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        # P2: First-pass isolation=False, duplicate first-pass session/reviewer, unlocked mapping,
        # packet review_kind != agent, invalid packet source_field
        dst, ref = self._clone_received("unisolated-a")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["isolated_first_pass"] = False
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            write_json(dst / "first-pass-a.json", pa),
            ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
        ]
        with self.assertRaisesRegex(ValueError, "isolated first-pass"):
            self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        dst, ref = self._clone_received("same-fp-session")
        pb = json.loads((dst / "first-pass-b.json").read_text(encoding="utf-8"))
        pb["reviewer"]["session_id"] = " PRIVATE-SESSION-A "
        ref["reviewer_provenance"]["first_pass_b"] = copy.deepcopy(pb["reviewer"])  # type: ignore[index]
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            ref["input_sha256"]["first_pass_a"],  # type: ignore[index]
            write_json(dst / "first-pass-b.json", pb),
        ]
        with self.assertRaisesRegex(ValueError, "distinct reviewers and sessions"):
            self._repin_and_run(dst, ref, {"first-pass-b.json": pb, "adjudication.json": adj})

        dst, ref = self._clone_received("unlocked-map")
        mp = json.loads((dst / "mapping.json").read_text(encoding="utf-8"))
        mp["locked"] = False
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["mapping_sha256"] = write_json(dst / "mapping.json", mp)
        with self.assertRaisesRegex(ValueError, "must be locked"):
            self._repin_and_run(dst, ref, {"mapping.json": mp, "adjudication.json": adj})

        for tag, mutate_pkt, regex in (
            ("pkt-kind", lambda p: p.update(review_kind="human"), "packet review kind"),
            (
                "pkt-field",
                lambda p: p["documents"][0].update(source_field="SWEATING"),
                "invalid opaque document or source field",
            ),
        ):
            dst, ref = self._clone_received(tag)
            pkt = json.loads((dst / "private-index.json").read_text(encoding="utf-8"))
            mutate_pkt(pkt)
            pkt_sha = write_json(dst / "private-index.json", pkt)
            updates = {"private-index.json": pkt}
            for fname in (
                "first-pass-a.json",
                "first-pass-b.json",
                "mapping.json",
                "adjudication.json",
            ):
                data = json.loads((dst / fname).read_text(encoding="utf-8"))
                data["packet_sha256"] = pkt_sha
                updates[fname] = data
            adj = updates["adjudication.json"]
            assert isinstance(adj, dict)
            pa_sha = write_json(dst / "first-pass-a.json", updates["first-pass-a.json"])
            pb_sha = write_json(dst / "first-pass-b.json", updates["first-pass-b.json"])
            m_sha = write_json(dst / "mapping.json", updates["mapping.json"])
            adj["first_pass_sha256"] = [pa_sha, pb_sha]
            adj["mapping_sha256"] = m_sha
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, updates)

        # P2: Packet text diverges from reference text (re-digested benchmark_sha256)
        dst, ref = self._clone_received("text-diverge")
        ev1_p = self.by_key_field[("PRIVATE-src-ev1", "PATIENT_COMMENTS")]
        ref["documents"][ev1_p]["text"] = "Altered text diverging from packet."  # type: ignore[index]
        docs = {k: Document(**v) for k, v in ref["documents"].items()}  # type: ignore[union-attr]
        facts = {
            (row["document_id"], row["field"]): decode_response(json.dumps(row["evidence"]))
            for row in ref["reference"]  # type: ignore[union-attr]
        }
        ref["benchmark_sha256"] = benchmark_digest(docs, facts)
        with self.assertRaisesRegex(ValueError, "reference text disagrees"):
            self._repin_and_run(dst, ref, {})

        # P2: Duplicate development_labels & unresolved ambiguous development adjudication
        dst, ref = self._clone_received("dup-dev-label")
        ref["development_labels"].append(copy.deepcopy(ref["development_labels"][0]))  # type: ignore[union-attr]
        with self.assertRaisesRegex(ValueError, "duplicate development label"):
            self._repin_and_run(dst, ref, {})

        dst, ref = self._clone_received("ambig-dev-adj")
        dev_id = self.by_key_field[("PRIVATE-src-dev", "EVENT_COMMENTS")]
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        for row in adj["units"]:
            if row["document_id"] == dev_id:
                row["status"] = "ambiguous"
                row["evidence"] = None
        ref["development_labels"][0]["status"] = "ambiguous"  # type: ignore[index]
        ref["development_labels"][0]["evidence"] = None  # type: ignore[index]
        with self.assertRaisesRegex(ValueError, "development adjudication"):
            self._repin_and_run(dst, ref, {"adjudication.json": adj})

        # P2: Invalid first-pass evidence span against packet text
        dst, ref = self._clone_received("bad-fp-span")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["units"][0]["evidence"]["start"] = -1
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            write_json(dst / "first-pass-a.json", pa),
            ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
        ]
        with self.assertRaisesRegex(ValueError, "invalid unit evidence span"):
            self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        # P3: Negative zero (-0.0) normalized to 0.0
        dst, ref = self._clone_received("neg-zero")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["reviewer"]["elapsed_seconds"] = -0.0
        for row in pa["units"]:
            row["seconds"] = -0.0
        ref["reviewer_provenance"]["first_pass_a"] = copy.deepcopy(pa["reviewer"])  # type: ignore[index]
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["first_pass_sha256"] = [
            write_json(dst / "first-pass-a.json", pa),
            ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
        ]
        res = self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})
        self.assertEqual(
            str(res["agent_resources"]["roles"]["first_pass_a"]["elapsed_seconds"]), "0.0"
        )  # type: ignore[index]
        self.assertEqual(
            str(res["agent_resources"]["roles"]["first_pass_a"]["unit_seconds_total"]),
            "0.0",  # type: ignore[index]
        )

    def test_cross_file_inconsistencies_and_type_bounds_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid SHA-256"):
            evaluate_agent_reference(
                self.received_dir,
                self.rules_path,
                self._next_output(),
                expected_reference_sha256="not-a-sha",
                expected_rules_sha256=self.rules_sha256,
            )
        empty_rules = self.root / "empty-rules.json"
        empty_rules.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "size out of bounds"):
            evaluate_agent_reference(
                self.received_dir,
                empty_rules,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=digest(empty_rules),
            )
        linked_rules = self.root / "linked-rules.json"
        linked_rules.symlink_to(self.rules_path)
        with self.assertRaisesRegex(ValueError, "regular private input"):
            evaluate_agent_reference(
                self.received_dir,
                linked_rules,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=self.rules_sha256,
            )
        list_rules = self.root / "list-rules.json"
        list_sha = write_json(list_rules, ["not", "a", "dict"])
        with self.assertRaisesRegex(ValueError, "unexpected object"):
            evaluate_agent_reference(
                self.received_dir,
                list_rules,
                self._next_output(),
                expected_reference_sha256=self.reference_sha256,
                expected_rules_sha256=list_sha,
            )

        # Preserved schema, packet binding, adjudication binding, coverage, inventory, unit,
        # reviewer, structural, and mapping/adjudication disagreements.
        dst, ref = self._clone_received("bad-schema")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["schema"] = "v01-first-pass-v1"
        with self.assertRaisesRegex(ValueError, "schema mismatch"):
            self._repin_and_run(dst, ref, {"first-pass-a.json": pa})

        dst, ref = self._clone_received("bad-packet-bind")
        pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
        pa["packet_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "packet binding"):
            self._repin_and_run(dst, ref, {"first-pass-a.json": pa})

        dst, ref = self._clone_received("bad-adj-bind")
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        adj["mapping_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "adjudication hash bindings"):
            self._repin_and_run(dst, ref, {"adjudication.json": adj})

        dst, ref = self._clone_received("bad-coverage")
        ref["source_coverage"]["source_records"] = 999  # type: ignore[index]
        with self.assertRaisesRegex(ValueError, "source coverage"):
            self._repin_and_run(dst, ref, {})

        for tag, mutate_units, regex in (
            ("inv-mismatch", lambda u: u[:-1], "inventories disagree"),
            ("inv-empty", lambda _u: [], "nonempty unit inventory"),
            ("inv-dup", lambda u: [*u, copy.deepcopy(u[0])], "duplicate unit"),
        ):
            dst, ref = self._clone_received(tag)
            pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
            pa["units"] = mutate_units(pa["units"])
            adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
            adj["first_pass_sha256"] = [
                write_json(dst / "first-pass-a.json", pa),
                ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
            ]
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        for tag, patch_unit, regex in (
            ("bad-status", {"status": "pending", "evidence": None}, "invalid unit status"),
            ("bad-ev-pair", {"status": "no_nominated_fact"}, "status and evidence disagree"),
        ):
            dst, ref = self._clone_received(tag)
            pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
            pa["units"][0].update(patch_unit)
            adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
            adj["first_pass_sha256"] = [
                write_json(dst / "first-pass-a.json", pa),
                ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
            ]
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        for tag, reviewer_patch, regex in (
            ("bad-kind", {"kind": "human"}, "agent reviewer provenance"),
            ("bad-sec-bool", {"elapsed_seconds": True}, "valid elapsed seconds"),
            ("bad-sec-neg", {"elapsed_seconds": -0.5}, "valid elapsed seconds"),
        ):
            dst, ref = self._clone_received(tag)
            pa = json.loads((dst / "first-pass-a.json").read_text(encoding="utf-8"))
            pa["reviewer"].update(reviewer_patch)
            ref["reviewer_provenance"]["first_pass_a"] = copy.deepcopy(pa["reviewer"])  # type: ignore[index]
            adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
            adj["first_pass_sha256"] = [
                write_json(dst / "first-pass-a.json", pa),
                ref["input_sha256"]["first_pass_b"],  # type: ignore[index]
            ]
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {"first-pass-a.json": pa, "adjudication.json": adj})

        for tag, mutate_ref, regex in (
            ("nonbool-reuse", lambda r: r.update(adjudication_session_reused=0), "reuse flag"),
            ("empty-ref", lambda r: r.update(reference=[]), "nonempty evaluation reference"),
            ("nonlist-excl", lambda r: r.update(excluded_document_ids="bad"), "excluded document"),
            ("missing-excl", lambda r: r.update(excluded_document_ids=[]), "admitted and excluded"),
            ("nonlist-dev", lambda r: r.update(development_labels="bad"), "development labels"),
            (
                "missing-dev",
                lambda r: r.update(development_labels=[]),
                "development and evaluation",
            ),
        ):
            dst, ref = self._clone_received(tag)
            mutate_ref(ref)
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {})

        excl_id = self.by_key_field[("PRIVATE-src-excl", "EVENT_COMMENTS")]
        ev1_e = self.by_key_field[("PRIVATE-src-ev1", "EVENT_COMMENTS")]
        for tag, target_id, mapping_patch, regex in (
            ("excl-map-disagree", excl_id, {"status": "admitted"}, "nonblank text required"),
            ("adm-map-disagree", ev1_e, {"status": "excluded"}, "mapping admission"),
            ("bad-basis", ev1_e, {"group_basis": "unknown"}, "unsupported grouping basis"),
            (
                "bad-group",
                ev1_e,
                {"group_id": "PRIVATE-wrong"},
                "known related documents cross groups",
            ),
        ):
            dst, ref = self._clone_received(tag)
            mapping = json.loads((dst / "mapping.json").read_text(encoding="utf-8"))
            for row in mapping["units"]:
                if row["document_id"] == target_id:
                    row.update(mapping_patch)
            adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
            adj["mapping_sha256"] = write_json(dst / "mapping.json", mapping)
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, regex):
                self._repin_and_run(dst, ref, {"mapping.json": mapping, "adjudication.json": adj})

        dst, ref = self._clone_received("adj-ev-mismatch")
        adj = json.loads((dst / "adjudication.json").read_text(encoding="utf-8"))
        for row in adj["units"]:
            if row["document_id"] == ev1_e:
                row["status"] = "no_nominated_fact"
                row["evidence"] = None
        with self.assertRaisesRegex(ValueError, "adjudication evidence disagrees"):
            self._repin_and_run(dst, ref, {"adjudication.json": adj})

    def test_re_pinned_related_documents_cannot_cross_development_evaluation(self) -> None:
        dst, ref = self._clone_received("related-cross-partition")
        mapping = json.loads((dst / "mapping.json").read_text())
        adjudication = json.loads((dst / "adjudication.json").read_text())
        target = self.by_key_field[("PRIVATE-src-ev1", "PATIENT_COMMENTS")]
        for row in mapping["units"]:
            if row["document_id"] == target:
                row["group_id"] = "PRIVATE-split-group"
                row["partition"] = "development"
        ref["documents"][target]["group"] = "PRIVATE-split-group"
        ref["documents"][target]["partition"] = "development"
        ref["reference"] = [row for row in ref["reference"] if row["document_id"] != target]
        ref["development_labels"].append(
            next(
                copy.deepcopy(row) for row in adjudication["units"] if row["document_id"] == target
            )
        )
        ref["benchmark_sha256"] = benchmark_digest(
            {key: Document(**value) for key, value in ref["documents"].items()},
            {
                (row["document_id"], row["field"]): decode_response(json.dumps(row["evidence"]))
                for row in ref["reference"]
            },
        )
        adjudication["mapping_sha256"] = write_json(dst / "mapping.json", mapping)
        with self.assertRaisesRegex(ValueError, "known related documents cross groups"):
            self._repin_and_run(
                dst, ref, {"mapping.json": mapping, "adjudication.json": adjudication}
            )
        self.assertFalse((self.root / f"eval-out-{self.eval_counter}").exists())


if __name__ == "__main__":
    unittest.main()
