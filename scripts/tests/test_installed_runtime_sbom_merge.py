"""Behavioral controls for complete installed-runtime SBOM reconciliation."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / ".github/actions/publisher-runtime-sbom/inventory.py"
SPEC = importlib.util.spec_from_file_location("installed_runtime_sbom_merge_subject", HELPER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("the installed-runtime inventory helper could not load")
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


def package(name="Example_Pkg", version="1.2.0"):
    return {
        "bom-ref": "package",
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:pypi/{name}@{version}",
        "hashes": [{"alg": "SHA-256", "content": "1" * 64}],
        "licenses": [{"license": {"id": "BSD-3-Clause"}}],
        "copyright": "Synthetic package attribution",
        "evidence": {"occurrences": [{"location": "site-packages/example.py", "line": 1}]},
        "components": [
            {
                "bom-ref": "native",
                "type": "library",
                "name": "synthetic-native",
                "version": "3",
                "purl": "pkg:generic/synthetic-native@3",
                "properties": [{"name": "provider:origin", "value": "synthetic-wheel"}],
            }
        ],
    }


def document(name="Example_Pkg", version="1.2.0"):
    return {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": "urn:uuid:12345678-1234-1234-1234-123456789abc",
        "version": 1,
        "metadata": {
            "timestamp": "2026-12-19T00:00:00Z",
            "component": {
                "bom-ref": "root",
                "type": "file",
                "name": "synthetic-site-packages",
                "properties": [{"name": "source:path", "value": name}],
            },
            "tools": {
                "components": [
                    {"bom-ref": "tool", "type": "application", "name": "synthetic-syft"}
                ],
                "services": [{"bom-ref": "tool-service", "name": "synthetic-tool-service"}],
            },
        },
        "components": [package(name, version)],
        "services": [{"bom-ref": "service", "name": "synthetic-provider"}],
        "dependencies": [
            {"ref": "root", "dependsOn": ["package", "service"]},
            {"ref": "package", "dependsOn": ["native"], "provides": ["tool-service"]},
            {"ref": "tool", "dependsOn": []},
        ],
        "properties": [{"name": "catalogue:fixture", "value": name}],
        "externalReferences": [
            {"type": "distribution", "url": f"https://example.invalid/{name}.whl"}
        ],
    }


def empty_document():
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {"tools": {"components": [], "services": []}},
        "components": [],
        "services": [],
        "dependencies": [],
    }


def policy(summary=None):
    return SimpleNamespace(
        inventory_summary=Mock(
            return_value={"components": "synthetic"} if summary is None else summary
        )
    )


class InstalledRuntimeSbomMerge(unittest.TestCase):
    def test_colliding_local_references_preserve_complete_provider_records(self):
        raw = [document(), document("NumPy", "2.2.0")]
        before = copy.deepcopy(raw)
        merged = inventory.merge_documents(raw)

        self.assertEqual(raw, before)
        self.assertEqual(merged["bomFormat"], "CycloneDX")
        self.assertEqual(merged["specVersion"], "1.6")
        self.assertEqual(merged["$schema"], raw[0]["$schema"])
        self.assertNotIn("serialNumber", merged)
        self.assertEqual(merged["metadata"]["timestamp"], raw[0]["metadata"]["timestamp"])
        self.assertNotIn("component", merged["metadata"])
        self.assertEqual(len(merged["components"]), 4)
        self.assertEqual(len(merged["services"]), 2)
        self.assertEqual(len(merged["dependencies"]), 6)

        for number, original in enumerate(raw):
            with self.subTest(installation=number):
                prefix = f"runtime-{number:02d}:"
                expected = copy.deepcopy(original["components"][0])
                expected["bom-ref"] = prefix + "package"
                expected["components"][0]["bom-ref"] = prefix + "native"
                self.assertEqual(merged["components"][number * 2], expected)
                expected_root = copy.deepcopy(original["metadata"]["component"])
                expected_root["bom-ref"] = prefix + "root"
                self.assertEqual(merged["components"][number * 2 + 1], expected_root)
                self.assertEqual(
                    merged["services"][number],
                    {"bom-ref": prefix + "service", "name": "synthetic-provider"},
                )
                self.assertEqual(
                    merged["dependencies"][number * 3 : number * 3 + 3],
                    [
                        {
                            "ref": prefix + "root",
                            "dependsOn": [prefix + "package", prefix + "service"],
                        },
                        {
                            "ref": prefix + "package",
                            "dependsOn": [prefix + "native"],
                            "provides": [prefix + "tool-service"],
                        },
                        {"ref": prefix + "tool", "dependsOn": []},
                    ],
                )
                self.assertEqual(
                    merged["metadata"]["tools"]["components"][number],
                    {
                        "bom-ref": prefix + "tool",
                        "type": "application",
                        "name": "synthetic-syft",
                    },
                )
                self.assertEqual(
                    merged["metadata"]["tools"]["services"][number],
                    {"bom-ref": prefix + "tool-service", "name": "synthetic-tool-service"},
                )
        self.assertEqual(merged["properties"], raw[0]["properties"] + raw[1]["properties"])
        self.assertEqual(
            merged["externalReferences"],
            raw[0]["externalReferences"] + raw[1]["externalReferences"],
        )
        self.assertEqual(len(inventory.references(merged)), 12)
        self.assertEqual(merged, inventory.merge_documents(raw))

    def test_raw_inputs_remain_unchanged_after_rejected_partial_merge(self):
        raw = [document(), document("NumPy", "2.2.0")]
        raw[1]["dependencies"][1]["dependsOn"].append("absent")
        before = copy.deepcopy(raw)
        with self.assertRaisesRegex(ValueError, "dangling inventory dependency"):
            inventory.merge_documents(raw)
        self.assertEqual(raw, before)

    def test_legacy_tool_arrays_are_preserved_without_inventing_identity(self):
        raw = [empty_document(), empty_document()]
        for index, item in enumerate(raw):
            item["specVersion"] = "1.4"
            item["metadata"]["tools"] = [
                {"vendor": "synthetic", "name": "syft", "version": str(index)}
            ]
        merged = inventory.merge_documents(raw)
        self.assertEqual(merged["specVersion"], "1.4")
        self.assertEqual(
            merged["metadata"]["tools"],
            raw[0]["metadata"]["tools"] + raw[1]["metadata"]["tools"],
        )
        self.assertEqual(merged["components"], [])
        self.assertEqual(raw[0]["metadata"]["tools"][0]["version"], "0")

    def test_duplicate_nested_and_tool_reference_definitions_are_rejected(self):
        for location in ("nested", "root", "tool"):
            with self.subTest(location=location):
                raw = document()
                if location == "nested":
                    raw["components"][0]["components"][0]["bom-ref"] = "package"
                elif location == "root":
                    raw["metadata"]["component"]["bom-ref"] = "package"
                else:
                    raw["metadata"]["tools"]["components"][0]["bom-ref"] = "package"
                before = copy.deepcopy(raw)
                with self.assertRaisesRegex(ValueError, "duplicate inventory reference"):
                    inventory.merge_documents([raw])
                self.assertEqual(raw, before)

    def test_invalid_reference_definitions_fail_without_coercion(self):
        for value in ("", 7, None, "x" * 4097):
            with self.subTest(value_type=type(value).__name__):
                raw = document()
                raw["components"][0]["bom-ref"] = value
                with self.assertRaisesRegex(ValueError, "invalid or duplicate inventory reference"):
                    inventory.references(raw)

    def test_dependency_targets_must_exist_in_their_own_original_document(self):
        for key in ("ref", "dependsOn", "provides"):
            for value in ("missing", 7, None):
                with self.subTest(key=key, value=value):
                    raw = document()
                    raw["dependencies"][1][key] = value if key == "ref" else [value]
                    with self.assertRaisesRegex(ValueError, "dangling inventory"):
                        inventory.merge_documents([raw])

        first, second = document(), document("NumPy", "2.2.0")
        second["components"][0]["bom-ref"] = "foreign-only"
        second["dependencies"][0]["dependsOn"] = ["foreign-only", "service"]
        second["dependencies"][1]["ref"] = "foreign-only"
        first["dependencies"][0]["dependsOn"].append("foreign-only")
        with self.assertRaisesRegex(ValueError, "dangling inventory dependency"):
            inventory.merge_documents([first, second])

    def test_dependency_arrays_cannot_be_scalar_values(self):
        for key in ("dependsOn", "provides"):
            with self.subTest(key=key):
                raw = document()
                raw["dependencies"][1][key] = "native"
                with self.assertRaisesRegex(ValueError, "dangling inventory dependency"):
                    inventory.merge_documents([raw])

    def test_cross_document_bom_links_are_not_silently_dropped_or_rewritten(self):
        raw = document()
        raw["externalReferences"][0]["url"] = (
            "urn:cdx:12345678-1234-1234-1234-123456789abc/1#package"
        )
        before = copy.deepcopy(raw)
        with self.assertRaisesRegex(ValueError, "cross-document BOM links"):
            inventory.merge_documents([raw])
        self.assertEqual(raw, before)

    def test_reviewed_cyclonedx_versions_preserve_the_provider_version(self):
        for version in ("1.4", "1.5", "1.6", "1.7"):
            with self.subTest(version=version):
                raw = empty_document()
                raw["specVersion"] = version
                merged = inventory.merge_documents([raw])
                self.assertEqual(merged["specVersion"], version)
                self.assertEqual(merged["components"], [])

    def test_mixed_versions_formats_and_unsupported_sections_fail_closed(self):
        for field, value in (
            ("specVersion", "1.5"),
            ("specVersion", "1.8"),
            ("bomFormat", "SPDX"),
            ("compositions", []),
        ):
            with self.subTest(field=field, value=value):
                other = empty_document()
                other[field] = value
                with self.assertRaisesRegex(ValueError, "formats differ|unreviewed CycloneDX"):
                    inventory.merge_documents([empty_document(), other])
        unsupported = empty_document()
        unsupported["specVersion"] = "1.8"
        with self.assertRaisesRegex(ValueError, "unreviewed CycloneDX"):
            inventory.merge_documents([unsupported])

    def test_collection_metadata_and_tool_shapes_cannot_disappear(self):
        for field in ("components", "services", "dependencies", "properties", "externalReferences"):
            with self.subTest(field=field):
                # Empty references keep each case at its collection-shape boundary.
                raw = empty_document()
                raw[field] = {}
                with self.assertRaisesRegex(ValueError, "inventory array has an invalid shape"):
                    inventory.merge_documents([raw])
        for field, value, expected in (
            ("metadata", [], "metadata has an invalid shape"),
            ("component", [], "invalid inventory root component"),
            ("tools", 7, "invalid catalogue tool metadata"),
            ("tools", {"unsupported": []}, "invalid catalogue tool metadata"),
            ("tools", {"components": {}}, "inventory array has an invalid shape"),
        ):
            with self.subTest(field=field, value=value):
                raw = empty_document()
                if field == "metadata":
                    raw["metadata"] = value
                else:
                    raw["metadata"][field] = value
                with self.assertRaisesRegex(ValueError, expected):
                    inventory.merge_documents([raw])
        first, second = empty_document(), empty_document()
        second["metadata"]["tools"] = []
        with self.assertRaisesRegex(ValueError, "tool metadata formats differ"):
            inventory.merge_documents([first, second])

    def test_document_count_and_individual_raw_size_are_bounded(self):
        with self.assertRaisesRegex(ValueError, "invalid inventory document count"):
            inventory.merge_documents([])
        with patch.object(inventory, "MAX_PATHS", 2):
            self.assertEqual(
                len(inventory.merge_documents([document(), document()])["components"]), 4
            )
            with self.assertRaisesRegex(ValueError, "invalid inventory document count"):
                inventory.merge_documents([empty_document()] * 3)
        raw = document()
        with patch.object(inventory, "MAX_OBJECT_BYTES", len(inventory.canonical(raw)) - 1):
            with self.assertRaisesRegex(ValueError, "inventory document exceeds bound"):
                inventory.merge_documents([raw])

    def test_raw_family_and_expanded_merged_bytes_have_separate_limits(self):
        raw = [empty_document()]
        raw[0]["components"] = [package()]
        raw[0]["dependencies"] = [{"ref": "package", "dependsOn": ["native"]} for _ in range(100)]
        total = sum(len(inventory.canonical(item)) for item in raw)
        with patch.object(inventory, "MAX_TOTAL_BYTES", total - 1):
            with self.assertRaisesRegex(ValueError, "inventory family exceeds bound"):
                inventory.merge_documents(raw)
        self.assertGreater(len(inventory.canonical(inventory.merge_documents(raw))), total)
        with patch.object(inventory, "MAX_TOTAL_BYTES", total):
            with self.assertRaisesRegex(ValueError, "merged inventory exceeds bound"):
                inventory.merge_documents(raw)

    def test_reference_component_and_structure_limits_are_enforced(self):
        raw = document()
        with patch.object(inventory, "MAX_REFERENCES", 5):
            with self.assertRaisesRegex(ValueError, "inventory reference count exceeds bound"):
                inventory.merge_documents([raw])
        with patch.object(inventory, "MAX_COMPONENTS", 3):
            with self.assertRaisesRegex(ValueError, "inventory component count exceeds bound"):
                inventory.merge_documents([raw])
        with patch.object(inventory, "MAX_JSON_NODES", 8):
            with self.assertRaisesRegex(ValueError, "inventory structure exceeds bound"):
                inventory.nodes(raw)
        depth = None
        for _ in range(64):
            depth = {"child": depth}
        self.assertEqual(len(inventory.nodes(depth)), 64)
        with self.assertRaisesRegex(ValueError, "inventory structure exceeds bound"):
            inventory.nodes({"child": depth})
        with self.assertRaisesRegex(ValueError, "invalid inventory object key"):
            inventory.nodes({1: "invalid"})


class InstalledRuntimeSbomReconciliation(unittest.TestCase):
    def test_exact_installed_union_reaches_the_unchanged_central_policy(self):
        merged = inventory.merge_documents([document(), document("NumPy", "2.2.0")])
        before = copy.deepcopy(merged)
        summary = {"component_count": 4, "identity_count": 2}
        central = policy(summary)
        result = inventory.reconcile(
            merged,
            [["NumPy", "2.2.0"], ["EXAMPLE__Pkg", "1.2.0"], ["example-pkg", "1.2.0"]],
            central,
        )
        central.inventory_summary.assert_called_once_with(merged)
        self.assertIs(central.inventory_summary.call_args.args[0], merged)
        self.assertIs(result["inventory"], summary)
        self.assertEqual(result["installed_package_count"], 2)
        self.assertEqual(result["catalogued_package_count"], 2)
        self.assertEqual(
            result["package_identity_sha256"],
            hashlib.sha256(b'[["example-pkg","1.2.0"],["numpy","2.2.0"]]').hexdigest(),
        )
        self.assertEqual(merged, before)
        self.assertNotIn("scientific_admission", result)

    def test_empty_individual_overlay_keeps_the_complete_nonempty_union(self):
        merged = inventory.merge_documents([empty_document(), document()])
        self.assertEqual(len(merged["components"]), 2)
        self.assertEqual(merged["components"][0]["bom-ref"], "runtime-01:package")
        result = inventory.reconcile(merged, [["Example_Pkg", "1.2.0"]], policy())
        self.assertEqual(result["installed_package_count"], 1)
        self.assertEqual(result["catalogued_package_count"], 1)

        empty = inventory.merge_documents([empty_document(), empty_document()])
        for installed in ([], [["Example_Pkg", "1.2.0"]]):
            with self.subTest(installed=installed):
                with self.assertRaisesRegex(ValueError, "invalid package count|identities differ"):
                    inventory.reconcile(empty, installed, policy())

    def test_duplicate_package_across_installations_is_preserved_but_counted_once(self):
        merged = inventory.merge_documents([document(), document()])
        self.assertEqual(len(merged["components"]), 4)
        self.assertNotEqual(merged["components"][0]["bom-ref"], merged["components"][2]["bom-ref"])
        result = inventory.reconcile(merged, [["Example_Pkg", "1.2.0"]], policy())
        self.assertEqual(result["catalogued_package_count"], 1)

    def test_missing_extra_and_version_drift_do_not_qualify(self):
        merged = inventory.merge_documents([document()])
        for installed in (
            [["Example_Pkg", "1.2.0"], ["missing-package", "1"]],
            [["different-package", "1.2.0"]],
            [["Example_Pkg", "1.2.1"]],
        ):
            with self.subTest(installed=installed):
                with self.assertRaisesRegex(ValueError, "catalogued identities differ"):
                    inventory.reconcile(merged, installed, policy())
        extra = inventory.merge_documents([document(), document("NumPy", "2.2.0")])
        with self.assertRaisesRegex(ValueError, "catalogued identities differ"):
            inventory.reconcile(extra, [["Example_Pkg", "1.2.0"]], policy())

    def test_invalid_or_conflicting_installed_identity_is_rejected(self):
        for installed in (
            [],
            [["Example_Pkg", "1.2.0"], ["example-pkg", "2"]],
            [["Example_Pkg", ""]],
            [["Example_Pkg", "1 2"]],
            [["../outside", "1"]],
            [["Example_Pkg"]],
            "Example_Pkg",
        ):
            with self.subTest(installed=installed):
                with self.assertRaises(ValueError):
                    inventory.reconcile(document(), installed, policy())
        with patch.object(inventory, "MAX_PACKAGES", 1):
            with self.assertRaisesRegex(ValueError, "invalid package count"):
                inventory.reconcile(
                    document(), [["Example_Pkg", "1.2.0"], ["NumPy", "2"]], policy()
                )

    def test_provider_purls_are_read_without_synthesizing_missing_identifiers(self):
        for purl in (None, "", "pkg:generic/Example_Pkg@1.2.0"):
            with self.subTest(purl=purl):
                raw = document()
                if purl is None:
                    del raw["components"][0]["purl"]
                else:
                    raw["components"][0]["purl"] = purl
                before = copy.deepcopy(raw)
                with self.assertRaisesRegex(ValueError, "catalogued identities differ"):
                    inventory.reconcile(raw, [["Example_Pkg", "1.2.0"]], policy())
                self.assertEqual(raw, before)

    def test_purl_version_name_and_component_must_agree(self):
        for purl in (
            "pkg:pypi/Example_Pkg",
            "pkg:pypi/Example_Pkg@2",
            "pkg:pypi/different-package@1.2.0",
            "pkg:pypi/Example%2FPkg@1.2.0",
        ):
            with self.subTest(purl=purl):
                raw = document()
                raw["components"][0]["purl"] = purl
                with self.assertRaisesRegex(
                    ValueError, "no exact version|disagrees|invalid installed"
                ):
                    inventory.reconcile(raw, [["Example_Pkg", "1.2.0"]], policy())

    def test_encoded_provider_identity_and_nested_python_components_are_reconciled(self):
        raw = document()
        raw["components"][0]["purl"] = "pkg:pypi/EXAMPLE%5FPkg@1.2.0?arch=x86_64#dist-info"
        nested = package("Nested_Pkg", "2.0+cpu")
        nested["bom-ref"] = "nested-python"
        nested["components"] = []
        nested["purl"] = "pkg:pypi/Nested%5FPkg@2.0%2Bcpu"
        raw["components"][0]["components"].append(nested)
        result = inventory.reconcile(
            raw,
            [["example-pkg", "1.2.0"], ["nested.pkg", "2.0+cpu"]],
            policy(),
        )
        self.assertEqual(result["catalogued_package_count"], 2)

    def test_central_policy_failure_propagates_without_replacement_or_mutation(self):
        raw = document()
        before = copy.deepcopy(raw)
        central = policy()
        failure = RuntimeError("synthetic central identity-policy rejection")
        central.inventory_summary.side_effect = failure
        with self.assertRaises(RuntimeError) as raised:
            inventory.reconcile(raw, [["Example_Pkg", "1.2.0"]], central)
        self.assertIs(raised.exception, failure)
        central.inventory_summary.assert_called_once_with(raw)
        self.assertEqual(raw, before)

    def test_identity_receipt_hash_is_stable_for_input_order_and_name_spelling(self):
        merged = inventory.merge_documents([document(), document("NumPy", "2.2.0")])
        first = inventory.reconcile(
            merged, [["Example_Pkg", "1.2.0"], ["NumPy", "2.2.0"]], policy()
        )
        second = inventory.reconcile(
            merged, [["numpy", "2.2.0"], ["EXAMPLE.pkg", "1.2.0"]], policy()
        )
        self.assertEqual(first["package_identity_sha256"], second["package_identity_sha256"])
        self.assertEqual(len(first["package_identity_sha256"]), 64)
        self.assertEqual(
            json.loads(json.dumps(first))["package_identity_sha256"],
            second["package_identity_sha256"],
        )


if __name__ == "__main__":
    unittest.main()
