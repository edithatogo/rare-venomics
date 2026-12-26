"""Check received Silver tables against the independently reproduced PR 484 identities."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import methylation_silver as ms
from cohort_input_inventory import same

REFERENCE = Path(__file__).with_name("verified-matrices.json")
REFERENCE_SHA256 = "4023e74b45a3ac8097af274067aac1e974c47b10b03d457d85a0e8b208fd7c4a"
VARYING = {"attempts", "elapsed_ms", "free_bytes_before", "free_bytes_after"}


def compare(current, reference):
    """Compare all stable fields by source digest, keeping a public hold independent."""
    expected = {r["source_sha256"]: r for r in reference}
    for row in current:
        old = expected.pop(row["source_sha256"], None)
        if not old:
            raise ValueError("Repeated or unknown matrix")
        if row["source_sha256"] == ms.PUBLIC_SOURCE and row["public_preflight"] == {
            "status": "held"
        }:
            old = old | {"public_preflight": {"status": "held"}}
        if not same(
            {k: v for k, v in row.items() if k not in VARYING},
            {k: v for k, v in old.items() if k not in VARYING},
        ):
            raise ValueError("Matrix differs from the verified Silver conversion")
    if expected:
        raise ValueError("Incomplete matrix replay")


def check_replay(folder, encoded):
    """Run after ms.receive has checked same-run identity, completeness and types."""
    refs = ms.handoff(ms.plan(), encoded)
    proof = json.loads(ms.pinned(REFERENCE, REFERENCE_SHA256), object_pairs_hook=ms.unique)
    for packet in proof["shards"]:
        earlier = packet["receipt"]
        shard = earlier["shard"]
        _, digest = refs[shard]
        data = ms.pinned(folder / f"methylation-{shard}.json", digest)
        current = json.loads(data, object_pairs_hook=ms.unique)
        compare(current["tables"], earlier["tables"])


if __name__ == "__main__":
    check_replay(Path(sys.argv[1]), os.environ["METHYLATION_ARTIFACTS"])
