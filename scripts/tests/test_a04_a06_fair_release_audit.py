#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests and negative-control fault injection for a04_a06_fair_release_audit."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a04_a06_fair_release_audit as audit

REPO_ROOT = Path(__file__).resolve().parents[2]
PUBLICATION_PATH = "research/qualification/software-release-2026-12-16/publication.json"
VERSION_DOI = "10.5281/zenodo.25273637"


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


def _make_published_repo(root: Path) -> Path:
    """Combine the reviewed publication receipt with fixture citation metadata."""
    _make_valid_repo(root)
    citation = root / "CITATION.cff"
    _write(
        citation,
        citation.read_text(encoding="utf-8") + f"version: 0.1.0-alpha.1\ndoi: {VERSION_DOI}\n",
    )
    codemeta = json.loads((root / "codemeta.json").read_text(encoding="utf-8"))
    codemeta.update(softwareVersion="0.1.0-alpha.1", identifier=f"https://doi.org/{VERSION_DOI}")
    _write(root / "codemeta.json", json.dumps(codemeta))
    path = root / PUBLICATION_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((REPO_ROOT / PUBLICATION_PATH).read_bytes())
    return root


def _add_reviewed_crate(root: Path, name: str, member: str) -> Path:
    """Copy reviewed manifests/texts; synthetic mutations still exercise the real audit."""
    workspace = root / "tools/sesame-rs/Cargo.toml"
    text = workspace.read_text(encoding="utf-8")
    text = text.replace("members = [", f'members = ["{member}", ', 1)
    if name == "meth-qc":
        text = text.replace("members = [", 'members = ["crates/meth-io", ', 1)
        text += (
            "\n[workspace.dependencies]\n"
            'meth-io = { path = "crates/meth-io", default-features = false }\n'
            'meth-types = { path = "crates/meth-types", default-features = false }\n'
        )
        _write(
            root / "tools/sesame-rs/crates/meth-io/Cargo.toml",
            '[package]\nname = "meth-io"\nlicense.workspace = true\n',
        )
    _write(workspace, text)
    crate = root / "tools/sesame-rs" / member
    reviewed = REPO_ROOT / "tools/sesame-rs/crates" / name
    for filename in ("Cargo.toml", "LICENSE", "NOTICE.md"):
        _write(crate / filename, (reviewed / filename).read_text(encoding="utf-8"))
    if name == "meth-qc":
        _write(
            root / "LICENSES/GPL-2.0-or-later.txt",
            (reviewed / "LICENSE").read_text(encoding="utf-8"),
        )
        gpl3 = (reviewed / "LICENSE-GPL-3.0-or-later").read_text(encoding="utf-8")
        _write(crate / "LICENSE-GPL-3.0-or-later", gpl3)
        _write(root / "LICENSES/GPL-3.0-or-later.txt", gpl3)
    else:
        _write(
            root / "LICENSES/GPL-2.0-only.txt",
            (reviewed / "LICENSE").read_text(encoding="utf-8"),
        )
    return crate


def _add_meth_qc(root: Path, *, member: str = "crates/meth-qc") -> Path:
    return _add_reviewed_crate(root, "meth-qc", member)


def _add_meth_enrichment(root: Path, *, member: str = "crates/meth-enrichment") -> Path:
    return _add_reviewed_crate(root, "meth-enrichment", member)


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
        self.assertEqual(len(meta["sesame_rs_cargo"]["members"]), 5)
        members = {member["name"]: member for member in meta["sesame_rs_cargo"]["members"]}
        self.assertEqual(
            set(members),
            {"meth-types", "meth-io", "meth-preprocess", "meth-qc", "meth-enrichment"},
        )
        for name in ("meth-types", "meth-io", "meth-preprocess"):
            self.assertEqual(members[name]["license"], "Apache-2.0")
            self.assertIsNone(members[name]["license_disposition"])
        self.assertEqual(members["meth-qc"]["license"], "GPL-2.0-or-later")
        self.assertFalse(members["meth-qc"]["license_inherited_from_workspace"])
        self.assertTrue(members["meth-qc"]["license_disposition"]["verified"])
        self.assertEqual(
            members["meth-qc"]["license_disposition"]["feature_licenses"]["idat_combined_binary"],
            "GPL-3.0-or-later",
        )
        self.assertEqual(members["meth-enrichment"]["license"], "GPL-2.0-only")
        self.assertFalse(members["meth-enrichment"]["license_inherited_from_workspace"])
        self.assertTrue(members["meth-enrichment"]["license_disposition"]["verified"])

        spdx = receipt_a["spdx_and_licenses"]
        self.assertTrue(spdx["root_license"]["is_apache_2_0"])
        self.assertFalse(spdx["root_notice"]["exists"])
        self.assertTrue(spdx["licenses_directory"]["exists"])
        self.assertIn("Apache-2.0.txt", spdx["licenses_directory"]["files"])
        self.assertIn("GPL-2.0-or-later.txt", spdx["licenses_directory"]["files"])
        self.assertIn("GPL-2.0-only.txt", spdx["licenses_directory"]["files"])
        self.assertIn("GPL-3.0-or-later.txt", spdx["licenses_directory"]["files"])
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

    def test_meth_qc_bounded_licence_disposition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _add_meth_qc(root)
            receipt = audit.run_audit(root)
            self.assertTrue(receipt["all_checks_passed"], receipt["findings"])
            metadata = receipt["metadata_consistency"]
            self.assertTrue(metadata["all_licenses_consistent"])
            members = metadata["sesame_rs_cargo"]["members"]
            qc = next(member for member in members if member["name"] == "meth-qc")
            self.assertEqual(qc["license"], "GPL-2.0-or-later")
            self.assertFalse(qc["license_inherited_from_workspace"])
            disposition = qc["license_disposition"]
            self.assertTrue(disposition["verified"])
            self.assertTrue(all(disposition["checks"].values()))
            self.assertEqual(len(disposition["documents"]), 5)
            for document in disposition["documents"]:
                self.assertTrue(document["regular_file"])
                self.assertTrue(document["matches_reviewed_text"])
                self.assertEqual(document["sha256"], document["expected_sha256"])

    def test_meth_qc_manifest_fault_injection(self) -> None:
        mutations = (
            ("wrong name", 'name = "meth-qc"', 'name = "other-crate"'),
            ("wrong licence", 'license = "GPL-2.0-or-later"', 'license = "Apache-2.0"'),
            ("missing licence", 'license = "GPL-2.0-or-later"', ""),
            (
                "inherited licence",
                'license = "GPL-2.0-or-later"',
                "license.workspace = true",
            ),
            (
                "licence URL instead of explicit SPDX",
                'license = "GPL-2.0-or-later"',
                'license = "https://spdx.org/licenses/GPL-2.0-or-later.html"',
            ),
            ("publishable", "publish = false", "publish = true"),
            ("implicit publishable default", "publish = false", ""),
            ("unverified inherited publish", "publish = false", "publish.workspace = true"),
            ("empty registry allowlist", "publish = false", "publish = []"),
        )
        for label, before, after in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                crate = _add_meth_qc(root)
                manifest = crate / "Cargo.toml"
                _write(manifest, manifest.read_text(encoding="utf-8").replace(before, after))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                self.assertIn("license_mismatch", [item["code"] for item in receipt["findings"]])

    def test_meth_qc_wrong_path_cannot_claim_disposition(self) -> None:
        for member in ("crates/renamed-qc", "crates/./meth-qc"):
            with self.subTest(member=member), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                _add_meth_qc(root, member=member)
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                self.assertTrue(
                    any("exact_member_path" in item["detail"] for item in receipt["findings"])
                )

    def test_meth_qc_licensing_documents_fail_closed(self) -> None:
        for rel in (
            "tools/sesame-rs/crates/meth-qc/LICENSE",
            "tools/sesame-rs/crates/meth-qc/NOTICE.md",
            "tools/sesame-rs/crates/meth-qc/LICENSE-GPL-3.0-or-later",
            "LICENSES/GPL-2.0-or-later.txt",
            "LICENSES/GPL-3.0-or-later.txt",
        ):
            for mutation in ("missing", "empty", "truncated"):
                with self.subTest(path=rel, mutation=mutation):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = _make_valid_repo(Path(tmp))
                        _add_meth_qc(root)
                        path = root / rel
                        if mutation == "missing":
                            path.unlink()
                        elif mutation == "empty":
                            _write(path, "")
                        else:
                            _write(path, path.read_text(encoding="utf-8").splitlines()[0] + "\n")
                        receipt = audit.run_audit(root)
                        self.assertFalse(receipt["all_checks_passed"])
                        self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                        self.assertTrue(
                            any(
                                item["code"] == "license_mismatch" and item["path"] == rel
                                for item in receipt["findings"]
                            )
                        )

    def test_meth_qc_symlinked_licence_is_not_dedicated_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            crate = _add_meth_qc(root)
            path = crate / "LICENSE"
            path.unlink()
            path.symlink_to(root / "LICENSES/GPL-2.0-or-later.txt")
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])

    def test_other_workspace_crate_still_requires_apache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _add_meth_qc(root)
            _write(
                root / "tools/sesame-rs/crates/meth-explicit/Cargo.toml",
                '[package]\nname = "meth-explicit"\n'
                'license = "GPL-2.0-or-later"\npublish = false\n',
            )
            receipt = audit.run_audit(root)
            self.assertFalse(receipt["all_checks_passed"])
            self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
            self.assertTrue(
                any(
                    item["code"] == "license_mismatch"
                    and item["path"] == "tools/sesame-rs/crates/meth-explicit/Cargo.toml"
                    for item in receipt["findings"]
                )
            )

    def test_two_reviewed_crates_keep_distinct_feature_licences(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            _add_meth_qc(root)
            _add_meth_enrichment(root)
            receipt = audit.run_audit(root)
            self.assertTrue(receipt["all_checks_passed"], receipt["findings"])
            members = {
                item["name"]: item
                for item in receipt["metadata_consistency"]["sesame_rs_cargo"]["members"]
            }
            qc = members["meth-qc"]["license_disposition"]
            enrichment = members["meth-enrichment"]["license_disposition"]
            self.assertEqual(
                qc["feature_licenses"],
                {
                    "default": "GPL-2.0-or-later",
                    "no-default-features": "GPL-2.0-or-later",
                    "idat_combined_binary": "GPL-3.0-or-later",
                },
            )
            self.assertEqual(
                enrichment["feature_licenses"],
                {"default": "GPL-2.0-only", "no-default-features": "GPL-2.0-only"},
            )
            self.assertFalse(qc["gpl_v2_only_idat_combination_permitted"])
            self.assertFalse(enrichment["gpl_v2_only_idat_combination_permitted"])
            self.assertTrue(all(enrichment["checks"].values()))
            self.assertEqual(len(enrichment["documents"]), 3)
            self.assertTrue(all(row["matches_reviewed_text"] for row in enrichment["documents"]))

    def test_method_feature_dependency_and_link_changes_require_new_review(self) -> None:
        faults = (
            ("meth-qc", "default = []", 'default = ["idat"]'),
            ("meth-qc", "optional = true", "optional = false"),
            ("meth-qc", "optional = true", "optional = 1"),
            ("meth-qc", "workspace = true, optional", "workspace = 1, optional"),
            ("meth-qc", '"dep:meth-io", "dep:meth-types"', '"dep:meth-io"'),
            ("meth-qc", "[features]", "[features]\nother = []"),
            ("meth-qc", "publish = false", 'publish = false\nbuild = "build.rs"'),
            ("meth-enrichment", "default = []", 'default = ["ffi"]\nffi = []'),
            (
                "meth-enrichment",
                "[features]",
                "[dependencies]\nmeth-types = { workspace = true }\n\n[features]",
            ),
        )
        for name, before, after in faults:
            with self.subTest(crate=name, after=after), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                crate = _add_reviewed_crate(root, name, f"crates/{name}")
                manifest = crate / "Cargo.toml"
                content = manifest.read_text(encoding="utf-8")
                self.assertIn(before, content)
                _write(manifest, content.replace(before, after))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                self.assertTrue(
                    any(
                        "licence disposition failed" in item["detail"]
                        for item in receipt["findings"]
                    )
                )
        for name in ("meth-qc", "meth-enrichment"):
            for table in (
                "dev-dependencies",
                "build-dependencies",
                "target.'cfg(unix)'.dependencies",
            ):
                with self.subTest(crate=name, table=table), tempfile.TemporaryDirectory() as tmp:
                    root = _make_valid_repo(Path(tmp))
                    crate = _add_reviewed_crate(root, name, f"crates/{name}")
                    manifest = crate / "Cargo.toml"
                    content = manifest.read_text(encoding="utf-8")
                    _write(manifest, content + f'\n[{table}]\nunreviewed = "1"\n')
                    receipt = audit.run_audit(root)
                    self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
            with self.subTest(crate=name, build="automatic"), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                crate = _add_reviewed_crate(root, name, f"crates/{name}")
                _write(crate / "build.rs", "fn main() {}\n")
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])

    def test_qc_inherited_dependency_path_or_default_features_cannot_drift(self) -> None:
        for before, after in (
            ('path = "crates/meth-io"', 'path = "crates/meth-enrichment"'),
            ("default-features = false", "default-features = true"),
            ("default-features = false", "default-features = 0"),
            ('"crates/meth-io", ', ""),
        ):
            with self.subTest(after=after), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                _add_meth_qc(root)
                path = root / "tools/sesame-rs/Cargo.toml"
                _write(path, path.read_text(encoding="utf-8").replace(before, after, 1))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])

    def test_enrichment_identity_licence_and_publication_fail_closed(self) -> None:
        faults = (
            ('name = "meth-enrichment"', 'name = "other-enrichment"'),
            ('license = "GPL-2.0-only"', 'license = "GPL-2.0-or-later"'),
            ('license = "GPL-2.0-only"', 'license = "GPL-3.0-or-later"'),
            ('license = "GPL-2.0-only"', "license.workspace = true"),
            ('license = "GPL-2.0-only"', ""),
            (
                'license = "GPL-2.0-only"',
                'license = "https://spdx.org/licenses/GPL-2.0-only.html"',
            ),
            ("publish = false", "publish = true"),
            ("publish = false", ""),
            ("publish = false", "publish.workspace = true"),
            ("publish = false", "publish = []"),
        )
        for before, after in faults:
            with self.subTest(after=after), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                crate = _add_meth_enrichment(root)
                manifest = crate / "Cargo.toml"
                _write(manifest, manifest.read_text(encoding="utf-8").replace(before, after))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
        for member in ("crates/renamed-enrichment", "crates/./meth-enrichment"):
            with self.subTest(member=member), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                _add_meth_enrichment(root, member=member)
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                self.assertTrue(
                    any("exact_member_path" in item["detail"] for item in receipt["findings"])
                )

    def test_enrichment_complete_documents_and_dedicated_paths_are_required(self) -> None:
        for rel in (
            "tools/sesame-rs/crates/meth-enrichment/LICENSE",
            "tools/sesame-rs/crates/meth-enrichment/NOTICE.md",
            "LICENSES/GPL-2.0-only.txt",
        ):
            for fault in ("missing", "empty", "truncated", "changed", "symlink"):
                with self.subTest(path=rel, fault=fault), tempfile.TemporaryDirectory() as tmp:
                    root = _make_valid_repo(Path(tmp))
                    _add_meth_enrichment(root)
                    path = root / rel
                    content = path.read_text(encoding="utf-8")
                    if fault == "missing":
                        path.unlink()
                    elif fault == "empty":
                        _write(path, "")
                    elif fault == "truncated":
                        _write(path, content.splitlines()[0] + "\n")
                    elif fault == "changed":
                        _write(path, content + "\nUnreviewed licence claim.\n")
                    else:
                        other = root / "other-reviewed-document.txt"
                        _write(other, content)
                        path.unlink()
                        path.symlink_to(other)
                    receipt = audit.run_audit(root)
                    self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                    self.assertTrue(
                        any(
                            item["code"] == "license_mismatch" and item["path"] == rel
                            for item in receipt["findings"]
                        )
                    )

    def test_named_exceptions_do_not_allow_gpl_on_other_members(self) -> None:
        for license_id in ("GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-or-later"):
            with self.subTest(license=license_id), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                _add_meth_qc(root)
                _add_meth_enrichment(root)
                manifest = root / "tools/sesame-rs/crates/meth-explicit/Cargo.toml"
                _write(
                    manifest,
                    f'[package]\nname = "meth-explicit"\nlicense = "{license_id}"\n'
                    "publish = false\n",
                )
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])
                self.assertTrue(
                    any(
                        item["path"] == "tools/sesame-rs/crates/meth-explicit/Cargo.toml"
                        and item["code"] == "license_mismatch"
                        for item in receipt["findings"]
                    )
                )

    def test_duplicate_or_nonstrings_in_workspace_members_cannot_hide_identity(self) -> None:
        for extra in ('"crates/meth-qc"', "1"):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as tmp:
                root = _make_valid_repo(Path(tmp))
                _add_meth_qc(root)
                path = root / "tools/sesame-rs/Cargo.toml"
                content = path.read_text(encoding="utf-8")
                _write(path, content.replace("members = [", f"members = [{extra}, ", 1))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["metadata_consistency"]["all_licenses_consistent"])

    def test_reuse_scopes_preserve_historical_sources_and_named_method_boundaries(self) -> None:
        annotations = tomllib.loads((REPO_ROOT / "REUSE.toml").read_text(encoding="utf-8"))[
            "annotations"
        ]
        by_path = {}
        for annotation in annotations:
            paths = annotation["path"]
            for path in paths if isinstance(paths, list) else [paths]:
                by_path[path] = annotation["SPDX-License-Identifier"]
        self.assertEqual(by_path["tools/**"], "Apache-2.0")
        self.assertEqual(by_path["tools/sesame-rs/crates/meth-qc/**"], "GPL-2.0-or-later")
        self.assertEqual(by_path["tools/sesame-rs/crates/meth-enrichment/**"], "GPL-2.0-only")
        self.assertEqual(
            by_path["tools/sesame-rs/crates/meth-qc/LICENSE-GPL-3.0-or-later"],
            "GPL-3.0-or-later",
        )
        self.assertEqual(
            by_path["research/qualification/performance-rust-2026-12-19/prior-source/**"],
            "Apache-2.0",
        )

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

    def test_published_doi_accepts_only_receipted_plain_and_resolver_forms(self) -> None:
        for citation_doi, codemeta_doi in (
            (VERSION_DOI, f"https://doi.org/{VERSION_DOI}"),
            (f"https://doi.org/{VERSION_DOI}", VERSION_DOI),
        ):
            with self.subTest(citation=citation_doi), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                citation = root / "CITATION.cff"
                _write(
                    citation,
                    citation.read_text(encoding="utf-8").replace(VERSION_DOI, citation_doi),
                )
                codemeta = json.loads((root / "codemeta.json").read_text(encoding="utf-8"))
                codemeta["identifier"] = codemeta_doi
                codemeta["doi"] = VERSION_DOI
                _write(root / "codemeta.json", json.dumps(codemeta))
                receipt = audit.run_audit(root)
                self.assertTrue(receipt["all_checks_passed"], receipt["findings"])
                metadata = receipt["metadata_consistency"]
                self.assertTrue(metadata["doi_non_fabrication_passed"])
                reviewed = (REPO_ROOT / PUBLICATION_PATH).with_name("doi-audit-repair.json")
                pin = json.loads(reviewed.read_bytes())["publication_receipt"]
                self.assertEqual(metadata["publication_receipt"]["sha256"], pin["sha256"])
                self.assertFalse(receipt["promotes_a04"])
                self.assertFalse(receipt["promotes_a06"])
                self.assertFalse(receipt["admits_real_cohorts"])

    def test_only_reviewed_receipt_can_identify_the_publication(self) -> None:
        """An unpublished preview can share the release version and pass field comparisons."""
        for change in ("archive", "revision", "duplicate_key", "formatting"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                path = root / PUBLICATION_PATH
                raw = path.read_bytes()
                record = json.loads(raw)
                if change == "archive":
                    data = b"unpublished preview"
                    other = hashlib.sha256(data).hexdigest()
                    record["archive"].update(github_zip_bytes=len(data), github_zip_sha256=other)
                    record["zenodo"]["file"].update(bytes=len(data), independent_sha256=other)
                    path.write_text(json.dumps(record), encoding="utf-8")
                elif change == "revision":
                    record["source"].update(commit="d" * 40, tree="e" * 40)
                    record["github_release"]["target_commitish"] = "d" * 40
                    record["archive"]["extracted_build"]["source_revision"] = "d" * 40
                    path.write_text(json.dumps(record), encoding="utf-8")
                elif change == "duplicate_key":
                    path.write_bytes(b'{"repository":"other",' + raw[1:])
                else:
                    path.write_bytes(raw + b"\n")

                report = audit.run_audit(root)
                self.assertFalse(report["all_checks_passed"])
                metadata = report["metadata_consistency"]
                self.assertFalse(metadata["doi_non_fabrication_passed"])
                publication = metadata["publication_receipt"]
                self.assertFalse(publication["verified"])
                failed = {name for name, valid in publication["checks"].items() if not valid}
                self.assertEqual(failed, {"reviewed_receipt"})

    def test_published_doi_rejects_missing_or_malformed_receipt(self) -> None:
        for contents in (None, b"{", b"[]", b"null", b"\xff", b"{}"):
            with self.subTest(contents=contents), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                path = root / PUBLICATION_PATH
                if contents is None:
                    path.unlink()
                else:
                    path.write_bytes(contents)
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["doi_non_fabrication_passed"])

    def test_published_doi_rejects_unpublished_or_mismatched_receipt(self) -> None:
        faults = (
            (("schema_version",), True),
            (("repository",), "other/repository"),
            (("source",), []),
            (("source", "commit"), "not-a-commit"),
            (("source", "tree"), None),
            (("source", "tag"), "v0.2.0"),
            (("source", "tag_target_verified"), False),
            (
                ("source", "tag_ref_url"),
                "https://api.github.com.evil.invalid/repos/edithatogo/rare-venomics/git/ref/tags/v0.1.0-alpha.1",
            ),
            (("github_release", "id"), True),
            (("github_release", "draft"), True),
            (("github_release", "published_at"), None),
            (("github_release", "published_at"), "2026-02-30T06:37:40Z"),
            (("github_release", "target_commitish"), "d" * 40),
            (
                ("github_release", "url"),
                "https://github.com/other/repo/releases/tag/v0.1.0-alpha.1",
            ),
            (("zenodo", "status"), "draft"),
            (("zenodo", "state"), "inprogress"),
            (("zenodo", "version"), "v0.2.0"),
            (("zenodo", "record_id"), 25273636),
            (("zenodo", "record_id"), True),
            (("zenodo", "version_doi"), "10.5281/zenodo.25273636"),
            (("zenodo", "version_doi"), None),
            (("zenodo", "url"), "https://zenodo.org.evil.invalid/records/25273637"),
            (("zenodo", "api_url"), "https://zenodo.org/api/records/25273636"),
            (("archive", "github_zip_sha256"), "not-a-sha"),
            (("archive", "github_zip_bytes"), 0),
            (("archive", "github_zip_bytes"), True),
            (("archive", "extracted_build", "source_revision"), "d" * 40),
            (("zenodo", "file", "independent_sha256"), "d" * 64),
            (("zenodo", "file", "bytes"), 124),
            (("zenodo", "file", "bytes"), 84414.0),
            (("zenodo", "file", "exact_github_release_zip"), False),
            (("zenodo", "file", "key"), "edithatogo/rare-venomics-v0.2.0.zip"),
            (("zenodo", "file", "url"), "https://evil.invalid/archive.zip"),
        )
        for keys, value in faults:
            with self.subTest(path=keys, value=value), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                path = root / PUBLICATION_PATH
                publication = json.loads(path.read_text(encoding="utf-8"))
                target = publication
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                _write(path, json.dumps(publication))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                metadata = receipt["metadata_consistency"]
                self.assertFalse(metadata["doi_non_fabrication_passed"])
                # The byte check must not mask a regression in field validation.
                checks = metadata["publication_receipt"]["checks"]
                self.assertTrue(
                    any(not valid for k, valid in checks.items() if k != "reviewed_receipt")
                )

    def test_published_doi_rejects_metadata_mismatch_and_extra_identifiers(self) -> None:
        faults = (
            ("softwareVersion", "0.2.0"),
            ("softwareVersion", None),
            ("codeRepository", "https://github.com/other/repo"),
            ("url", "https://github.com/other/repo"),
            ("identifier", None),
            ("identifier", {"value": VERSION_DOI}),
            ("identifier", "10.5281/zenodo.25273636"),
            ("identifier", f"https://doi.org.evil.invalid/{VERSION_DOI}"),
            ("identifier", f"https://doi.org@evil.invalid/{VERSION_DOI}"),
            ("identifier", f"https://evil.invalid/https://doi.org/{VERSION_DOI}"),
            ("identifier", f"https://doi.org/{VERSION_DOI}?redirect=evil"),
            ("identifier", f"https://doi.org/{VERSION_DOI}#fragment"),
            ("doi", "unverified-explicit-doi"),
            ("doi", ""),
            ("description", "Another invented DOI: 10.5281/zenodo.9999999"),
        )
        for key, value in faults:
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                path = root / "codemeta.json"
                codemeta = json.loads(path.read_text(encoding="utf-8"))
                codemeta[key] = value
                _write(path, json.dumps(codemeta))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["doi_non_fabrication_passed"])
                self.assertIn("codemeta.json", [item["path"] for item in receipt["findings"]])

        for old, new in (
            ("version: 0.1.0-alpha.1", "version: 0.2.0"),
            ("version: 0.1.0-alpha.1\n", ""),
            (f"doi: {VERSION_DOI}\n", ""),
            (VERSION_DOI, f"https://doi.org.evil.invalid/{VERSION_DOI}"),
            (
                "repository-code: https://github.com/edithatogo/rare-venomics",
                "repository-code: https://github.com/other/repo",
            ),
        ):
            with self.subTest(citation=new), tempfile.TemporaryDirectory() as tmp:
                root = _make_published_repo(Path(tmp))
                path = root / "CITATION.cff"
                _write(path, path.read_text(encoding="utf-8").replace(old, new))
                receipt = audit.run_audit(root)
                self.assertFalse(receipt["all_checks_passed"])
                self.assertFalse(receipt["metadata_consistency"]["doi_non_fabrication_passed"])
                self.assertIn("CITATION.cff", [item["path"] for item in receipt["findings"]])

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

    def test_historical_release_receipt_records_verified_and_failed_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_valid_repo(Path(tmp))
            manifest = "research/releases/r1/manifest.json"
            source = "research/releases/r1/payload.txt"
            original = (root / source).read_bytes()

            def resolve(root_path, manifest_path, manifest_sha, source_path):
                if (manifest_path, source_path) == (manifest, source):
                    return original
                return None

            with patch.object(audit, "frozen_source", side_effect=resolve):
                findings = []
                result = audit.audit_release_manifests(root, findings)
                self.assertEqual(findings, [])
                self.assertEqual(result["verified_local_entries"], 2)
                self.assertEqual(result["verified_historical_entries"], 1)
                self.assertEqual(result["manifests"][0]["verified_historical"], 1)

            def invalid(root_path, manifest_path, manifest_sha, source_path):
                if (manifest_path, source_path) == (manifest, source):
                    raise ValueError("historical release source unavailable")
                return None

            with patch.object(audit, "frozen_source", side_effect=invalid):
                findings = []
                result = audit.audit_release_manifests(root, findings)
                self.assertEqual(result["verified_historical_entries"], 0)
                self.assertEqual(result["local_integrity_mismatches"], 1)
                self.assertEqual(findings[0].code, "historical_release_source_invalid")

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
