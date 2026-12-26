"""Bounded shape check against public, immutable files. Never emit cells or labels."""

from __future__ import annotations

import collections
import csv
import json
import math
import os
import re
import sys
import time
import urllib.request
import zlib
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_url

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tools/hf-release")]

import methylation_silver as ms  # noqa: E402
import publisher  # noqa: E402

# Only these constant categories may be retained in a shape receipt.
TAGS = (
    ("empty", r"^$"),
    ("probe", r"^(?:id|id.ref|name|probe.?id|ilmnid|targetid|cpg|cpg_sites|probe|row.names|cgid)$"),
    (
        "annotation",
        r"^(?:mapinfo|gene|chromosome|chrom|chr|position|coordinate|pos|strand|start|end)$",
    ),
    ("detection", r"detect|det[._-]?p|p[._ -]?val|(?:^|[._ ])p$"),
    ("beta", r"beta|bval"),
    ("unmeth", r"unmeth|un_meth|(?:^|[._ ])u$"),
    ("meth", r"methylat|(?:^|[._ ])meth|(?:^|[._ ])m$"),
    ("signal_a", r"signal[._ -]?a|(?:^|[._ ])a$"),
    ("signal_b", r"signal[._ -]?b|(?:^|[._ ])b$"),
    ("value", r"(?:^|[._ ])value$"),
    ("intensity", r"signal|inten|green|red(?:$|[._ ])"),
    ("geo", r"^GSM[0-9]+$"),
    ("array", r"R[0-9]{2}C[0-9]{2}"),
    ("number", r"^[0-9]+$"),
)


def category(label):
    return next(
        (name for name, pattern in TAGS if re.search(pattern, label.strip(), re.I)), "other"
    )


def kind(value):
    if value.strip().upper() in {"", "NA", "NULL", "NAN", "N/A", "#N/A", "."}:
        return "missing"
    if re.fullmatch(r"(?:cg|ch|rs|uk|nv)[A-Za-z0-9_.:-]+", value, re.I):
        return "probe"
    try:
        return "numeric" if math.isfinite(float(value)) else "nonfinite"
    except ValueError:
        return "text"


def shape(data):
    # This reads a partial gzip member. It cannot prove a full-file identity.
    block = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(data, 2**21)
    lines = block.decode("utf-8-sig", errors="replace").splitlines()[:-1]
    if len(lines) < 2:
        raise ValueError("Incomplete header")
    sep = max(("\t", ",", ";"), key=lines[0].count)
    labels, row = list(csv.reader(lines[:2], delimiter=sep, strict=True))
    if len(labels) < 2 or len(row) < 2:
        raise ValueError("Unsupported delimiter")
    roles = [category(x) for x in labels]
    probes = [kind(x) for x in row]
    return {
        "delimiter": {"\t": "tab", ",": "comma", ";": "semicolon"}[sep],
        "columns": len(labels),
        "unique_labels": len(set(labels)),
        "cells": len(row),
        "layout": roles[:12],
        "middle": roles[len(roles) // 2 - 1 : len(roles) // 2 + 3],
        "tail": roles[-4:],
        "roles": dict(collections.Counter(roles)),
        "cell_types": dict(collections.Counter(probes)),
        "leading_types": probes[:6],
        "geo_tokens": sum(bool(re.search(r"\bGSM\d+\b", x)) for x in labels),
        "paired_labels": len(labels) > 1 and len(labels) % 2 == 1 and labels[1::2] == labels[2::2],
    }


def prefix(url, size, limit=512 * 1024):
    count = min(limit, size)
    request = urllib.request.Request(
        url, headers={"Range": f"bytes=0-{count - 1}", "Accept-Encoding": "identity"}
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        if (
            response.status != 206
            or response.headers.get("Content-Range") != f"bytes 0-{count - 1}/{size}"
            or response.headers.get("Content-Encoding", "identity") != "identity"
        ):
            raise ValueError("Unexpected range response")
        data = response.read(count + 1)
        if len(data) != count:
            raise ValueError("Unexpected prefix size")
        return data


def verify_metadata(matrices, revision):
    api = HfApi(token=False)
    files = [
        publisher.Payload(s["path_in_repo"], b"", s["size_bytes"], s["sha256"], None)
        for s in matrices
    ]
    publisher.verify_remote(api, ms.HUB, revision, files)


def source_url(item, revision):
    return hf_hub_url(
        ms.HUB,
        item["path_in_repo"],
        repo_type="dataset",
        revision=revision,
        endpoint="https://huggingface.co",
    )


def hosted():
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("GITHUB_REPOSITORY_ID") != "1467227964"
    ):
        raise ValueError("Requires a standard repository-hosted workflow")


def survey():
    hosted()
    plan = ms.plan()
    revision = plan["hub_revision"]
    matrices = [s for s in plan["objects"] if s["format"] == "array_matrix"]
    verify_metadata(matrices, revision)
    output = {}
    for item in matrices:
        for attempt in range(3):
            try:
                data = prefix(source_url(item, revision), item["size_bytes"])
                output[item["filename"]] = {"prefix_bytes": len(data), **shape(data)}
                break
            except Exception as exc:
                # Never render exception text, HTTP redirects, sample labels or source cells.
                output[item["filename"]] = {"failure": type(exc).__name__}
                if attempt < 2:
                    time.sleep(2**attempt)
    print(
        json.dumps(
            {
                "source_revision": os.environ["GITHUB_SHA"],
                "hub_revision": revision,
                "tier": "metadata_and_prefix_only",
                "tables": output,
                "publication_verified": False,
                "scientific_admission": False,
            },
            sort_keys=True,
        )
    )
    return int(any("failure" in entry for entry in output.values()))


if __name__ == "__main__":
    try:
        sys.exit(survey())
    except Exception as exc:
        sys.exit("Shape check failed: " + type(exc).__name__)
