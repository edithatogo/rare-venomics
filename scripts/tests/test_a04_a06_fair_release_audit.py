#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests and negative-control fault injection for a04_a06_fair_release_audit."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a04_a06_fair_release_audit as audit

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_valid_repo(root: Path) -> Path:
    """Create a minimal synthetic repository passing all FAIR and release checks."""
    _write(
        root / "CITATION.cff",
        "cff-version: 1.2.0\n"
        "# comment line\n"
        'message: "Cite Rare Venomics"\n'
        "title: 'Rare Venomics'\n"
        "type: software\n"
        "authors:\n"
        "  - family-names: Mordaunt\n"
        "repository-code: https://github.com/edithatogo/rare-venomics\n"
        "url: https://github.com/edithatogo/rare-venomics/\n"
        "license: Apache-2.0\n"
        "unparsed-line-without-colon\n",
    )
    _write(
        root / "codemeta.json",
        json.dumps(
            {
                "@context": "https://w3id.org/codemeta/3.0",
                "@type": "SoftwareSourceCode",
                "name": "Rare Venomics",
                "codeRepository": "https://github.com/edithatogo/rare-venomics",
                "url": "https://github.com/edithatogo/rare-venomics",
                "license": "https://spdx.org/licenses/Apache-2.0.html",
            },
            indent=2,
        )
        + "\n",
    )
    _write(
        root / "tools/hf-release/pyproject.toml",
        '[project]\nname = "rare-omics-hf-release"\nversion = "0.1.0"\nlicense = "Apache-2.0"\n',
    )
    _write(
        root / "tools/catalogue/Cargo.toml",
        '[package]\nname = "rare-omics-catalogue"\nversion = "0.1.0"\n'
        'publish = false\nlicense = "Apache-2.0"\n',
    )
    _write(
        root / "tools/sesame-rs/Cargo.toml",
        '[workspace]\nmembers = ["crates/meth-types", "crates/meth-explicit"]\n'
        '[workspace.package]\nversion = "0.1.0"\npublish = false\nlicense = "Apache-2.0"\n',
    )
    _write(
        root / "tools/sesame-rs/crates/meth-types/Cargo.toml",
        '[package]\nname = "meth-types"\nlicense.workspace = true\n',
    )
    _write(
        root / "tools/sesame-rs/crates/meth-explicit/Cargo.toml",
        '[package]\nname = "meth-explicit"\nlicense = "Apache-2.0"\n',
    )
    _write(
        root / "README.md",
        "# Rare Venomics\n\nCode is Apache-2.0. Code licence does not relicense datasets.\n",
    )
    _write(root / "research/dataset-rights.md", "# Dataset rights\n")
    _write(root / "research/software-release.md", "# Software release\n")
    _write(root / "LICENSE", "Apache License\nVersion 2.0, January 2004\n")
    _write(root / "NOTICE", "Rare Venomics attribution notice.\n")
    _write(root / "LICENSES/Apache-2.0.txt", "Apache License Version 2.0\n")
    _write(root / "scripts/with_spdx.py", "# SPDX-License-Identifier: Apache-2.0\npass\n")
    _write(root / "scripts/without_spdx.py", "pass\n")
    _write(root / "tools/catalogue/src/lib.rs", "// SPDX-License-Identifier: Apache-2.0\n")

    payload = b"hello-release-payload\n"
    payload_path = root / "research/releases/r1/payload.txt"
    payload_path.parent.mkdir(parents=True, exist_ok=True)
    payload_path.write_bytes(payload)
    payload_sha = hashlib.sha256(payload).hexdigest()

    _write(
        root / "research/releases/r1/manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "release_id": "r1",
                "source_repository": "https://github.com/edithatogo/rare-venomics",
                "source_artifact": {"artifact_id": 1},
                "objects": [
                    {
                        "kind": "metadata",
                        "source_path": "research/releases/r1/payload.txt",
                        "size_bytes": len(payload),
                        "sha256": payload_sha,
                    },
                    {
                        "kind": "metadata",
                        "source_path": "payload.txt",
                        "size_bytes": len(payload),
                        "sha256": payload_sha,
                    },
                    {
                        "kind": "external_source",
                        "source_url": "https://example.org/data.bin",
                        "size_bytes": 100,
                        "sha256": "0" * 64,
                    },
                    {
                        "kind": "retained_artifact",
                        "source_path": "artifacts/build.zip",
                        "size_bytes": 200,
                        "sha256": "1" * 64,
                    },
                ],
            },
            indent=2,
        )
        + "\n",
    )
    _write(
        root / "research/releases/r2/source-manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "release_id": "r2",
                "source_repository": "https://github.com/external-org/upstream-repo",
                "objects": [
                    {
                        "source_file": "upstream.tsv",
                        "size_bytes": 50,
                        "sha256": "2" * 64,
                    }
                ],
            },
            indent=2,
        )
        + "\n",
    )
    return root


class FairReleaseAuditTests(unittest.TestCase):
    """Comprehensive positive and negative-control tests for the FAIR/release auditor."""

    def test_actual_repository_audit_and_determinism(self) -> None:
        receipt_a = audit.run_audit(REPO_ROOT, source_revision="a" * 40)
        receipt_b = audit.run_audit(REPO_ROOT, source_revision="a" * 40)
        self.assertEqual(json.dumps(receipt_a, indent=2), json.dumps(receipt_b, indent=2))
        self.assertFalse(receipt_a["promotes_a04"])
        self.assertFalse(receipt_a["promotes_a06"])
        self.assertFalse(receipt_a["admits_real_cohorts"])
        self.assertTrue(receipt_a["all_checks_passed"], receipt_a["findings"])
        self.assertEqual(receipt_a["findings"], [])

        meta = receipt_a["metadata_consistency"]
        self.assertTrue(meta["doi_non_fabrication_passed"])
        self.assertTrue(meta["all_licenses_consistent"])
        self.assertTrue(meta["rights_boundary"]["rights_boundary_documented"])
        self.assertEqual(meta["citation_cff"]["license"], "Apache-2.0")
        self.assertEqual(meta["codemeta_json"]["license"], "Apache-2.0")
        self.assertEqual(meta["hf_release_pyproject"]["license"], "Apache-2.0")
        self.assertEqual(meta["catalogue_cargo"]["license"], "Apache-2.0")
        self.assertEqual(meta["sesame_rs_cargo"]["license"], "Apache-2.0")
        self.assertEqual(len(meta["sesame_rs_cargo"]["members"]), 3)

        spdx = receipt_a["spdx_and_licenses"]
        self.assertTrue(spdx["root_license"]["is_apache_2_0"])
        self.assertFalse(spdx["root_notice"]["exists"])
        self.assertFalse(spdx["licenses_directory"]["exists"])
        self.assertFalse(spdx["full_spdx_header_coverage"])
        self.assertFalse(spdx["spdx_compliance_fabricated"])
        self.assertGreaterEqual(spdx["scripts_py"]["total"], 97)
        self.assertGreaterEqual(spdx["tools_rs"]["total"], 36)

        rel = receipt_a["release_manifests"]
        self.assertTrue(rel["releases_dir_exists"])
        self.assertGreaterEqual(rel["manifests_checked"], 51)
        self.assertEqual(rel["manifests_invalid"], 0)
        self.assertGreaterEqual(rel["verified_local_entries"], 551)
        self.assertEqual(rel["local_integrity_mismatches"], 0)
        self.assertEqual(rel["missing_local_references"], 0)
        self.assertGreaterEqual(rel["external_or_remote_entries"], 273)

    def test_synthetic_valid_repo_and_helper_edges(self) -> None:
        self.assertIsNone(audit._normalize_url(None))
        self.assertIsNone(audit._normalize_url("   "))
        self.assertIsNone(audit._normalize_license(None))
        self.assertIsNone(audit._normalize_license("   "))
        self.assertIsNone(audit._as_str("   "))
        self.assertIsNone(audit._as_str(123))

        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            receipt = audit.run_audit(root, source_revision="b" * 40)
            self.assertTrue(receipt["all_checks_passed"], receipt["findings"])
            self.assertTrue(receipt["spdx_and_licenses"]["root_notice"]["exists"])
            self.assertEqual(
                receipt["spdx_and_licenses"]["licenses_directory"]["files"],
                ["Apache-2.0.txt"],
            )
            self.assertEqual(receipt["spdx_and_licenses"]["scripts_py"]["with_spdx_header"], 1)
            self.assertEqual(receipt["spdx_and_licenses"]["tools_rs"]["with_spdx_header"], 1)
            rel = receipt["release_manifests"]
            self.assertEqual(rel["verified_local_entries"], 2)
            self.assertEqual(rel["external_or_remote_entries"], 3)
            self.assertEqual(rel["external_breakdown"]["external_remote"], 1)
            self.assertEqual(rel["external_breakdown"]["external_retained_artifact"], 1)
            self.assertEqual(rel["external_breakdown"]["external_upstream_file"], 1)

    def test_pyproject_table_license_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(
                root / "tools/hf-release/pyproject.toml",
                '[project]\nname = "rare-omics-hf-release"\nlicense = { text = "Apache-2.0" }\n',
            )
            receipt = audit.run_audit(root)
            self.assertTrue(receipt["all_checks_passed"], receipt["findings"])

    def test_license_mismatch_fault_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(
                root / "CITATION.cff",
                "cff-version: 1.2.0\ntitle: Rare Venomics\n"
                "repository-code: https://github.com/edithatogo/rare-venomics\n"
                "url: https://github.com/edithatogo/rare-venomics\nlicense: MIT\n",
            )
            _write(
                root / "codemeta.json",
                json.dumps(
                    {
                        "name": "Wrong Name",
                        "codeRepository": "https://github.com/other/repo",
                        "url": "https://github.com/other/repo",
                        "license": "MIT",
                    }
                ),
            )
            _write(root / "tools/hf-release/pyproject.toml", '[project]\nlicense = "MIT"\n')
            _write(root / "tools/catalogue/Cargo.toml", '[package]\nlicense = "MIT"\n')
            _write(
                root / "tools/sesame-rs/Cargo.toml",
                '[workspace]\nmembers = ["crates/meth-types"]\n'
                '[workspace.package]\nlicense = "MIT"\n',
            )
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            codes = [item["code"] for item in receipt["findings"]]
            self.assertGreaterEqual(codes.count("license_mismatch"), 6)
            self.assertIn("repository_url_mismatch", codes)
            self.assertIn("title_name_mismatch", codes)
            self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])

    def test_fabricated_doi_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(
                root / "CITATION.cff",
                "cff-version: 1.2.0\ntitle: Wrong Title\n"
                "repository-code: https://github.com/other/repo\n"
                "url: https://github.com/other/repo\n"
                "license: Apache-2.0\n"
                "doi: 10.5281/zenodo.1234567\n",
            )
            _write(
                root / "codemeta.json",
                json.dumps(
                    {
                        "name": "Rare Venomics",
                        "codeRepository": "https://github.com/edithatogo/rare-venomics",
                        "url": "https://github.com/edithatogo/rare-venomics",
                        "license": "Apache-2.0",
                        "identifier": "https://doi.org/10.5281/zenodo.9999999",
                        "doi": "unverified-explicit-doi",
                    }
                ),
            )
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            self.assertFalse(receipt["metadata_consistency"]["doi_non_fabrication_passed"])
            doi_findings = [
                f for f in receipt["findings"] if f["code"] == "fabricated_or_unverified_doi"
            ]
            self.assertEqual(len(doi_findings), 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(
                root / "CITATION.cff",
                "cff-version: 1.2.0\ntitle: Rare Venomics\n"
                "repository-code: https://github.com/edithatogo/rare-venomics\n"
                "url: https://github.com/edithatogo/rare-venomics\n"
                "license: Apache-2.0\n"
                "doi: placeholder-doi\n",
            )
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["metadata_consistency"]["doi_non_fabrication_passed"])

    def test_missing_and_invalid_metadata_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            codes = {item["code"] for item in receipt["findings"]}
            self.assertIn("missing_metadata_file", codes)
            self.assertIn("missing_rights_boundary", codes)
            self.assertIn("missing_or_invalid_license_file", codes)
            self.assertFalse(receipt["release_manifests"]["releases_dir_exists"])
            self.assertEqual(receipt["spdx_and_licenses"]["scripts_py"]["coverage_ratio"], 0.0)

        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(root / "codemeta.json", "{not-valid-json")
            _write(root / "tools/hf-release/pyproject.toml", "[project\nbad = ")
            _write(root / "tools/catalogue/Cargo.toml", "[package\nbad = ")
            _write(
                root / "tools/sesame-rs/Cargo.toml",
                '[workspace]\nmembers = ["crates/missing-crate"]\n'
                '[workspace.package]\nlicense = "Apache-2.0"\n',
            )
            receipt = audit.run_audit(root)
            codes = [item["code"] for item in receipt["findings"]]
            self.assertGreaterEqual(codes.count("invalid_metadata_file"), 3)
            self.assertIn("missing_metadata_file", codes)

        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _write(root / "codemeta.json", "[]")
            _write(
                root / "tools/sesame-rs/Cargo.toml",
                '[workspace]\n[workspace.package]\nlicense = "Apache-2.0"\n',
            )
            receipt = audit.run_audit(root)
            codes = {item["code"] for item in receipt["findings"]}
            self.assertIn("invalid_metadata_file", codes)
            self.assertIn("title_name_mismatch", codes)

    def test_release_manifest_fault_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            # Mutate payload bytes (size + sha256 mismatch)
            (root / "research/releases/r1/payload.txt").write_bytes(b"mutated-payload-longer\n")
            # Invalid JSON manifest
            _write(root / "research/releases/bad-json/manifest.json", "{invalid")
            # Non-object manifest
            _write(root / "research/releases/bad-shape/manifest.json", "[]")
            # Manifest with invalid object, path traversal, abs path, missing file, bad size/sha
            fixed = root / "research/releases/edge/file.bin"
            fixed.parent.mkdir(parents=True, exist_ok=True)
            fixed.write_bytes(b"abcd")
            _write(
                root / "research/releases/edge/manifest.json",
                json.dumps(
                    {
                        "schema_version": 1,
                        "release_id": "edge",
                        "objects": [
                            "not-a-dict",
                            {"kind": "metadata", "source_path": "../../outside.txt"},
                            {"kind": "metadata", "source_path": "/etc/hosts"},
                            {"kind": "metadata", "source_path": "research/releases/edge/nope.txt"},
                            {
                                "kind": "metadata",
                                "source_path": "research/releases/edge/file.bin",
                                "size_bytes": True,
                                "sha256": "not-a-sha",
                            },
                            {
                                "kind": "metadata",
                                "source_path": "research/releases/edge/file.bin",
                            },
                        ],
                    }
                ),
            )
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            codes = {item["code"] for item in receipt["findings"]}
            self.assertIn("release_file_size_mismatch", codes)
            self.assertIn("release_file_sha256_mismatch", codes)
            self.assertIn("missing_release_file_size", codes)
            self.assertIn("missing_release_file_sha256", codes)
            self.assertIn("invalid_release_manifest", codes)
            self.assertIn("invalid_manifest_object", codes)
            self.assertIn("unsafe_manifest_path", codes)
            self.assertIn("missing_release_file", codes)
            self.assertEqual(receipt["release_manifests"]["verified_local_entries"], 0)
            self.assertEqual(receipt["release_manifests"]["manifests_invalid"], 2)
            self.assertEqual(receipt["release_manifests"]["missing_local_references"], 1)

    def test_missing_or_null_local_identities_fail_closed(self) -> None:
        # Omitting both sha256 and size_bytes while corrupting the local payload must fail closed.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            manifest_path = root / "research/releases/r1/manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for obj in manifest["objects"][:2]:
                obj.pop("sha256", None)
                obj.pop("size_bytes", None)
            _write(manifest_path, json.dumps(manifest, indent=2) + "\n")
            (root / "research/releases/r1/payload.txt").write_bytes(b"corrupted-payload-bytes!\n")

            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            rel = receipt["release_manifests"]
            self.assertEqual(rel["verified_local_entries"], 0)
            self.assertEqual(rel["local_integrity_mismatches"], 2)
            codes = [item["code"] for item in receipt["findings"]]
            self.assertEqual(codes.count("missing_release_file_size"), 2)
            self.assertEqual(codes.count("missing_release_file_sha256"), 2)

        # Explicitly setting sha256 or size_bytes to null must also fail closed with zero verified.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            manifest_path = root / "research/releases/r1/manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["objects"][0]["sha256"] = None
            manifest["objects"][1]["size_bytes"] = None
            _write(manifest_path, json.dumps(manifest, indent=2) + "\n")

            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            rel = receipt["release_manifests"]
            self.assertEqual(rel["verified_local_entries"], 0)
            self.assertEqual(rel["local_integrity_mismatches"], 2)
            codes = [item["code"] for item in receipt["findings"]]
            self.assertEqual(codes.count("missing_release_file_sha256"), 1)
            self.assertEqual(codes.count("missing_release_file_size"), 1)

        # Negative size_bytes and non-integer size_bytes must fail closed and not be verified.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            manifest_path = root / "research/releases/r1/manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["objects"][0]["size_bytes"] = -1
            manifest["objects"][1]["size_bytes"] = "22"
            _write(manifest_path, json.dumps(manifest, indent=2) + "\n")

            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            rel = receipt["release_manifests"]
            self.assertEqual(rel["verified_local_entries"], 0)
            self.assertEqual(rel["local_integrity_mismatches"], 2)
            codes = [item["code"] for item in receipt["findings"]]
            self.assertEqual(codes.count("release_file_size_mismatch"), 2)

    def test_cli_stdout_output_overwrite_and_check_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp) / "repo")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = audit.main(["--repo-root", str(root), "--check"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertTrue(parsed["all_checks_passed"])

            out_path = Path(tmp) / "out" / "receipt.json"
            rc2 = audit.main(
                [
                    "--repo-root",
                    str(root),
                    "--output",
                    str(out_path),
                    "--source-revision",
                    "c" * 40,
                    "--check",
                ]
            )
            self.assertEqual(rc2, 0)
            self.assertTrue(out_path.is_file())

            with self.assertRaises(FileExistsError):
                audit.main(["--repo-root", str(root), "--output", str(out_path)])

            rc3 = audit.main(["--repo-root", str(root), "--output", str(out_path), "--force"])
            self.assertEqual(rc3, 0)

            (root / "LICENSE").unlink()
            rc4 = audit.main(
                [
                    "--repo-root",
                    str(root),
                    "--output",
                    str(out_path),
                    "--force",
                    "--check",
                ]
            )
            self.assertEqual(rc4, 1)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
