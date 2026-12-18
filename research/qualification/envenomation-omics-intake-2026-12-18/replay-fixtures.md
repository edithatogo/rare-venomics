# Historical source context for replay fixtures

The envenomation intake appends a source-only release to the current pipeline
and disposition registries. The existing study graph binds earlier versions
of both complete files. Testing that historical graph against the changed
working tree correctly rejects its stale source context.

This maintenance repair retains the original public registry bytes and
materializes them at their original logical paths in an explicit temporary
source root. Production source readers and their checksum checks are
unchanged. Current-source execution still requires evidence matching its
actual inputs. The historical fixture neither admits the new release to a
study nor refreshes an inventory, analysis, acceptance or scientific freeze.

## Retained evidence

The [snapshot index](source-snapshots/index.json) records paths, sizes and
SHA-256 identities. Both registry hashes are the existing pins in
`research/study-evidence/studies.json`, whose source revision is:

`9a413a35018c212f81311da93100ec1ed6fc70bf`

The two snapshots retain exact original bytes:

| Logical registry | Bytes |
| --- | ---: |
| `research/experiments/pipeline.json` | 33,850 |
| `research/experiments/source-dispositions.json` | 102,741 |

The original graph-source test is also retained with a `.py.txt` suffix in
the snapshot subtree. Its Git blob matches the test at receiving revision
`174b30aaa408dcf2921fdd586852ea1c31423a24`. Its original content remains
historical implementation evidence; the current test adds explicit replay
context and rejection controls. The text snapshot is not executable code.

The original study plan, graph, output bundle and qualification receipts
remain intact. No historical evidence hash is updated to claim that new
inputs were present during the original acceptance.

## Fixture behavior

`scripts/tests/historical_source_fixture.py` provides
`copy_historical_sources(repository, destination, paths,
expected_sha256=pins)`. The destination must be fresh or empty.

Only the two exact pairs of logical registry path and original SHA-256
select archived bytes. Other paths come from the current checkout and are
checked against any explicitly supplied pin. Missing, altered or linked
snapshots reject. A failed snapshot check never falls back to current
registry bytes. All selected bytes are checked before destination files are
written, and existing destination files cannot be overwritten.

The helper accepts explicitly named `.github` workflow inputs using the
same regular-file checks beneath that directory. It copies no Git metadata,
fetches no network data and patches no production methods. A test that needs
real Git history must establish its separate temporary Git context.

The graph-source fixture uses all eighteen original evidence pins and the
unchanged study plan. Its positive control compares the rebuilt graph with
the committed graph and invokes the actual graph validator. Its paired
negative control substitutes each current registry into that historical
context and requires both production readers to reject. Existing rights,
catalogue, identity and immutable-read-back rejection tests remain active.

## Explicit offline replay

Run from the repository root. Materialize the historical input context:

```sh
PYTHONPATH=scripts:scripts/tests \
  uv run --project tools/hf-release --frozen --python 3.15.2 \
  python - <<'PY'
import json
from pathlib import Path
from historical_source_fixture import copy_historical_sources

repository = Path.cwd()
plan_path = "research/study-evidence/studies.json"
plan = json.loads((repository / plan_path).read_bytes())
pins = {item["path"]: item["sha256"] for item in plan["evidence"]}
copy_historical_sources(
    repository,
    repository / "artifacts/study-evidence/historical-v1-source",
    [plan_path, *pins],
    expected_sha256=pins,
)
PY
```

Use the existing `--root` option to bootstrap from that explicit context:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/study_evidence_graph.py --bootstrap-public \
  --root artifacts/study-evidence/historical-v1-source \
  --out artifacts/study-evidence/historical-v1-bootstrap
```

Replay the committed graph against the same historical context:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/study_evidence_graph.py \
  --graph research/study-evidence/v1/graph.json \
  --root artifacts/study-evidence/historical-v1-source \
  --out artifacts/study-evidence/historical-v1-replay
```

Both output directories must be new. Exit 2 means completed diagnostics
with the original explicit holds; it confers no scientific admission. The
entire bundle can be compared while its bound production implementations
remain unchanged:

```sh
diff -r research/study-evidence/v1 \
  artifacts/study-evidence/historical-v1-bootstrap
diff -r research/study-evidence/v1 \
  artifacts/study-evidence/historical-v1-replay
```

If a later implementation changes, retain its actual code bindings and
report any differences. Do not edit the original bundle to erase them.
