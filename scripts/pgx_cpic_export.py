#!/usr/bin/env python3
"""Measure one public CPIC distribution as opaque bytes. Never execute SQL."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import zlib

# v1.61.0 at the exact URL recorded in the existing change-history manifest.
COMPRESSED_BYTES = 3_862_754
MAX_EXPANDED = 128 * 1024 * 1024


def inspect_export(raw: bytes) -> dict[str, int | str | bool]:
    if len(raw) != COMPRESSED_BYTES:
        raise ValueError("unexpected database export size")
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    decoded = stream.decompress(raw, MAX_EXPANDED + 1)
    if len(decoded) > MAX_EXPANDED or not stream.eof or stream.unused_data:
        raise ValueError("expected one bounded, complete gzip stream")
    if (
        b"-- PostgreSQL database dump\n" not in decoded[:4096]
        or b"-- PostgreSQL database dump complete\n" not in decoded[-4096:]
    ):
        raise ValueError("missing export envelope")
    copies = len(re.findall(rb"(?m)^COPY [^\r\n]+ FROM stdin;$", decoded))
    inserts = decoded.count(b"\nINSERT INTO ")
    if not (copies or inserts) or copies != decoded.count(b"\n\\.\n"):
        raise ValueError("missing or inconsistent data section markers")
    # Aggregate indicators only. These are neither parsed records nor clearance.
    return {
        "schema_version": 1,
        "status": "observed_pending_review",
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "expanded_bytes": len(decoded),
        "expanded_sha256": hashlib.sha256(decoded).hexdigest(),
        "copy_sections": copies,
        "insert_markers": inserts,
        "definition_markers": decoded.count(b"\nCREATE "),
        "at_signs": decoded.count(b"@"),
        "publication": False,
        "scientific_admission": False,
        "sql_executed": False,
    }


if __name__ == "__main__":
    print(json.dumps(inspect_export(sys.stdin.buffer.read(COMPRESSED_BYTES + 1)), sort_keys=True))
