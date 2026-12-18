"""Receive a reviewed Searchright snapshot through the existing Hub publisher."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import publisher as pub

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import searchright_catalogue_receive as receiver  # noqa: E402

if TYPE_CHECKING:
    from huggingface_hub import HfApi

PROFILE = "research/registries/searchright-catalogue-profile.json"
SOURCE_REPOSITORY = "https://github.com/edithatogo/rare-venomics"
CODE_PATHS = [
    PROFILE,
    receiver.COLLECTION_PATH,
    "scripts/searchright_catalogue_receive.py",
    "scripts/experiment_pipeline.py",
    "tools/hf-release/catalogue.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/workflows/catalogue-source-refresh.yml",
    ".github/workflows/publish-hf.yml",
]


def assert_catalogue_checkout(root: Path, source_revision: str) -> None:
    """Bind the adapter and its fixed inputs without altering the frozen publisher."""
    root = root.resolve()
    receiver.sha(source_revision, 40)
    if root != ROOT.resolve():
        raise pub.ReleaseError("publication code must belong to the reviewed checkout")
    for name in CODE_PATHS:
        if not pub.local_path(root, name).is_file():
            raise pub.ReleaseError("reviewed catalogue input is not a regular file")
    for module, name in (
        (pub, "tools/hf-release/publisher.py"),
        (receiver, "scripts/searchright_catalogue_receive.py"),
    ):
        location = module.__file__
        if location is None or Path(location).resolve() != pub.local_path(root, name):
            raise pub.ReleaseError("imported publication code is outside the reviewed checkout")
    actual = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != source_revision:
        raise pub.ReleaseError("reviewed source revision differs from checkout")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE_PATHS],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    changed = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--", *CODE_PATHS], text=True
    )
    if changed:
        raise pub.ReleaseError("reviewed catalogue inputs have uncommitted changes")
    subprocess.run(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"], check=True)


def validate_bundle(
    root: Path, bundle: Path, source_revision: str
) -> tuple[pub.Manifest, list[pub.Payload]]:
    """Recompute every publishable byte from the exact reviewed selection rules."""
    root = root.resolve()
    bundle = bundle.absolute()
    if bundle.resolve(strict=True) != bundle or not bundle.is_dir():
        raise pub.ReleaseError("catalogue bundle must be a regular unlinked directory")
    expected_names = {*receiver.OUTPUTS, "manifest.json"}
    if {path.name for path in bundle.iterdir()} != expected_names:
        raise pub.ReleaseError("catalogue bundle inventory differs")
    for name in expected_names:
        path = pub.local_path(bundle, name)
        if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
            raise pub.ReleaseError("catalogue bundle member is absent or oversized")
    profile_path = pub.local_path(root, PROFILE)
    profile, _ = receiver.load(profile_path)
    producer_revision = receiver.text(profile["producer_revision"])
    export_path = bundle / "source-export.json"
    export_digest = hashlib.sha256(export_path.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="catalogue-receive-") as work:
        regenerated = Path(work) / "bundle"
        receiver.receive(
            export_path,
            export_digest,
            producer_revision,
            profile_path,
            source_revision,
            regenerated,
            repository_root=root,
        )
        for name in expected_names:
            if (bundle / name).read_bytes() != (regenerated / name).read_bytes():
                raise pub.ReleaseError("catalogue bundle differs from deterministic receiving")
    raw = (bundle / "manifest.json").read_bytes()
    manifest = pub.read_manifest(raw)
    payloads = pub.prepare(manifest, raw, bundle, bundle, False, source_revision)
    return manifest, payloads


def publish_catalogue(
    root: Path,
    bundle: Path,
    source_revision: str,
    upload: bool,
    api: HfApi | None = None,
    receipt: dict[str, object] | None = None,
) -> dict[str, object]:
    """Dry-run by default; approved uploads use the original parent-CAS publisher."""
    manifest, payloads = validate_bundle(root, bundle, source_revision)
    receipt = receipt if receipt is not None else {}
    receipt.update(
        {
            "schema_version": 1,
            "status": "dry_run_verified",
            "role": "discovery_catalogue",
            "release_id": manifest["release_id"],
            "source_repository": SOURCE_REPOSITORY,
            "publisher_source_repository": manifest.get("source_repository", pub.REPOSITORY),
            "source_revision": source_revision,
            "scientific_admission": False,
            "objects": [
                {"path_in_repo": p.path_in_repo, "sha256": p.sha256, "size_bytes": p.size_bytes}
                for p in payloads
            ],
        }
    )
    if upload:
        assert_catalogue_checkout(root, source_revision)
        export, _ = receiver.load(bundle / "source-export.json", max_bytes=receiver.MAX_EXPORT)
        sources = [receiver.mapping(item) for item in receiver.sequence(export["sources"])]
        if not any(source["status"] == "complete" for source in sources):
            raise pub.ReleaseError("publication requires at least one complete source")
        for source in sources:
            if source["receipt"] is not None:
                evidence = receiver.mapping(source["receipt"])
                if evidence["execution_mode"] != "live":
                    raise pub.ReleaseError("fixture and replay collection is not live publication")
        if api is None:
            from huggingface_hub import HfApi

            api = HfApi()
        # The target already exists; no overwrite, visibility change, or second uploader.
        receipt["status"] = "publication_started"
        pub.publish(api, manifest, payloads, receipt, no_overwrite=True)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    destination = args.receipt.absolute()
    if (
        destination.is_symlink()
        or destination.resolve() != destination
        or destination.is_relative_to(args.root.resolve())
        or destination.is_relative_to(args.bundle.resolve())
    ):
        parser.error("receipt must be an unlinked path outside the checkout and bundle")
    receipt: dict[str, object] = {"schema_version": 1, "status": "failed"}
    try:
        receipt = publish_catalogue(
            args.root, args.bundle, args.source_revision, args.upload, receipt=receipt
        )
        return 0
    except Exception as exc:
        # Preserve a bounded failure without leaking external source payloads.
        receipt["error_type"] = type(exc).__name__
        receipt["status"] = "failed"
        return 1
    finally:
        pub.write_receipt(args.receipt, receipt)
        print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
