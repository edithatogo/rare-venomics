"""Invented exchanges qualify receiving, never an empirical scientific result."""

import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import test_kabuki_enrichment_diagnostics as diagnostic_fixture
from test_kabuki_enrichment_inputs import invented_fixture, tsv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kabuki_empirical_enrichment as empirical

REPOSITORY = Path(__file__).resolve().parents[2]


def file_pin(path):
    content = path.read_bytes()
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")


class EmpiricalReceiving(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.private = self.root / "data/silver/inputs"
        self.output = self.root / "data/silver/enrichment"
        self.reference = self.root / "reactome.tsv"
        self.reference.write_bytes(b"invented public reference\n")
        self.payload, self.input_contract, _ = invented_fixture()
        self.diagnostic_rows = diagnostic_fixture.invented_rows()
        for name in (
            *empirical.inputs.SOURCE_FILES,
            empirical.PROTOCOL,
            empirical.NATIVE,
            empirical.RUST,
            "scripts/kabuki_empirical_enrichment.py",
            "scripts/kabuki_enrichment_diagnostics.py",
            "scripts/performance_profile.py",
            "tools/sesame-rs/Cargo.lock",
            ".github/workflows/kabuki-private-inputs.yml",
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"invented source: {name}\n", encoding="utf-8")
        (self.root / empirical.inputs.PROTOCOL_FILE).write_bytes(b"invented protocol\n")
        write_json(self.root / empirical.inputs.CONTRACT_FILE, self.input_contract)
        self.contract = json.loads((REPOSITORY / empirical.CONTRACT).read_text())
        self.contract["families"] = copy.deepcopy(self.input_contract["families"])
        self.contract["reactome"] = file_pin(self.reference)
        self.inventory = []
        self.installed_paths = []
        for package, version in self.contract["packages"].items():
            relative = [("description", "DESCRIPTION")]
            if package == "IlluminaHumanMethylation450kanno.ilmn12.hg19":
                relative += [
                    ("annotation_data", f"data/{name}")
                    for name in ("datalist", "Rdata.rdb", "Rdata.rds", "Rdata.rdx")
                ]
            if package in ("GO.db", "org.Hs.eg.db"):
                name = "GO.sqlite" if package == "GO.db" else "org.Hs.eg.sqlite"
                relative.append(("annotation_database", f"extdata/{name}"))
            for role, name in relative:
                path = self.root / "offline-native" / package / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"invented {package} {version} {name}\n", encoding="utf-8")
                pin = file_pin(path)
                self.installed_paths.append(path)
                self.inventory.append(
                    {
                        "package": package,
                        "version": version,
                        "role": role,
                        "relative_path": name,
                        "size_bytes": str(pin["bytes"]),
                        "sha256": pin["sha256"],
                    }
                )
        self.function_bytes = {
            f"native-function-{name}.R": f"invented original {name}\n".encode()
            for name in (
                "getMappedEntrezIDs",
                "getFlatAnnotation",
                "estimatePWF",
                "tricubeMovingAverage",
                "gometh",
                "gsameth",
                "pWNCHypergeo",
                "dWNCHypergeo",
            )
        }
        self.function_pins = {
            name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, raw in self.function_bytes.items()
        }
        self.companion = {
            "later_source_closure": {"received_metadata": [self.inventory_record()]},
            "original_byte_linkage": {
                "required_original_members": [
                    {
                        "path": f"reference-qualification/meth-enrichment/{name}",
                        "original_size_bytes": pin["bytes"],
                        "original_sha256": pin["sha256"],
                        "byte_identical": True,
                    }
                    for name, pin in self.function_pins.items()
                ]
            },
        }
        self.save_companion()
        for key, path in (
            ("inputs", empirical.inputs.CONTRACT_FILE),
            ("protocol", empirical.PROTOCOL),
        ):
            self.contract[key] = {"path": path, "sha256": file_pin(self.root / path)["sha256"]}
        write_json(self.root / empirical.CONTRACT, self.contract)
        self.identity = {
            "source_revision": "a" * 40,
            "source_tree": "b" * 40,
            "run_id": "123",
            "run_attempt": "1",
            "contract_sha256": file_pin(self.root / empirical.CONTRACT)["sha256"],
        }
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "GITHUB_ACTIONS": "true",
                    "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
                    "GITHUB_REPOSITORY_ID": "1467227964",
                    "GITHUB_REF": "refs/heads/main",
                    "GITHUB_EVENT_NAME": "workflow_dispatch",
                    "GITHUB_WORKFLOW_REF": (
                        "edithatogo/rare-venomics/.github/workflows/"
                        "kabuki-private-inputs.yml@refs/heads/main"
                    ),
                    "RUNNER_ENVIRONMENT": "github-hosted",
                    "RUNNER_OS": "Linux",
                    "RUNNER_ARCH": "X64",
                    "GITHUB_SHA": "a" * 40,
                    "GITHUB_WORKFLOW_SHA": "a" * 40,
                    "GITHUB_RUN_ID": "123",
                    "GITHUB_RUN_ATTEMPT": "1",
                    "KABUKI_CPG_ARCHIVE_URL": "https://private.example.invalid/invented.zip",
                    "KABUKI_EMPIRICAL_ENRICHMENT_ENABLED": "true",
                },
                clear=True,
            )
        )
        self.enterContext(patch.object(empirical, "ROOT", self.root))
        self.enterContext(
            patch.object(empirical.inputs, "source_identity", side_effect=self.source)
        )
        self.git = self.enterContext(patch.object(empirical.inputs, "git_value", return_value=""))
        self.enterContext(
            patch.object(empirical.inputs.acquisition, "download", side_effect=self.deliver_archive)
        )
        self.input_receipt = empirical.inputs.run(self.root, self.private)
        self.assertEqual(self.input_receipt["status"], "received")
        self.rscript = self.root / "offline-native/Rscript"
        self.rscript.write_bytes(b"invented executable; never executed\n")
        self.binary = self.root / "tools/sesame-rs/target/release/examples/qualify_enrichment"
        self.processes = []
        self.process_outcomes = {}
        self.after_process = None
        self.enterContext(patch.object(empirical.shutil, "which", side_effect=self.which))
        self.child = self.enterContext(
            patch.object(empirical.subprocess, "Popen", side_effect=self.fake_process)
        )
        self.kill = self.enterContext(patch.object(empirical.os, "killpg"))
        self.handlers = {signal.SIGINT: signal.SIG_DFL, signal.SIGTERM: signal.SIG_IGN}
        self.original_handlers = self.handlers.copy()
        self.signals = self.enterContext(
            patch.object(empirical.signal, "signal", side_effect=self.set_handler)
        )

    def inventory_record(self):
        raw = tsv(
            empirical.INVENTORY_COLUMNS,
            [[row[key] for key in empirical.INVENTORY_COLUMNS] for row in self.inventory],
        )
        return {
            "path": "reference-qualification/meth-enrichment/native-installed-inputs.tsv",
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "raw_utf8": raw.decode("utf-8"),
            "received": True,
        }

    def save_companion(self):
        path = self.root / empirical.COMPANION
        write_json(path, self.companion)
        self.contract["reference_companion"] = {
            "path": empirical.COMPANION,
            "sha256": file_pin(path)["sha256"],
        }
        write_json(self.root / empirical.CONTRACT, self.contract)

    def source(self, root):
        self.assertEqual(root, self.root)
        return {
            "source_revision": "a" * 40,
            "source_tree": "b" * 40,
            "files": {
                name: file_pin(root / name)["sha256"] for name in empirical.inputs.SOURCE_FILES
            },
        }

    def deliver_archive(self, source, target, batch):
        self.assertEqual(source.url, os.environ["KABUKI_CPG_ARCHIVE_URL"])
        self.assertEqual(batch.adapter, "private-kabuki")
        target.write_bytes(self.payload)

    def which(self, name):
        return str(self.rscript) if name == "Rscript" else "/invented/cargo"

    def set_handler(self, signum, handler):
        previous = self.handlers[signum]
        self.handlers[signum] = handler
        return previous

    def summary(self, family):
        return {
            "schema": "kabuki-enrichment-comparison-summary-v1",
            "input_family": family,
            "native_mapping_pwf_family_receiver": "passed",
            "qualified_fixture": f"Kabuki_{family}",
            "maximum_absolute_error": 1e-16,
            "diagnostic_native_tail_parity": True,
            "standalone_native_replacement_qualified": False,
            "scientific_admission": False,
            "tested_sets": 7,
            "empty_sets_retained": 2,
            "numeric_comparisons": 100,
            "diagnostic_errors": 0,
            "native_tail_mismatches": 0,
            "precise_tail_mismatches": 0,
            "diagnostic_bh_mismatches": 0,
            "diagnostic_decision_changes": 0,
            "diagnostic_terms": 7,
            "native_exact_zero_fallbacks": 0,
            "native_urn_cases": 0,
            "native_urn_mismatches": 0,
            "native_urn_errors": 0,
        }

    def exchange(self, folder, family):
        folder.mkdir(parents=True, mode=0o700)
        (folder / "native-installed-inputs.tsv").write_text(
            self.inventory_record()["raw_utf8"], encoding="utf-8"
        )
        for name, raw in self.function_bytes.items():
            (folder / name).write_bytes(raw)
        metadata = {
            "schema": "kabuki-enrichment-exchange-v1",
            "input_family": family,
            "platform": "450K",
            "build": "hg19",
            "annotation_release": "IlluminaHumanMethylation450kanno.ilmn12.hg19@0.6.1",
            "reactome_sha256": file_pin(self.reference)["sha256"],
            "reference_origin": "current_pinned_native",
            "original_source_qualified": "not_applicable",
            "native_family_received": "true",
            "scientific_admission": "false",
            "container_digest": "not_asserted",
            "runtime_R": "4.5.2",
            "runtime_platform": "x86_64-pc-linux-gnu",
            "tested_probes": self.contract["families"][family]["tested"],
            "selected_probes": self.contract["families"][family]["selected"],
            "universe_sha256": file_pin(self.private / f"{family}-universe.tsv")["sha256"],
            "foreground_sha256": file_pin(self.private / f"{family}-foreground.tsv")["sha256"],
            "generator_sha256": file_pin(self.root / empirical.NATIVE)["sha256"],
        }
        (folder / "metadata.tsv").write_bytes(
            diagnostic_fixture.encode_tsv(["key", "value"], metadata.items())
        )
        indices, intermediates = [], []
        for collection, rows in self.diagnostic_rows[family].items():
            for row in rows:
                set_id, p, q = row["set_id"], row["p"], row["q"]
                if p is None:
                    disposition = "no_gene_in_tested_universe"
                    indices.append([collection, set_id, 3, 0, disposition])
                    intermediates.append(
                        [collection, set_id, disposition, 0, "NA", "NA", 1, *(["NA"] * 7)]
                    )
                else:
                    indices.append([collection, set_id, 3, 2, "tested"])
                    intermediates.append(
                        [collection, set_id, "tested", 2, 1, 1, 1, 0.2, 0.1, 2, p, p, q, q]
                    )
        (folder / "set-index.tsv").write_bytes(
            diagnostic_fixture.encode_tsv(diagnostic_fixture.INDEX, indices)
        )
        (folder / "set-intermediates.tsv").write_bytes(
            diagnostic_fixture.encode_tsv(diagnostic_fixture.INTERMEDIATES, intermediates)
        )
        (folder / "sha256sums.txt").write_text(
            "".join(
                f"{file_pin(folder / name)['sha256']}  {name}\n"
                for name in diagnostic_fixture.FILES[:3]
            ),
            encoding="utf-8",
        )

    def rust_exchange(self, folder, family):
        tails, recurrence = [], []
        for collection, rows in self.diagnostic_rows[family].items():
            for row in rows:
                if row["p"] is None:
                    continue
                tails.append(
                    [
                        collection,
                        row["set_id"],
                        row["p"],
                        row["p"],
                        row["rust_p"],
                        row["p"],
                        "false",
                        "computed",
                    ]
                )
                recurrence.append([collection, row["set_id"], row["rust_q"], "computed"])
        (folder / "rust-tail-diagnostics.tsv").write_bytes(
            diagnostic_fixture.encode_tsv(diagnostic_fixture.TAILS, tails)
        )
        (folder / "rust-recurrence-family.tsv").write_bytes(
            diagnostic_fixture.encode_tsv(diagnostic_fixture.RECURRENCE, recurrence)
        )
        write_json(folder / "summary.json", self.summary(family))

    def fake_process(self, command, **kwargs):
        self.assertEqual(kwargs["cwd"], self.root)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertIs(kwargs["start_new_session"], True)
        self.assertNotIn("shell", kwargs)
        if command[0] == "cargo":
            event = ("build", None)
        elif "-e" in command:
            event = ("preflight", None)
        elif command[0] == str(self.rscript):
            event = ("native", command[4])
        else:
            self.assertEqual(command[0], str(self.binary))
            event = ("rust", command[2])
        process = MagicMock()
        process.pid = 700_000 + len(self.processes)
        process.returncode = None
        observation = {"event": event, "command": command, "process": process, "waits": []}
        self.processes.append(observation)

        def wait(timeout):
            observation["waits"].append(timeout)
            if len(observation["waits"]) > 1:
                if process.returncode is None:
                    process.returncode = -signal.SIGTERM
                return process.returncode
            kwargs["stdout"].write("invented private stdout\n")
            kwargs["stderr"].write("invented private stderr\n")
            outcome = self.process_outcomes.get(event, 0)
            if isinstance(outcome, BaseException):
                raise outcome
            if outcome:
                process.returncode = outcome
                return outcome
            if event[0] == "preflight":
                with Path(command[-3]).open(encoding="utf-8", newline="") as handle:
                    self.assertEqual(list(csv.DictReader(handle, delimiter="\t")), self.inventory)
                Path(command[-2]).write_text(
                    "".join(f"{path}\n" for path in self.installed_paths), encoding="utf-8"
                )
                for name, raw in self.function_bytes.items():
                    (Path(command[-1]) / name).write_bytes(raw)
            elif event[0] == "build":
                self.assertIn("+1.95.0", command)
                self.assertIn("--offline", command)
                self.assertIn("--locked", command)
                self.binary.parent.mkdir(parents=True, exist_ok=True)
                self.binary.write_bytes(b"invented Rust executable; never executed\n")
            elif event[0] == "native":
                self.exchange(Path(command[-1]), event[1])
            else:
                self.rust_exchange(Path(command[-1]), event[1])
            if self.after_process is not None:
                self.after_process(event, command)
            process.returncode = 0
            return 0

        process.wait.side_effect = wait
        return process

    def run_attempt(self, name="enrichment"):
        return empirical.run(
            self.root, self.private, self.reference, self.root / "data/silver" / name
        )

    def assert_failure(self, receipt, stage):
        empirical.validate_public_receipt(receipt)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure_stage"], stage)
        self.assertFalse(any(receipt[key] for key in empirical.DECISIONS))

    def complete_receipt(self):
        receipt = empirical.failure_receipt("guard", self.identity)
        receipt.update(status="completed", failure_stage=None)
        receipt["families"] = {
            family: {
                "status": "completed",
                "failure_stage": None,
                "native_receiver_match": True,
                "diagnostic_tail_parity": False,
                "tested_sets": 7,
                "empty_sets_retained": 2,
                "numeric_comparisons": 100,
                "diagnostic_errors": 1,
                "native_tail_mismatches": 2,
                "precise_tail_mismatches": 1,
                "diagnostic_bh_mismatches": 2,
                "diagnostic_decision_changes": 0,
            }
            for family in empirical.inputs.FAMILIES
        }
        return receipt

    def test_public_receipt_never_promotes_or_discloses_rows(self):
        receipt = self.complete_receipt()
        empirical.validate_public_receipt(receipt)
        for key in ("scientific_admission", "replacement", "production_adoption", "publication"):
            changed = copy.deepcopy(receipt)
            changed[key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        for key, value in (
            ("private_path", "restricted"),
            ("genes", ["invented"]),
            ("stdout", "restricted"),
        ):
            changed = copy.deepcopy(receipt)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        for value in (True, -1, 1.5, "3"):
            changed = copy.deepcopy(receipt)
            changed["families"]["primary"]["tested_sets"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)

    def test_complete_families_and_explicit_failure_required(self):
        receipt = self.complete_receipt()
        for change in (
            lambda x: x["families"].pop("sensitivity"),
            lambda x: x.update(source_revision=None),
            lambda x: x.update(failure_stage="reference"),
            lambda x: x["families"]["primary"].update(native_receiver_match=False),
            lambda x: x["families"]["primary"].update(diagnostic_tail_parity="false"),
        ):
            changed = copy.deepcopy(receipt)
            change(changed)
            with self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        failed = empirical.failure_receipt("inputs", self.identity)
        empirical.validate_public_receipt(failed)
        failed["failure_stage"] = "private exception text"
        with self.assertRaises(ValueError):
            empirical.validate_public_receipt(failed)

    def test_guard_precedes_private_reads_and_child_processes(self):
        with (
            patch.object(empirical.inputs, "execution_guard", side_effect=ValueError),
            patch.object(empirical, "load_contract") as read,
            patch.object(empirical, "run_private") as child,
        ):
            result = empirical.run(self.root, self.private, self.reference, self.output)
        self.assertEqual(result["failure_stage"], "guard")
        read.assert_not_called()
        child.assert_not_called()
        with (
            patch.dict(os.environ, {"KABUKI_EMPIRICAL_ENRICHMENT_ENABLED": "false"}),
            patch.object(empirical.inputs, "execution_guard", return_value={}),
            patch.object(empirical, "load_contract") as read,
        ):
            result = empirical.run(self.root, self.private, self.reference, self.output)
        self.assertEqual(result["failure_stage"], "guard")
        read.assert_not_called()

    def test_cli_failure_does_not_echo_private_arguments(self):
        with (
            contextlib.redirect_stdout(io.StringIO()) as output,
            contextlib.redirect_stderr(io.StringIO()) as error,
        ):
            status = empirical.main(["--unknown", "invented-private-location"])
        self.assertEqual(status, 1)
        self.assertNotIn("invented-private", output.getvalue() + error.getvalue())
        empirical.validate_public_receipt(json.loads(output.getvalue()))

    def test_public_schema_rejects_invalid_states_and_false_parity(self):
        for mutation in (
            lambda r: r.update(schema="foreign"),
            lambda r: r.update(status="approved"),
            lambda r: r.update(run_id="0"),
            lambda r: r.update(run_attempt=1),
            lambda r: r.update(source_tree="A" * 40),
            lambda r: r.update(contract_sha256="x" * 64),
            lambda r: r.update(families=[]),
            lambda r: r["families"].update(primary=[]),
            lambda r: r["families"]["primary"].update(extra="private text"),
            lambda r: r["families"]["primary"].update(status="approved"),
            lambda r: r["families"]["primary"].update(tested_sets=0),
            lambda r: r["families"]["primary"].update(numeric_comparisons=0),
            lambda r: r["families"]["primary"].update(diagnostic_tail_parity=True),
            lambda r: r["families"]["primary"].update(diagnostic_errors=1_000_000_001),
        ):
            receipt = self.complete_receipt()
            mutation(receipt)
            with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                empirical.validate_public_receipt(receipt)
        for invalid in (None, [], "private text"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                empirical.validate_public_receipt(invalid)
        with self.assertRaises(ValueError):
            empirical.failure_receipt("private exception text")

    def test_partial_family_failure_is_retained_without_success_credit(self):
        receipt = self.complete_receipt()
        receipt.update(status="failed", failure_stage="assessment")
        receipt["families"]["primary"] = empirical.failed_family("native")
        empirical.validate_public_receipt(receipt)
        changed = copy.deepcopy(receipt)
        changed["families"]["primary"]["numeric_comparisons"] = 1
        with self.assertRaises(ValueError):
            empirical.validate_public_receipt(changed)
        receipt.update(status="completed", failure_stage=None)
        with self.assertRaises(ValueError):
            empirical.validate_public_receipt(receipt)

    def test_counter_accepts_only_bounded_canonical_integer_text(self):
        for text, expected in (("0", 0), ("9", 9), ("1000000000", 1_000_000_000)):
            self.assertEqual(empirical.counter(text), expected)
        for text in (
            True,
            1,
            "-1",
            "+1",
            "01",
            "1.0",
            "1e3",
            "1\n",
            "1000000001",
            "10000000000",
            "",
            None,
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                empirical.counter(text)

    def test_contract_requires_current_pins_and_unchanged_scientific_policy(self):
        self.assertEqual(empirical.load_contract(self.root), self.contract)
        for mutation in (
            lambda c: c.update(extra=True),
            lambda c: c.update(schema="foreign"),
            lambda c: c["inputs"].update(sha256="a" * 64),
            lambda c: c["protocol"].update(path="unreviewed.md"),
            lambda c: c["reference_companion"].update(sha256="a" * 64),
            lambda c: c["families"]["primary"].update(tested=3),
            lambda c: c.update(collections=["GO"]),
            lambda c: c["tolerance"].update(absolute=1e-6),
            lambda c: c["tolerance"].update(bh_inclusive=False),
            lambda c: c["native_options"].update(**{"fract.counts": False}),
            lambda c: c["diagnostic_recurrence"].update(max_draws=2000),
            lambda c: c["r_runtime"].update(minimum="4.4.0"),
            lambda c: c["decisions"].update(replacement=True),
            lambda c: c["reactome"].update(bytes=0),
        ):
            changed = copy.deepcopy(self.contract)
            mutation(changed)
            write_json(self.root / empirical.CONTRACT, changed)
            with self.subTest(contract=changed), self.assertRaises(ValueError):
                empirical.load_contract(self.root)
        write_json(self.root / empirical.CONTRACT, self.contract)
        (self.root / empirical.PROTOCOL).write_bytes(b"changed prospective protocol\n")
        with self.assertRaises(ValueError):
            empirical.load_contract(self.root)

    def test_real_public_reference_pins_remain_resolvable(self):
        contract = empirical.load_contract(REPOSITORY)
        inventory, functions = empirical.reference_inventory(REPOSITORY, contract)
        self.assertEqual(len(inventory), 13)
        self.assertEqual(len(functions), 8)
        self.assertEqual({r["package"]: r["version"] for r in inventory}, contract["packages"])
        self.assertTrue(all(pin["bytes"] > 0 for pin in functions.values()))

    def test_reference_inventory_requires_complete_received_identity(self):
        self.assertEqual(
            empirical.reference_inventory(self.root, self.contract),
            (self.inventory, self.function_pins),
        )
        original = copy.deepcopy(self.companion)
        for mutation in (
            lambda c: c["later_source_closure"]["received_metadata"].clear(),
            lambda c: c["later_source_closure"]["received_metadata"].append(
                copy.deepcopy(c["later_source_closure"]["received_metadata"][0])
            ),
            lambda c: c["later_source_closure"]["received_metadata"][0].update(size_bytes=1),
            lambda c: c["later_source_closure"]["received_metadata"][0].update(sha256="a" * 64),
            lambda c: c["original_byte_linkage"]["required_original_members"].pop(),
            lambda c: c["original_byte_linkage"]["required_original_members"][0].update(
                byte_identical=False
            ),
        ):
            self.companion = copy.deepcopy(original)
            mutation(self.companion)
            self.save_companion()
            with self.subTest(companion=self.companion), self.assertRaises(ValueError):
                empirical.reference_inventory(self.root, self.contract)
        for mutate in (lambda rows: rows.pop(), lambda rows: rows[0].update(version="0.0.0")):
            old_inventory = copy.deepcopy(self.inventory)
            mutate(self.inventory)
            self.companion = copy.deepcopy(original)
            self.companion["later_source_closure"]["received_metadata"] = [self.inventory_record()]
            self.save_companion()
            with self.assertRaises(ValueError):
                empirical.reference_inventory(self.root, self.contract)
            self.inventory = old_inventory
        self.companion = original
        self.save_companion()
        path = self.root / empirical.COMPANION
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            empirical.reference_inventory(self.root, self.contract)

    def test_reference_exchange_keeps_inventory_order_and_exact_function_bytes(self):
        folder = self.root / "exchange"
        self.exchange(folder, "primary")
        empirical.verify_reference_exchange(folder, self.inventory, self.function_pins)
        table = folder / "native-installed-inputs.tsv"
        original = table.read_bytes()
        for raw in (
            tsv(
                empirical.INVENTORY_COLUMNS,
                [
                    [row[key] for key in empirical.INVENTORY_COLUMNS]
                    for row in reversed(self.inventory)
                ],
            ),
            b"x" * 65537,
        ):
            table.write_bytes(raw)
            with self.assertRaises(ValueError):
                empirical.verify_reference_exchange(folder, self.inventory, self.function_pins)
        table.write_bytes(original)
        name, content = next(iter(self.function_bytes.items()))
        (folder / name).write_bytes(content + b"changed")
        with self.assertRaises(ValueError):
            empirical.verify_reference_exchange(folder, self.inventory, self.function_pins)
        (folder / name).unlink()
        target = self.root / "same-function.R"
        target.write_bytes(content)
        (folder / name).symlink_to(target)
        with self.assertRaises(ValueError):
            empirical.verify_reference_exchange(folder, self.inventory, self.function_pins)

    def test_private_output_refuses_reuse_outside_paths_and_aliases(self):
        self.assertEqual(empirical.make_private_output(self.root, self.output), self.output)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o700)
        with self.assertRaises(FileExistsError):
            empirical.make_private_output(self.root, self.output)
        for path in (self.root / "public", self.root / "data/silver"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                empirical.make_private_output(self.root, path)
        alias = self.root / "data/silver/alias"
        alias.symlink_to(self.private, target_is_directory=True)
        with self.assertRaises(ValueError):
            empirical.make_private_output(self.root, alias / "new")

    def test_source_identity_binds_new_consumer_files_and_clean_tree(self):
        source = empirical.source_identity(self.root)
        self.assertEqual(
            source["empirical_files"][empirical.NATIVE],
            file_pin(self.root / empirical.NATIVE)["sha256"],
        )
        self.assertEqual(len(source["empirical_files"]), 10)
        for name in (
            empirical.RUST,
            "scripts/performance_profile.py",
            "scripts/kabuki_enrichment_diagnostics.py",
        ):
            path = self.root / name
            original = path.read_bytes()
            self.assertEqual(source["empirical_files"][name], file_pin(path)["sha256"])
            path.write_bytes(b"changed candidate source\n")
            with self.subTest(source=name):
                self.assertNotEqual(empirical.source_identity(self.root), source)
            path.write_bytes(original)
        self.git.return_value = " M scripts/kabuki_empirical_enrichment.py"
        with self.assertRaises(ValueError):
            empirical.source_identity(self.root)

    def test_same_run_receipt_links_all_original_bytes_and_projection_hashes(self):
        observed = empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        self.assertEqual(
            observed,
            {
                "receipt": file_pin(self.private / "receipt.json"),
                "outputs": self.input_receipt["outputs"],
            },
        )
        path = self.private / "receipt.json"
        original = path.read_bytes()
        private = json.loads(original)
        changes = [
            lambda r: r.update(extra="private text"),
            lambda r: r.update(member_pins={}),
            lambda r: r.update(source_sha256={}),
            lambda r: r["public"].update(contract_sha256="f" * 64),
            lambda r: r["public"].update(archive_sha256="f" * 64),
            lambda r: r["public"]["families"]["primary"].update(tested=4),
        ]
        for key, value in (
            ("source_revision", "d" * 40),
            ("source_tree", "d" * 40),
            ("run_id", "124"),
            ("run_attempt", "2"),
        ):
            changed = copy.deepcopy(private)
            changed["public"][key] = value
            write_json(path, changed)
            with self.subTest(identity=key), self.assertRaises(ValueError):
                empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        for key in ("accepted_source_revision", "protocol_sha256", "n1_sha256", "admission_sha256"):
            changed = copy.deepcopy(private)
            changed[key] = "f" * (40 if key == "accepted_source_revision" else 64)
            write_json(path, changed)
            with self.subTest(provenance=key), self.assertRaises(ValueError):
                empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        for mutation in changes:
            changed = copy.deepcopy(private)
            mutation(changed)
            write_json(path, changed)
            with self.assertRaises(ValueError):
                empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        changed = copy.deepcopy(private)
        changed["public"] = empirical.inputs.failure_receipt("download")
        write_json(path, changed)
        with self.assertRaises(ValueError):
            empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        path.write_bytes(original)

    def test_input_and_source_drift_are_detected_from_disk(self):
        paths = [
            self.private / "accepted.zip",
            self.private / "members/native-receipt.tsv",
            self.root / "scripts/cohort_inference.py",
            *(self.private / name for name in empirical.inputs.OUTPUT_NAMES),
        ]
        for path in paths:
            original = path.read_bytes()
            path.write_bytes(original + b"changed")
            with self.subTest(path=path), self.assertRaises(ValueError):
                empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
            path.write_bytes(original)

    def test_summary_assessment_has_no_free_text_or_adoption_route(self):
        folder = self.root / "summary"
        folder.mkdir()
        for family in empirical.inputs.FAMILIES:
            write_json(folder / "summary.json", self.summary(family))
            result = empirical.assess_summary(folder, family)
            self.assertEqual(result["status"], "completed")
            self.assertTrue(result["native_receiver_match"])
            self.assertTrue(result["diagnostic_tail_parity"])
        for mutation in (
            lambda s: s.update(extra="private output"),
            lambda s: s.update(schema="foreign"),
            lambda s: s.update(input_family="sensitivity"),
            lambda s: s.update(qualified_fixture="synthetic"),
            lambda s: s.update(native_mapping_pwf_family_receiver="failed"),
            lambda s: s.update(standalone_native_replacement_qualified=True),
            lambda s: s.update(scientific_admission=True),
            lambda s: s.update(maximum_absolute_error=float("nan")),
            lambda s: s.update(maximum_absolute_error=-1),
            lambda s: s.update(maximum_absolute_error=True),
            lambda s: s.update(native_urn_cases=True),
            lambda s: s.update(tested_sets=1_000_000_001),
            lambda s: s.update(diagnostic_terms=10),
            lambda s: s.update(diagnostic_native_tail_parity="true"),
        ):
            summary = self.summary("primary")
            mutation(summary)
            write_json(folder / "summary.json", summary)
            with self.subTest(summary=summary), self.assertRaises(ValueError):
                empirical.assess_summary(folder, "primary")

    def test_complete_invented_attempt_uses_real_receiving_and_keeps_logs_private(self):
        previous = os.umask(0)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as public:
                result = self.run_attempt()
            self.assertEqual(os.umask(0), 0)
        finally:
            os.umask(previous)
        empirical.validate_public_receipt(result)
        self.assertEqual(result["status"], "completed")
        self.assertEqual({key: result[key] for key in empirical.IDENTITY_KEYS}, self.identity)
        self.assertFalse(any(result[key] for key in empirical.DECISIONS))
        self.assertEqual(public.getvalue(), "")
        self.assertEqual(
            [p["event"] for p in self.processes],
            [
                ("preflight", None),
                ("build", None),
                ("native", "primary"),
                ("rust", "primary"),
                ("native", "sensitivity"),
                ("rust", "sensitivity"),
            ],
        )
        self.assertEqual([p["waits"][0] for p in self.processes], [180, 600, 540, 180, 540, 180])
        self.assertEqual(self.handlers, self.original_handlers)
        private = json.loads((self.output / "receipt.json").read_text())
        self.assertEqual(private["public"], result)
        self.assertEqual(set(private), {"public", "input_receiving", "source", "diagnostics"})
        self.assertNotIn("diagnostics", result)
        self.assertEqual(
            private["input_receiving"]["receipt"], file_pin(self.private / "receipt.json")
        )
        diagnostic_path = self.output / "diagnostics.json"
        self.assertEqual(private["diagnostics"], file_pin(diagnostic_path))
        diagnostics = json.loads(diagnostic_path.read_text())
        self.assertEqual(diagnostics["schema"], "kabuki-enrichment-diagnostics-v1")
        self.assertEqual(diagnostics["identity"], self.identity)
        self.assertTrue(all(diagnostics[key] is False for key in empirical.DECISIONS))
        for family in empirical.inputs.FAMILIES:
            exchange = self.output / family / "exchange"
            self.assertEqual(
                diagnostics["sources"][family],
                {
                    **self.contract["families"][family],
                    "generator_sha256": file_pin(self.root / empirical.NATIVE)["sha256"],
                    "universe_sha256": file_pin(self.private / f"{family}-universe.tsv")["sha256"],
                    "foreground_sha256": file_pin(self.private / f"{family}-foreground.tsv")[
                        "sha256"
                    ],
                    "files": {name: file_pin(exchange / name) for name in diagnostic_fixture.FILES},
                },
            )
            self.assertEqual(set(diagnostics["families"][family]), {"GO", "Reactome"})
            for collection, count in (("GO", 4), ("Reactome", 3)):
                observed = diagnostics["families"][family][collection]
                self.assertEqual(observed["tested_sets"], count)
                self.assertEqual(observed["untested_sets"], 1)
                self.assertEqual(observed["native_received_vs_rust_recurrence"]["p"]["rho"], 1.0)
        for path in (self.output, *self.output.rglob("*")):
            expected = 0o700 if path.is_dir() else 0o600
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), expected, str(path))
        for family in empirical.inputs.FAMILIES:
            self.assertIn("invented private", (self.output / family / "native.stderr").read_text())
            execution = json.loads((self.output / family / "native-execution.json").read_text())
            self.assertEqual(execution["status"], "succeeded")
            self.assertEqual(execution["exit_code"], 0)
            self.assertEqual(execution["timeout_seconds"], 540)
            self.assertGreaterEqual(execution["elapsed_seconds"], 0)

    def test_named_hosted_actions_guard_rejects_other_routes_before_reads(self):
        for key, value in (
            ("GITHUB_ACTIONS", "false"),
            ("GITHUB_REPOSITORY", "someone/else"),
            ("GITHUB_REPOSITORY_ID", "1"),
            ("GITHUB_REF", "refs/heads/candidate"),
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_WORKFLOW_REF", "edithatogo/rare-venomics/other.yml@refs/heads/main"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("RUNNER_OS", "Windows"),
            ("RUNNER_ARCH", "ARM64"),
            ("GITHUB_SHA", "unbound"),
            ("GITHUB_WORKFLOW_SHA", "f" * 40),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", "1.0"),
        ):
            with (
                self.subTest(key=key),
                patch.dict(os.environ, {key: value}),
                patch.object(empirical, "source_identity") as source,
            ):
                result = self.run_attempt()
                self.assert_failure(result, "guard")
                source.assert_not_called()
        self.child.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_source_contract_output_and_reference_failures_precede_native_work(self):
        self.git.return_value = " M scripts/changed.py"
        self.assert_failure(self.run_attempt("dirty-source"), "source")
        self.git.return_value = ""
        contract_path = self.root / empirical.CONTRACT
        original = contract_path.read_bytes()
        contract_path.write_bytes(b"not JSON")
        self.assert_failure(self.run_attempt("invalid-contract"), "contract")
        contract_path.write_bytes(original)
        self.output.mkdir(mode=0o700)
        self.assert_failure(self.run_attempt(), "output")
        self.assert_failure(
            empirical.run(self.root, self.private, self.reference, self.private / "nested-output"),
            "output",
        )
        original = self.reference.read_bytes()
        self.reference.write_bytes(b"changed public reference")
        self.assert_failure(self.run_attempt("changed-reference"), "reference")
        self.reference.write_bytes(original)
        self.child.assert_not_called()

    def test_runtime_unavailability_stops_before_reading_private_receipt(self):
        (self.private / "receipt.json").write_bytes(b"unreadable private receipt")
        for missing in ("Rscript", "cargo"):
            with (
                self.subTest(missing=missing),
                patch.object(
                    empirical.shutil,
                    "which",
                    side_effect=lambda name, absent=missing: (
                        None if name == absent else str(self.rscript)
                    ),
                ),
                patch.object(empirical, "verify_inputs") as read,
            ):
                self.assert_failure(self.run_attempt(f"no-{missing}"), "runtime")
                read.assert_not_called()
        self.child.assert_not_called()

    def test_runtime_preflight_rejects_wrong_paths_counts_and_source_bytes(self):
        def relative_path(event, command):
            if event[0] == "preflight":
                Path(command[-2]).write_text("relative\n" * len(self.inventory), encoding="utf-8")

        def missing_path(event, command):
            if event[0] == "preflight":
                Path(command[-2]).write_text("", encoding="utf-8")

        def oversized_paths(event, command):
            if event[0] == "preflight":
                Path(command[-2]).write_bytes(b"x" * 65537)

        def changed_function(event, command):
            if event[0] == "preflight":
                (Path(command[-1]) / next(iter(self.function_bytes))).write_bytes(b"changed")

        def absent_binary(event, _command):
            if event[0] == "build":
                self.binary.unlink()

        def linked_binary(event, _command):
            if event[0] == "build":
                self.binary.unlink()
                self.binary.symlink_to(self.rscript)

        for index, mutation in enumerate(
            (
                relative_path,
                missing_path,
                oversized_paths,
                changed_function,
                absent_binary,
                linked_binary,
            )
        ):
            self.after_process = mutation
            with self.subTest(mutation=mutation.__name__):
                self.assert_failure(self.run_attempt(f"runtime-{index}"), "runtime")
        self.after_process = None
        self.binary.unlink()
        path = self.installed_paths[0]
        path.write_bytes(path.read_bytes() + b"changed installed input")
        self.assert_failure(self.run_attempt("changed-installation"), "runtime")

    def test_invalid_input_receipt_is_rejected_after_offline_runtime_check(self):
        receipt = self.private / "receipt.json"
        receipt.write_bytes(b"invalid private receipt")
        self.assert_failure(self.run_attempt(), "inputs")
        self.assertEqual(
            [p["event"] for p in self.processes], [("preflight", None), ("build", None)]
        )
        self.assertFalse((self.output / "primary").exists())

    def test_failed_or_timed_out_family_retains_other_family_without_diagnostics(self):
        for index, (event, failure) in enumerate(
            (
                (("native", "primary"), 7),
                (("native", "primary"), subprocess.TimeoutExpired("invented native", 540)),
                (("rust", "primary"), 9),
                (("native", "sensitivity"), 7),
                (("rust", "sensitivity"), 9),
            )
        ):
            self.process_outcomes = {event: failure}
            start = len(self.processes)
            result = self.run_attempt(f"family-failure-{index}")
            self.assert_failure(result, "assessment")
            other = "sensitivity" if event[1] == "primary" else "primary"
            self.assertEqual(result["families"][event[1]], empirical.failed_family(event[0]))
            self.assertEqual(result["families"][other]["status"], "completed")
            self.assertIn(("rust", other), [p["event"] for p in self.processes[start:]])
            self.assertEqual(self.handlers, self.original_handlers)
            attempt = self.root / f"data/silver/family-failure-{index}"
            self.assertFalse((attempt / "diagnostics.json").exists())
            self.assertIsNone(json.loads((attempt / "receipt.json").read_text())["diagnostics"])
            execution = json.loads((attempt / event[1] / f"{event[0]}-execution.json").read_text())
            expected = "timed_out" if isinstance(failure, subprocess.TimeoutExpired) else "failed"
            self.assertEqual(execution["status"], expected)

    def test_malformed_diagnostic_exchange_fails_assessment_without_public_text(self):
        forbidden = "invented forbidden diagnostic detail"

        def corrupt_probability(event, command):
            if event == ("rust", "primary"):
                path = Path(command[-1]) / "rust-tail-diagnostics.tsv"
                rows = [line.split("\t") for line in path.read_text().splitlines()]
                rows[1][diagnostic_fixture.TAILS.index("recurrence_p")] = forbidden
                path.write_bytes(tsv(rows[0], rows[1:]))

        self.after_process = corrupt_probability
        with (
            contextlib.redirect_stdout(io.StringIO()) as stdout,
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            code = empirical.main(
                [
                    "--inputs",
                    str(self.private),
                    "--reactome",
                    str(self.reference),
                    "--out",
                    str(self.output),
                ]
            )
        self.assertEqual(code, 1)
        self.assert_failure(json.loads(stdout.getvalue()), "assessment")
        self.assertNotIn(forbidden, stdout.getvalue())
        self.assertNotIn("GO:0000001", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn(("rust", "sensitivity"), [p["event"] for p in self.processes])
        self.assertFalse((self.output / "diagnostics.json").exists())
        failure_path = self.output / "diagnostics-failure.json"
        failure = json.loads(failure_path.read_text())
        self.assertEqual(failure["stage"], "assessment")
        self.assertEqual(failure["error_type"], "ValueError")
        self.assertLessEqual(len(failure["error"]), 16384)
        self.assertEqual(stat.S_IMODE(failure_path.stat().st_mode), 0o600)

    def test_native_identity_and_post_candidate_exchange_are_both_checked(self):
        def changed_metadata(event, command):
            if event == ("native", "primary"):
                path = Path(command[-1]) / "metadata.tsv"
                original = file_pin(self.private / "primary-foreground.tsv")["sha256"]
                path.write_text(path.read_text().replace(original, "0" * 64), encoding="utf-8")

        def changed_after_candidate(event, command):
            if event == ("rust", "primary"):
                (Path(command[-1]) / next(iter(self.function_bytes))).write_bytes(b"changed")

        def invalid_assessment(event, command):
            if event == ("rust", "primary"):
                write_json(Path(command[-1]) / "summary.json", {"private": "cannot export"})

        for index, (mutation, stage) in enumerate(
            (
                (changed_metadata, "identity"),
                (changed_after_candidate, "assessment"),
                (invalid_assessment, "assessment"),
            )
        ):
            self.after_process = mutation
            result = self.run_attempt(f"identity-{index}")
            self.assert_failure(result, "assessment")
            self.assertEqual(result["families"]["primary"], empirical.failed_family(stage))
            self.assertEqual(result["families"]["sensitivity"]["status"], "completed")

    def test_each_family_refuses_existing_attempt_directory(self):
        self.output.mkdir(mode=0o700)
        (self.output / "primary").mkdir(mode=0o700)
        received = empirical.verify_inputs(self.root, self.private, self.identity, self.contract)
        result = empirical.run_family(
            self.root,
            self.private,
            self.reference,
            self.output,
            "primary",
            str(self.rscript),
            self.binary,
            self.inventory,
            self.function_pins,
            received,
        )
        self.assertEqual(result, empirical.failed_family("output"))
        self.child.assert_not_called()

    def test_recheck_catches_receipt_source_projection_and_reference_changes(self):
        for index, path in enumerate(
            (
                self.private / "receipt.json",
                self.root / empirical.NATIVE,
                self.root / "scripts/performance_profile.py",
                self.root / "scripts/kabuki_enrichment_diagnostics.py",
                self.private / "primary-universe.tsv",
                self.reference,
            )
        ):
            original = path.read_bytes()

            def change_after_both(event, _command, target=path, prior=original):
                if event == ("rust", "sensitivity"):
                    target.write_bytes(prior + b" ")

            self.after_process = change_after_both
            with self.subTest(path=path):
                result = self.run_attempt(f"recheck-{index}")
                self.assert_failure(result, "recheck")
                self.assertEqual(result["families"], {})
                self.assertFalse((self.root / f"data/silver/recheck-{index}/receipt.json").exists())
                self.assertFalse(
                    (self.root / f"data/silver/recheck-{index}/diagnostics.json").exists()
                )
            path.write_bytes(original)

    def test_final_receipt_and_attempt_reuse_cannot_overwrite_prior_bytes(self):
        def reserve_receipt(event, _command):
            if event == ("rust", "sensitivity"):
                (self.output / "receipt.json").write_bytes(b"prior receipt must remain\n")

        self.after_process = reserve_receipt
        self.assert_failure(self.run_attempt(), "receipt")
        self.assertEqual(
            (self.output / "receipt.json").read_bytes(), b"prior receipt must remain\n"
        )
        count = len(self.processes)
        self.assert_failure(self.run_attempt(), "output")
        self.assertEqual(len(self.processes), count)

    def test_interruption_propagates_instead_of_starting_another_family(self):
        self.process_outcomes[("native", "primary")] = KeyboardInterrupt()
        previous = os.umask(0)
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.run_attempt()
            self.assertEqual(os.umask(0), 0)
        finally:
            os.umask(previous)
        self.assertEqual(self.handlers, self.original_handlers)
        self.assertNotIn(("native", "sensitivity"), [p["event"] for p in self.processes])
        execution = json.loads((self.output / "primary/native-execution.json").read_text())
        self.assertEqual(execution["status"], "interrupted")
        self.assertEqual(execution["exit_code"], -signal.SIGTERM)

    def test_cli_exports_only_valid_aggregate_for_actual_orchestration_outcome(self):
        for name, receipt in (
            ("completed", self.complete_receipt()),
            ("failed", empirical.failure_receipt("runtime", self.identity)),
            ("malformed", {"private": "invented forbidden output"}),
        ):
            with (
                patch.object(empirical, "run", return_value=receipt) as run,
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                code = empirical.main(
                    [
                        "--inputs",
                        str(self.private),
                        "--reactome",
                        str(self.reference),
                        "--out",
                        str(self.output),
                    ]
                )
            public = json.loads(output.getvalue())
            empirical.validate_public_receipt(public)
            self.assertEqual(code, 0 if name == "completed" else 1)
            run.assert_called_once_with(self.root, self.private, self.reference, self.output)
            self.assertNotIn("invented forbidden", output.getvalue())


class CommandResourceControls(unittest.TestCase):
    def usage(self, user, system, reads, writes, rss=9000):
        return SimpleNamespace(
            ru_utime=user,
            ru_stime=system,
            ru_inblock=reads,
            ru_oublock=writes,
            ru_maxrss=rss,
        )

    def execute(self, folder, *, code=0, samples=None, timeout=False):
        child = MagicMock(pid=700001, returncode=None)
        original = subprocess.TimeoutExpired(["invented"], 1)
        waits = 0
        reads = 0
        values = iter(samples)

        def waited(timeout):
            nonlocal waits
            waits += 1
            if waits == 1 and original_timeout:
                raise original
            child.returncode = -signal.SIGTERM if original_timeout else code
            return child.returncode

        def sampled(who):
            nonlocal reads
            self.assertEqual(who, resource.RUSAGE_CHILDREN)
            reads += 1
            if reads > 1:
                self.assertIsNotNone(child.returncode)
            value = next(values)
            if isinstance(value, BaseException):
                raise value
            return value

        original_timeout = timeout
        child.wait.side_effect = waited
        with (
            patch.object(empirical.subprocess, "Popen", return_value=child),
            patch.object(empirical.os, "killpg"),
            patch("resource.getrusage", side_effect=sampled),
        ):
            if timeout:
                with self.assertRaises(subprocess.TimeoutExpired) as caught:
                    empirical.run_private(["invented"], folder, "command", 1)
                self.assertIs(caught.exception, original)
            elif code:
                with self.assertRaises(ValueError):
                    empirical.run_private(["invented"], folder, "command", 1)
            else:
                empirical.run_private(["invented"], folder, "command", 1)
        return json.loads((folder / "command-execution.json").read_text())

    def test_serial_counters_preserve_success_failure_timeout_and_lifetime_peak(self):
        for code, timeout, status in (
            (0, False, "succeeded"),
            (7, False, "failed"),
            (0, True, "timed_out"),
        ):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temporary:
                receipt = self.execute(
                    Path(temporary),
                    code=code,
                    timeout=timeout,
                    samples=[self.usage(12.0, 2.0, 10, 20), self.usage(13.5, 2.25, 12, 23)],
                )
                self.assertEqual(receipt["status"], status)
                self.assertIsNone(receipt["resource_unavailable_reason"])
                observed = receipt["resource_observation"]
                self.assertEqual(observed["user_cpu_seconds"], 1.5)
                self.assertEqual(observed["system_cpu_seconds"], 0.25)
                self.assertEqual(observed["filesystem_input_operations"], 2)
                self.assertEqual(observed["filesystem_output_operations"], 3)
                self.assertEqual(observed["children_lifetime_max_rss_kib_linux"], 9000)
                self.assertFalse(observed["performance_acceptance"])

    def test_unavailable_accounting_preserves_original_process_outcome(self):
        for samples in (
            [OSError("invented accounting failure"), self.usage(1.0, 1.0, 1, 1)],
            [self.usage(2.0, 1.0, 1, 1), self.usage(1.0, 1.0, 1, 1)],
            [self.usage(1.0, 1.0, 1, 1), OSError("invented late accounting failure")],
        ):
            for code, timeout in ((0, False), (7, False), (0, True)):
                with self.subTest(code=code), tempfile.TemporaryDirectory() as temporary:
                    receipt = self.execute(
                        Path(temporary), code=code, samples=samples, timeout=timeout
                    )
                    status = "timed_out" if timeout else "succeeded" if code == 0 else "failed"
                    self.assertEqual(receipt["status"], status)
                    self.assertIsNone(receipt["resource_observation"])
                    self.assertEqual(receipt["resource_unavailable_reason"], "unavailable")


if __name__ == "__main__":
    unittest.main()
