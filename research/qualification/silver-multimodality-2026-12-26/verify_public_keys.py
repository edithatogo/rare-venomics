"""Check the keys of the 16 reviewed public tables before attaching historical results."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import receive_plan as counts

# isort: split
# The pinned reader initializes the existing projection and project import paths.
import medallion_gold as gold
from graphrag_snapshot import digest, read_record, require
from inspect_tables import fetch, sha
from public_projection import ms, source_index

# Use only column lists from the five fixed producer contracts. The three dense
# matrices and the single-cohort aggregate contain a full rectangle. CPIC has
# variable rows per workbook and deliberately has no rectangular requirement.
WORKBOOKS = 51977204997
METHYLATION = 51935104915
PROTEOMICS = 52084566052
AXES = {
    50564610729: ("dataset_id, cohort_id", "dataset_id, phenotype_id"),
    METHYLATION: ("dataset_id, source_sha256, sample_id", "dataset_id, source_sha256, probe_id"),
    51975054632: ("dataset_id, sample_id, source_column_label", "dataset_id, entrez_gene_id"),
    PROTEOMICS: ("dataset_id, sample_id", "dataset_id, peptide_id"),
    WORKBOOKS: (
        "dataset_id, edition, gene_symbol, source_sha256",
        "dataset_id, gene_symbol",
    ),
}
REVIEWED_BYTES = 171_416_865
REPORT = counts.SNAPSHOT.with_name("silver-range-check.json")


def check_keys(db, run, sizes):
    """Reject null, extra and missing keys, including count-preserving replacements."""
    samples, mapping = AXES[run]
    facts, n_samples, n_mappings = sizes[:3]
    for table, columns, expected in (
        ("sample_metadata", samples, n_samples),
        ("feature_entity_map", mapping, n_mappings),
    ):
        shape = db.execute(f"SELECT count(*), count(DISTINCT ({columns})) FROM {table}").fetchone()
        require(shape == (expected, expected), "Axis count or uniqueness")
    require(db.execute("SELECT count(*) FROM features").fetchone() == (facts,), "Features")

    # Each side has unique keys. Null or absent keys cannot survive the
    # inner joins. Every dimension row must be reached. Ordinals exist only
    # within this query and never identify a sample outside this operation.
    if run == WORKBOOKS:
        joined = db.execute("""
            WITH groups AS (
                SELECT dataset_id, edition, gene_symbol, source_sha256, count(*) AS observed,
                       count(DISTINCT source_row_index) AS unique_rows,
                       min(source_row_index) AS first_row
                FROM features GROUP BY ALL
            )
            SELECT sum(observed), count(*), count(DISTINCT (dataset_id, gene_symbol)),
                   sum(unique_rows), count(*) FILTER (row_count IS DISTINCT FROM observed
                                              OR first_row IS DISTINCT FROM 2)
            FROM groups JOIN sample_metadata USING (dataset_id, edition, gene_symbol, source_sha256)
            JOIN feature_entity_map USING (dataset_id, gene_symbol)
        """).fetchone()
        require(joined[4] == 0, "Workbook distribution")
    else:
        require(facts == n_samples * n_mappings, "Incomplete rectangle")
        if run == PROTEOMICS:
            # The mapping ID must be unique on its own. The producer join also
            # requires the family label to agree on both sides of every row.
            mapping += ", toxin_family"
        # Keep one bitmap per technical column. The largest rectangle uses
        # 17 bitmaps of 818,992 bits instead of 818,992 separate groups.
        joined = db.execute(
            f"""
            WITH s AS (SELECT {samples}, row_number() OVER () AS sample_number
                       FROM sample_metadata),
                 m AS (SELECT {mapping}, row_number() OVER () AS feature_number
                       FROM feature_entity_map),
                 coverage AS (
                   SELECT sample_number, count(*) AS observed,
                          bit_count(bitstring_agg(feature_number, 1, ?)) AS covered
                   FROM features
                   JOIN s USING ({samples})
                   JOIN m USING ({mapping})
                   GROUP BY sample_number
                 )
            SELECT sum(observed), count(*), min(covered), sum(covered)
            FROM coverage
            """,
            [n_mappings],
        ).fetchone()
    require(joined[:4] == (facts, n_samples, n_mappings, facts), "Key coverage or duplicate")
    return {
        "joined_rows": joined[0],
        "sample_metadata_keys": joined[1],
        "feature_map_keys": joined[2],
        "distinct_observation_keys": joined[3],
        "grain": "workbook_rows" if run == WORKBOOKS else "complete_rectangle",
    }


def receive_group(folder, run, group, versions):
    """Download into a fresh per-publication directory and check every digest before decoding."""
    _, parquet, duckdb = versions
    sizes = tuple(rows for rows, _ in counts.TABLES[run])
    names = counts.NAMES[: len(sizes)]
    require(tuple(sorted(group)) == tuple(sorted(names)), "Unexpected object family")
    attempts = {}
    for name in names:
        revision, obj = group[name]
        path = folder / f"{name}.parquet"
        attempts[name] = fetch(obj, revision, path)
        require(
            path.is_file()
            and not path.is_symlink()
            and path.stat().st_size == obj["size_bytes"]
            and sha(path) == obj["sha256"],
            "Object identity",
        )
    if run == METHYLATION:
        expected = source_index(ms.plan())
        observed = parquet.read_table(folder / "source_index.parquet")
        require(
            observed.num_rows == sizes[3] and expected.equals(observed),
            "Factual source index",
        )
    config = {
        "threads": 2,
        "memory_limit": "1GB",
        # Stream facts through the two dimension lookups in SQL order.
        # Joining the axes first can materialize a second full rectangle.
        "disabled_optimizers": "join_order,build_side_probe_side",
        "temp_directory": str(folder / "spill"),
        "max_temp_directory_size": "2GB",
        "autoload_known_extensions": False,
        "autoinstall_known_extensions": False,
    }
    with duckdb.connect(config=config) as db:
        for name in counts.NAMES[:3]:
            db.read_parquet(str(folder / f"{name}.parquet")).create_view(name)
        result = check_keys(db, run, sizes)
    return {
        "publication_run_id": run,
        "objects": len(group),
        "bytes_verified": sum(obj["size_bytes"] for _, obj in group.values()),
        "fetch_attempts": attempts,
        "factual_index_rows": sizes[3] if run == METHYLATION else 0,
        **result,
    }


def receiving_set(graph, observation, revision):
    """Bind the prior graph and exact count receipt before any network requests."""
    selection = counts.selected(graph)
    lineage, _ = gold.silver_lineage(graph, observation, revision)
    require(len(lineage) == len(selection) == 16, "Expected sixteen public tables")
    require(sum(x["size_bytes"] for _, _, x in selection) == REVIEWED_BYTES, "Byte cap")
    groups = {run: {} for run in AXES}
    for run, uri, obj in selection:
        name = Path(obj["path_in_repo"]).stem
        require(name not in groups[run], "Repeated table")
        groups[run][name] = (uri.split("@", 1)[1].split("/", 1)[0], obj)
    return groups


def context():
    counts.hosted()
    require(
        os.environ["GITHUB_REPOSITORY"] == "edithatogo/rare-venomics"
        and os.environ["GITHUB_REF"] == "refs/heads/main"
        and os.environ["GITHUB_REF_PROTECTED"] == "true"
        and os.environ["GITHUB_EVENT_NAME"] in ("schedule", "workflow_dispatch"),
        "Protected main required",
    )
    revision = os.environ["GITHUB_SHA"]
    require(
        re.fullmatch(r"[0-9a-f]{40}", revision) is not None
        and revision == subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "Checkout differs",
    )
    ids = [os.environ[k] for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")]
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", i) for i in ids), "Run identity")
    return revision, int(ids[0]), int(ids[1])


def check():
    revision, run_id, attempt = context()
    graph = read_record(counts.SNAPSHOT)
    observation = read_record(REPORT)
    groups = receiving_set(graph, observation, revision)
    versions = counts.gs.projection_libraries()
    results = []
    for run, group in sorted(groups.items()):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as tmp:
            results.append(receive_group(Path(tmp), run, group, versions))
    return {
        "schema_version": 1,
        "source_revision": revision,
        "workflow_run_id": run_id,
        "attempt": attempt,
        "snapshot_id": graph["snapshot_id"],
        "input_graph_rev": observation["input_graph_rev"],
        "range_check_sha256": digest(observation),
        "selection_sha256": counts.ALLOWLIST,
        "verified": True,
        "publications": results,
        "pyarrow": versions[0].__version__,
        "duckdb": versions[2].__version__,
        "scope": "public_table_integrity_and_key_coverage",
        "participant_measurements": False,
        "cross_publication_linkage": False,
        "scientific_admission": False,
    }


def main():
    try:
        result = check()
    except Exception as exc:
        # External clients and database errors can include URLs or individual values.
        print(json.dumps({"verified": False, "failure_type": type(exc).__name__}))
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
