"""Create a declared scientific projection of the exact public code record."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    original = args.source.read_bytes()
    expected = "60370d48968817f13f65b7a240c855acec7d832897aa58662ee260b7c71658c0"
    if len(original) != 3904 or hashlib.sha256(original).hexdigest() != expected:
        raise ValueError("source differs from the reviewed record")
    source = json.loads(original)
    metadata = source["metadata"]
    result = {
        "schema_version": 1,
        "representation": "Derived scientific provenance projection; not original response bytes.",
        "source_url": "https://zenodo.org/api/records/13926742",
        "original_size_bytes": len(original),
        "original_sha256": expected,
        "original_retained_privately_unchanged": True,
        "retained_fields": ["record identity", "DOI", "created/updated", "title",
                            "credited creators", "access right", "licence", "resource type",
                            "exact file name, URL, size and provider checksum"],
        "omitted_fields": ["account-owner identifiers", "usage statistics", "service links",
                           "other API implementation metadata"],
        "record_id": source["id"],
        "doi": source["doi"],
        "created": source["created"],
        "updated": source["updated"],
        "title": metadata["title"],
        "creators": [{key: value for key, value in creator.items()
                      if key in {"name", "orcid", "affiliation"}}
                     for creator in metadata.get("creators", [])],
        "access_right": metadata["access_right"],
        "license": metadata["license"],
        "resource_type": metadata["resource_type"],
        "files": [{"name": item["key"], "size_bytes": item["size"],
                   "provider_checksum": item["checksum"], "source_url": item["links"]["self"]}
                  for item in source["files"]],
        "projector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
