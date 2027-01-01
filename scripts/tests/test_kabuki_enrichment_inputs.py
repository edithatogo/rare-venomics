"""Invented ZIP and TSV inputs qualify projection, never scientific admission."""

import contextlib
import copy
import hashlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kabuki_enrichment_inputs as receiving

REAL_SOURCE_IDENTITY = receiving.source_identity


def tsv(header, rows):
    return ("\t".join(header) + "\n" + "".join("\t".join(row) + "\n" for row in rows)).encode()


def sha(content):
    return hashlib.sha256(content).hexdigest()


def invented_fixture(
    table_changes=None, native_changes=None, freeze_changes=None, extras=(), renames=None
):
    ids = ["cg00000002", "cg00000001", "cg00000003"]
    members = {
        "discovery/audit.tsv": tsv(
            receiving.AUDIT_COLUMNS,
            [
                [
                    identifier,
                    "TRUE",
                    "6" if index < 2 else "5",
                    "6",
                    "2",
                    "10" if index < 2 else "9",
                    "TRUE" if index < 2 else "FALSE",
                    "TRUE",
                ]
                for index, identifier in enumerate(ids)
            ],
        ),
        **{
            f"discovery/{family}.tsv": tsv(
                receiving.inference.FIT_COLUMNS,
                [
                    [
                        identifier,
                        "1",
                        "0.2",
                        "0.3",
                        "10" if index < 2 else "9",
                        "12",
                        "0.01" if index == 0 else "0.1",
                        ("0.02" if family == "primary" else "0.03") if index == 0 else "0.1",
                        "0",
                        "2",
                    ]
                    for index, identifier in enumerate(ids[:count])
                ],
            )
            for family, count in (("primary", 2), ("sensitivity", 3))
        },
        **{
            f"discovery-{family}-selected.tsv": tsv(["probe", "selected"], [[ids[0], "TRUE"]])
            for family in receiving.FAMILIES
        },
    }
    members.update(table_changes or {})
    native = {
        "contract_id": receiving.inference.CONTRACT,
        "status": "completed",
        "role": "discovery",
        "manifest_sha256": "a" * 64,
        "admission_sha256": "b" * 64,
        "n1_sha256": "c" * 64,
        "candidate_sha256": "d" * 64,
        "R_version": "4.5.2",
        "limma_version": "3.66.0",
        "disease_effects_fitted": "true",
        "primary_features": "2",
        "sensitivity_features": "3",
        **{
            f"{name}_sha256": sha(members[f"discovery/{name}"])
            for name in ("primary.tsv", "sensitivity.tsv", "audit.tsv")
        },
        "session-info.txt_sha256": "e" * 64,
        "resources.tsv_sha256": "f" * 64,
    }
    native.update(native_changes or {})
    members["discovery/receipt.tsv"] = tsv(["key", "value"], native.items())
    frozen = {
        "contract_id": receiving.inference.CONTRACT,
        "n1_sha256": "c" * 64,
        "discovery_receipt_sha256": sha(members["discovery/receipt.tsv"]),
        **{
            f"{family}_{field}": value
            for family in receiving.FAMILIES
            for field, value in (
                ("path", f"/never-follow/invented-{family}.tsv"),
                ("sha256", sha(members[f"discovery-{family}-selected.tsv"])),
            )
        },
    }
    frozen.update(freeze_changes or {})
    members["discovery-selection.tsv"] = tsv(["key", "value"], frozen.items())
    entries = [
        ((renames or {}).get(suffix, f"invented/{suffix}"), value)
        for suffix, value in members.items()
    ] + list(extras)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in entries:
            archive.writestr(name, value)
    payload = buffer.getvalue()
    contract = {
        "schema": "kabuki-enrichment-inputs-v1",
        "accepted_source_revision": "1" * 40,
        "protocol_sha256": sha(b"invented protocol\n"),
        "n1_sha256": "c" * 64,
        "admission_sha256": "b" * 64,
        "archive": {
            "bytes": len(payload),
            "sha256": sha(payload),
            "members": len(entries),
            "uncompressed_bytes": sum(len(value) for _, value in entries),
        },
        "members": {
            suffix: {"bytes": len(value), "sha256": sha(value)} for suffix, value in members.items()
        },
        "families": {
            "primary": {"tested": 2, "selected": 1},
            "sensitivity": {"tested": 3, "selected": 1},
        },
        "audit_rows": 3,
    }
    return payload, contract, members


class PrivateInputReceiving(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.out = self.root / "data/silver/attempt"
        self.secret = "https://private.example.invalid/archive?token=invented-secret"
        # Synthetic guard inputs only; the test makes no private network request.
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_REPOSITORY_ID": "1467227964",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_WORKFLOW_REF": (
                "edithatogo/rare-venomics/.github/workflows/kabuki-private-inputs.yml@refs/heads/main"
            ),
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
            "GITHUB_SHA": "a" * 40,
            "GITHUB_WORKFLOW_SHA": "a" * 40,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
            "KABUKI_CPG_ARCHIVE_URL": self.secret,
        }
        self.enterContext(patch.dict(os.environ, self.environment, clear=True))
        self.source_mock = self.enterContext(
            patch.object(receiving, "source_identity", side_effect=self.source)
        )
        self.download = self.enterContext(
            patch.object(receiving.acquisition, "download", side_effect=self.deliver)
        )
        protocol = self.root / receiving.PROTOCOL_FILE
        protocol.parent.mkdir(parents=True)
        protocol.write_bytes(b"invented protocol\n")
        self.install()

    def install(self, **kwargs):
        self.payload, self.contract, self.members = invented_fixture(**kwargs)
        self.save_contract()

    def save_contract(self):
        path = self.root / receiving.CONTRACT_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.contract), encoding="utf-8")

    def source(self, root):
        self.assertEqual(root, self.root)
        return {
            "source_revision": "a" * 40,
            "source_tree": "b" * 40,
            "files": {
                name: receiving.qc.digest(self.root / name)
                for name in (receiving.CONTRACT_FILE, receiving.PROTOCOL_FILE)
            },
        }

    def deliver(self, source, target, batch):
        self.assertEqual(source.url, self.secret)
        self.assertEqual(source.expected_bytes, len(self.payload))
        self.assertEqual(batch.adapter, "private-kabuki")
        self.assertEqual(batch.limits["retries"], 0)
        self.assertEqual(batch.limits["max_object_bytes"], len(self.payload))
        self.assertEqual(batch.limits["timeout_seconds"], receiving.TRANSFER_SECONDS)
        target.write_bytes(self.payload)
        return self.secret

    def run_attempt(self, suffix="attempt"):
        return receiving.run(self.root, self.root / f"data/silver/{suffix}")

    def assert_failure(self, receipt, stage):
        receiving.validate_public_receipt(receipt)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure_stage"], stage)
        self.assertFalse(receipt["input_projection_validated"])
        self.assertFalse(receipt["inputs_reverified"])
        self.assertEqual(receipt["outputs"], {})
        self.assertEqual(receipt["families"], {})

    def test_exact_ordered_projection_and_private_modes(self):
        previous = os.umask(0)
        try:
            receipt = self.run_attempt()
        finally:
            os.umask(previous)
        receiving.validate_public_receipt(receipt)
        self.assertEqual(receipt["status"], "received")
        self.assertEqual(receipt["scope"], "primary_model_discovery")
        self.assertEqual(receipt["families"], self.contract["families"])
        self.assertEqual(receipt["members_verified"], 7)
        self.assertEqual(
            (self.out / "primary-universe.tsv").read_text(),
            "probe\ncg00000002\ncg00000001\n",
        )
        self.assertEqual(
            (self.out / "sensitivity-universe.tsv").read_text(),
            "probe\ncg00000002\ncg00000001\ncg00000003\n",
        )
        self.assertEqual(
            (self.out / "primary-foreground.tsv").read_text(),
            "probe\tselected\ncg00000002\tTRUE\n",
        )
        self.assertEqual(
            (self.out / "eligibility.tsv").read_bytes(), self.members["discovery/audit.tsv"]
        )
        for suffix, name in receiving.MEMBERS.items():
            self.assertEqual((self.out / "members" / name).read_bytes(), self.members[suffix])
        for path in (self.out, *self.out.rglob("*")):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)
        private = json.loads((self.out / "receipt.json").read_text())
        self.assertEqual(private["public"], receipt)
        self.assertEqual(private["member_pins"], self.contract["members"])
        for name, expected in receipt["outputs"].items():
            self.assertEqual(receiving.file_pin(self.out / name), expected)
        self.assertTrue(
            all(
                receipt[key] is False
                for key in (
                    "scientific_admission",
                    "replacement",
                    "publication",
                )
            )
        )

    def test_complete_audit_and_frozen_selection_boundary_and_order(self):
        audit = (
            self.members["discovery/audit.tsv"] + b"cg00000004\tTRUE\t0\t0\t0\t0\tFALSE\tFALSE\n"
        )
        tables = {"discovery/audit.tsv": audit}
        selected = [["cg00000002", "TRUE"], ["cg00000001", "TRUE"]]
        for family in receiving.FAMILIES:
            rows = [
                line.split("\t")
                for line in self.members[f"discovery/{family}.tsv"].decode().splitlines()[1:]
            ]
            rows[1][6] = "0.05" if family == "primary" else "0.0333333333333333"
            rows[1][7] = "0.05"
            tables[f"discovery/{family}.tsv"] = tsv(receiving.inference.FIT_COLUMNS, rows)
            tables[f"discovery-{family}-selected.tsv"] = tsv(["probe", "selected"], selected)
        for reordered in (False, True):
            with self.subTest(reordered=reordered):
                if reordered:
                    tables["discovery-primary-selected.tsv"] = tsv(
                        ["probe", "selected"], reversed(selected)
                    )
                self.install(table_changes=tables)
                self.contract["audit_rows"] = 4
                for counts in self.contract["families"].values():
                    counts["selected"] = 2
                self.save_contract()
                name = "reordered" if reordered else "held-zero-valid"
                receipt = self.run_attempt(name)
                if reordered:
                    self.assert_failure(receipt, "projection")
                    continue
                receiving.validate_public_receipt(receipt)
                self.assertEqual(receipt["status"], "received")
                output = self.root / "data/silver" / name
                self.assertEqual((output / "eligibility.tsv").read_bytes(), audit)
                for family in receiving.FAMILIES:
                    self.assertEqual(
                        (output / f"{family}-foreground.tsv").read_bytes(),
                        tsv(["probe", "selected"], selected),
                    )
                    self.assertEqual(receipt["families"][family], self.contract["families"][family])
                    self.assertNotIn("cg00000004", (output / f"{family}-universe.tsv").read_text())

    def test_source_identity_success_binds_every_file(self):
        for name in receiving.SOURCE_FILES:
            path = self.root / name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"invented source; never executed\n")
        responses = ["a" * 40, "b" * 40, "", "data/silver/kabuki-input-projection"]
        with patch.object(receiving, "git_value", side_effect=responses) as git:
            identity = REAL_SOURCE_IDENTITY(self.root)
        self.assertEqual(identity["source_revision"], "a" * 40)
        self.assertEqual(identity["source_tree"], "b" * 40)
        self.assertEqual(
            identity["files"],
            {name: receiving.qc.digest(self.root / name) for name in receiving.SOURCE_FILES},
        )
        self.assertEqual(git.call_count, 4)
        self.assertEqual(
            git.call_args_list[2].args[1:],
            (
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                "scripts",
                receiving.CONTRACT_FILE,
                receiving.PROTOCOL_FILE,
            ),
        )
        self.assertEqual(
            git.call_args_list[3].args[1:],
            ("check-ignore", "--", "data/silver/kabuki-input-projection"),
        )

    def test_owner_designated_hosted_route_receives_and_self_hosted_stops_before_reads(self):
        with (
            self.subTest(route="github-hosted"),
            patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "github-hosted"}),
        ):
            receipt = self.run_attempt("owner-hosted")
            receiving.validate_public_receipt(receipt)
            self.assertEqual(receipt["status"], "received")
            self.assertEqual(receipt["source_revision"], self.environment["GITHUB_SHA"])
            self.assertEqual(receipt["run_id"], self.environment["GITHUB_RUN_ID"])
            self.assertEqual(receipt["families"], self.contract["families"])
            self.assertEqual(
                (self.root / "data/silver/owner-hosted/primary-universe.tsv").read_bytes(),
                b"probe\ncg00000002\ncg00000001\n",
            )
            self.download.assert_called_once()

        self.download.reset_mock()
        self.source_mock.reset_mock()
        with (
            self.subTest(route="self-hosted"),
            patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "self-hosted"}),
            patch.object(receiving, "archive_url", wraps=receiving.archive_url) as secret_read,
        ):
            self.assert_failure(self.run_attempt("wrong-host"), "guard")
            secret_read.assert_not_called()
            self.source_mock.assert_not_called()
            self.download.assert_not_called()
            self.assertFalse((self.root / "data/silver/wrong-host").exists())

    def test_wrong_route_is_rejected_before_secret_or_network(self):
        cases = {
            "GITHUB_ACTIONS": "false",
            "GITHUB_REPOSITORY": "invented/fork",
            "GITHUB_REPOSITORY_ID": "1",
            "GITHUB_REF": "refs/pull/1/merge",
            "GITHUB_EVENT_NAME": "push",
            "RUNNER_ENVIRONMENT": "self-hosted",
            "RUNNER_OS": "Windows",
            "RUNNER_ARCH": "ARM64",
            "GITHUB_SHA": "unknown",
            "GITHUB_WORKFLOW_SHA": "b" * 40,
            "GITHUB_RUN_ID": "arbitrary-text",
        }
        wrong_workflows = (
            "edithatogo/rare-venomics/.github/workflows/other.yml@refs/heads/main",
            "edithatogo/rare-venomics/.github/workflows/kabuki-private-inputs.yml@refs/heads/candidate",
            "",
        )
        with patch.object(receiving, "archive_url") as secret_read:
            for key, value in list(cases.items()) + [
                ("GITHUB_WORKFLOW_REF", ref) for ref in wrong_workflows
            ]:
                with self.subTest(key=key, value=value), patch.dict(os.environ, {key: value}):
                    self.assert_failure(self.run_attempt(), "guard")
        secret_read.assert_not_called()
        self.download.assert_not_called()
        self.source_mock.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_source_revision_and_protocol_are_bound(self):
        with patch.object(receiving, "git_value", side_effect=["c" * 40, "b" * 40]):
            with self.assertRaises(ValueError):
                REAL_SOURCE_IDENTITY(self.root)
        self.contract["protocol_sha256"] = "0" * 64
        self.save_contract()
        self.assert_failure(self.run_attempt(), "contract")
        self.download.assert_not_called()

    def test_source_changes_at_recheck_remain_failure(self):
        source = self.source(self.root)
        changed = copy.deepcopy(source)
        changed["source_tree"] = "c" * 40
        self.source_mock.side_effect = [source, changed]
        self.assert_failure(self.run_attempt(), "recheck")
        self.assertTrue((self.out / "failure.json").is_file())
        self.assertFalse((self.out / "receipt.json").exists())

    def test_exact_outer_member_and_inventory_pins(self):
        for index, (field, stage) in enumerate(
            (
                ("outer_hash", "download"),
                ("outer_size", "download"),
                ("member_hash", "archive"),
                ("member_size", "archive"),
                ("member_count", "archive"),
                ("uncompressed_size", "archive"),
            )
        ):
            with self.subTest(field=field):
                self.install()
                if field == "outer_hash":
                    self.contract["archive"]["sha256"] = "0" * 64
                elif field == "outer_size":
                    self.contract["archive"]["bytes"] += 1
                elif field == "member_hash":
                    self.contract["members"]["discovery/primary.tsv"]["sha256"] = "0" * 64
                elif field == "member_size":
                    self.contract["members"]["discovery/primary.tsv"]["bytes"] -= 1
                elif field == "member_count":
                    self.contract["archive"]["members"] += 1
                else:
                    self.contract["archive"]["uncompressed_bytes"] += 1
                self.save_contract()
                with patch.object(
                    receiving.acquisition,
                    "download",
                    side_effect=lambda source, target, batch: target.write_bytes(self.payload),
                ):
                    self.assert_failure(self.run_attempt(f"pins-{index}"), stage)

    def test_ambiguous_suffix_and_nonregular_members_are_rejected(self):
        link = zipfile.ZipInfo("invented/link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o600) << 16
        for index, extras in enumerate(
            (
                [("second/discovery/primary.tsv", self.members["discovery/primary.tsv"])],
                [(link, b"private-path")],
            )
        ):
            with self.subTest(index=index):
                self.install(extras=extras)
                self.assert_failure(self.run_attempt(f"members-{index}"), "archive")

    def test_suffix_requires_a_segment_boundary_and_missing_member_fails(self):
        self.install(renames={"discovery/primary.tsv": "invented/not-discovery/primary.tsv"})
        self.assert_failure(self.run_attempt(), "archive")

    def test_schema_order_selection_and_audit_fail_closed(self):
        primary = self.members["discovery/primary.tsv"]
        lines = primary.splitlines(keepends=True)
        changes = [
            {"discovery/primary.tsv": primary.replace(b"id\t", b"probe\t", 1)},
            {"discovery/primary.tsv": lines[0] + lines[2] + lines[1]},
            {"discovery/primary.tsv": lines[0] + lines[1] + lines[1]},
            {"discovery/primary.tsv": primary.replace(b"\t0.02\t", b"\t0.5\t", 1)},
            {"discovery/primary.tsv": primary.replace(b"\t0.02\t", b"\tnan\t", 1)},
            {"discovery-primary-selected.tsv": b"probe\tselected\ncg00000002\tFALSE\n"},
            {"discovery-primary-selected.tsv": b"probe\tselected\ncg00000001\tTRUE\n"},
            {
                "discovery/audit.tsv": self.members["discovery/audit.tsv"].replace(
                    b"cg00000001", b"cg00000002"
                )
            },
            {
                "discovery/audit.tsv": self.members["discovery/audit.tsv"].replace(
                    b"\tFALSE\tTRUE\n", b"\tTRUE\tTRUE\n"
                )
            },
        ]
        for index, table_changes in enumerate(changes):
            with self.subTest(index=index):
                self.install(table_changes=table_changes)
                self.assert_failure(self.run_attempt(f"tables-{index}"), "projection")

    def test_native_freeze_n1_admission_and_family_counts(self):
        cases = [
            {"native_changes": {"n1_sha256": "0" * 64}},
            {"native_changes": {"admission_sha256": "0" * 64}},
            {"native_changes": {"primary_features": "3"}},
            {"native_changes": {"role": "replication"}},
            {"freeze_changes": {"n1_sha256": "0" * 64}},
            {"freeze_changes": {"discovery_receipt_sha256": "0" * 64}},
            {"freeze_changes": {"primary_sha256": "0" * 64}},
        ]
        for index, kwargs in enumerate(cases):
            with self.subTest(index=index):
                self.install(**kwargs)
                self.assert_failure(self.run_attempt(f"receipts-{index}"), "projection")
        self.install()
        self.contract["audit_rows"] = 4
        self.save_contract()
        self.assert_failure(self.run_attempt("audit-count"), "projection")
        self.install()
        self.contract["families"]["primary"]["tested"] = 3
        self.save_contract()
        self.assert_failure(self.run_attempt("family-count"), "projection")

    def test_recheck_rejects_changed_projection(self):
        original = receiving.recheck

        def altered(*args):
            output = args[5] / "primary-universe.tsv"
            output.write_bytes(output.read_bytes() + b"changed\n")
            return original(*args)

        with patch.object(receiving, "recheck", side_effect=altered):
            self.assert_failure(self.run_attempt(), "recheck")
        self.assertTrue((self.out / "primary-universe.tsv").exists())
        self.assertFalse((self.out / "receipt.json").exists())

    def test_https_authority_validation_precedes_network(self):
        for index, url in enumerate(
            (
                "",
                "http://private.example.invalid/archive",
                "https:///archive",
                "https://user:secret@private.example.invalid/archive",
                "https://private.example.invalid:bad/archive",
                "https://private.example.invalid/archive#fragment",
                "https://private.example.invalid/\nsecret",
            )
        ):
            with self.subTest(index=index), patch.dict(os.environ, {"KABUKI_CPG_ARCHIVE_URL": url}):
                self.assert_failure(self.run_attempt(f"url-{index}"), "download")
        self.download.assert_not_called()

    def test_existing_attempt_is_not_overwritten(self):
        self.out.mkdir(parents=True, mode=0o700)
        marker = self.out / "existing"
        marker.write_bytes(b"retain")
        self.assert_failure(self.run_attempt(), "output")
        self.assertEqual(marker.read_bytes(), b"retain")
        self.assertEqual(list(self.out.iterdir()), [marker])
        self.download.assert_not_called()

    def test_partial_download_and_errors_remain_private(self):
        def interrupted(source, target, batch):
            target.write_bytes(b"incomplete")
            raise OSError(self.secret + " /invented/private/path cg00000002")

        self.download.side_effect = interrupted
        stdout = io.StringIO()
        with patch.object(receiving, "ROOT", self.root), contextlib.redirect_stdout(stdout):
            status = receiving.main(["--out", str(self.out)])
        self.assertEqual(status, 1)
        self.assert_failure(json.loads(stdout.getvalue()), "download")
        self.assertEqual((self.out / "accepted.zip").read_bytes(), b"incomplete")
        self.assertTrue((self.out / "failure.json").is_file())
        for private in (self.secret, "cg00000002", "/invented/private/path", str(self.out)):
            self.assertNotIn(private, stdout.getvalue())
            self.assertNotIn(private, (self.out / "failure.json").read_text())

    def test_main_success_and_argument_redaction(self):
        stdout = io.StringIO()
        with patch.object(receiving, "ROOT", self.root), contextlib.redirect_stdout(stdout):
            status = receiving.main(["--out", str(self.out)])
        self.assertEqual(status, 0)
        receipt = json.loads(stdout.getvalue())
        receiving.validate_public_receipt(receipt)
        self.assertEqual(receipt["status"], "received")
        self.assertNotIn("cg00000002", stdout.getvalue())
        self.assertNotIn(self.secret, stdout.getvalue())
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = receiving.main(["--url", self.secret])
        self.assertEqual(status, 1)
        self.assertNotIn(self.secret, stdout.getvalue())
        self.assert_failure(json.loads(stdout.getvalue()), "output")

    def test_public_receipt_rejects_unapproved_content(self):
        receipt = self.run_attempt()
        changes = [
            {"url": self.secret},
            {"scope": "all_models"},
            {"status": "ready"},
            {"source_revision": self.secret},
            {"scientific_admission": True},
            {"input_projection_validated": 1},
            {"outputs": {"private-path": {"bytes": 1, "sha256": "a" * 64}}},
            {"families": {"primary": {"tested": True, "selected": 1}}},
            {"failure_stage": "private error"},
        ]
        for change in changes:
            with self.subTest(change=tuple(change)):
                with self.assertRaises(ValueError):
                    receiving.validate_public_receipt({**receipt, **change})


if __name__ == "__main__":
    unittest.main()
