# Frozen venomics / VIT dependency review

Independent reviewer: `/root/requalification_dependency_review`.

Reviewed main: `d7aa49126004b4923cb9938175731fd422752b6d`; tree
`35250fd720a347af41027d0d39874c1411eb0232`.

## Decision

The existing mismatches are a bounded launch and public transport dependency
change. No scientific method, source selection, protocol, numerical
implementation, complete output family or public artifact boundary changed
between either successful original execution and the reviewed main. This
establishes the scope of a requalification; it does not itself admit
current-main execution. The exact-hash failure is correct until an independently
reviewed, append-only qualification binds the changed dependencies and actual
receiving-main replay evidence.

This review made no repository or GitHub writes, workflow dispatches, data
acquisitions or scientific replays. It read the Conductor policies, inspected
immutable Git objects, compared AST/source and lock records, verified committed
historical output bytes, and made read-only GitHub observations. Scratch
evidence writes are confined to this directory. Engineering and actual runtime
acceptance remain separate.

## Original qualification identities

- **Lane:** first_results

  **Successful original source:** `17750903c36273f475dd6110828d04b346dcd98e`

  **Original N1 revision:** `ffc248ac7bd32b1d33c54a4e9ee85fe1ad3738d3`

  **Freeze SHA-256:**
  `0e27a53c9466e114618d4c80fed246c1d04dec0ac771f14a15e20812bcf3f98a`

- **Lane:** vit

  **Successful original source:** `768335fe6474e935ce1ab3e185dafd4bc4c64a6f`

  **Original N1 revision:** `de6fec78eaeb24da8d2e4dc916df235b82d74ff3`

  **Freeze SHA-256:**
  `24b6b45d3a0c50900d7d7f538e2466d37ce5129664a3458d262bdedf61f4c016`

Both freeze files are byte-identical to their original successful execution
sources. All 33 first-results and all 30 VIT code/evidence entries matched at
those original sources. All three first-results protocols and the VIT protocol
still equal their frozen SHA-256 and the historical N1 bytes. Every source
manifest remains unchanged. Both lanes retain immutable Hub revision
`5d6bc611a16e39b061c670f60611a05a3b187afe`.

## Complete current mismatch matrix

- **Lane:** first_results

  **Path:** `.github/workflows/venomics-first-results.yml`

  **Frozen SHA-256:**
  `ff3d89748fad77ea9e68a56d335b3f8b1376310b738445649d93886f9ae1863e`

  **Current SHA-256:**
  `e02b79495d4774570d3cac23474f7297453e2d8c69d47c72c7e77b74a3ae79a1`

- **Lane:** first_results

  **Path:** `tools/hf-release/publisher.py`

  **Frozen SHA-256:**
  `090fea7cf335b68a042c7aeb127ce7576d5a6d4e2cff7f54a5458bd01018a751`

  **Current SHA-256:**
  `de9deceeaa26ad93d324f4f799741f376ddf6f34ba997d8c9483bdd416bc68d1`

- **Lane:** first_results

  **Path:** `tools/hf-release/pyproject.toml`

  **Frozen SHA-256:**
  `e5eb1600387118869f6a60fa19ec3be591acb65d03eb053a3cc0af4dcf8a8c47`

  **Current SHA-256:**
  `59c022ff4d93b85c4a157097cf0a64dc5ae47958ea190c2dbae0ef6192ace972`

- **Lane:** first_results

  **Path:** `tools/hf-release/uv.lock`

  **Frozen SHA-256:**
  `eff88a13687236d03614d7c3288b67850b4cd3a560b8a8c2dd89a328c86d996a`

  **Current SHA-256:**
  `6e9c6f966a18efb881e3a7768bf5b64fd0f98e5e50fa3f583cc1a2eb8d8df233`

- **Lane:** vit

  **Path:** `.github/workflows/venomics-vit-results.yml`

  **Frozen SHA-256:**
  `6a746d03585b0dab6e911748617354a1313aea7a72bb24aea20b6a466e51fe6d`

  **Current SHA-256:**
  `95b5cec32eb95af21e94cb4d0dd189ca6cd5c6f8652f35741054e744f5931b37`

- **Lane:** vit

  **Path:** `tools/hf-release/publisher.py`

  **Frozen SHA-256:**
  `6b5ed58dad428184a4a4867ee23fc93fee8edaabdc5704043c6a308ffd1ccbbe`

  **Current SHA-256:**
  `de9deceeaa26ad93d324f4f799741f376ddf6f34ba997d8c9483bdd416bc68d1`

- **Lane:** vit

  **Path:** `tools/hf-release/pyproject.toml`

  **Frozen SHA-256:**
  `e5eb1600387118869f6a60fa19ec3be591acb65d03eb053a3cc0af4dcf8a8c47`

  **Current SHA-256:**
  `59c022ff4d93b85c4a157097cf0a64dc5ae47958ea190c2dbae0ef6192ace972`

- **Lane:** vit

  **Path:** `tools/hf-release/uv.lock`

  **Frozen SHA-256:**
  `eff88a13687236d03614d7c3288b67850b4cd3a560b8a8c2dd89a328c86d996a`

  **Current SHA-256:**
  `6e9c6f966a18efb881e3a7768bf5b64fd0f98e5e50fa3f583cc1a2eb8d8df233`

Every other bound code/evidence file still matches. The complete matrix,
original-source comparisons, Git blob identities, historical commits and
per-file diff paths are in `bindings.json`; the eight `.diff` files retain all
changes without filtering.

## Change classification

### Scientific workflows

Each complete workflow diff consists of one literal change: `uv` version
`0.13.13` to `0.13.15`, received in PR #259 at
`b6055f7859db813c95a4f132f7688c3418b8bdf8`. Exact replacement of that literal
reproduces the entire current file. All pinned action SHAs, Ubuntu runner,
CPython 3.15.2, frozen project invocation, fixed consumer commands, source/ref
restrictions, Strict CI prerequisite, read-only GitHub permissions, triggers,
concurrency, artifact paths, failure handling and 30-day retention are
unchanged.

This is launch/environment drift. It can affect environment installation and
execution and therefore needs an actual current-run receipt, but it introduces
no method, selection or reporting change.

### Publisher and import closure

The first-results publisher delta adds 1 URL to `ZENODO_SOURCES` and 96 URLs to
`REVIEWED_DATA_SOURCES`. The VIT delta adds 1 and 5 respectively. No existing
allowlist entry is removed or reordered. The full module AST, after removing
only those two literal assignments, is identical to each original execution
source. Every class and function source segment is byte-identical.

Runtime top-level imports remain standard library only. `HfApi` is under
`TYPE_CHECKING`; the actual `huggingface_hub` import occurs inside the unchanged
`public_download` function. The guarded `main()` is not executed on import. The
changed assignments contain only literal strings, so there is no new import-time
behavior.

The runners call only `publisher.public_download` for these inputs. That
function calls `hf_hub_download` with fixed repository, dataset type, immutable
revision and `token=False`. It does not read either changed allowlist. The added
original-source URLs serve the separate publication/acquisition route and cannot
add inputs to these frozen consumers. Fixed manifest selection, size/SHA-256
readback and output projection remain unchanged.

### Package dependency changes after PR #259

PR #264 at `cac228deb8557f4e65753d14de4d4e887ace5fbe` subsequently upgrades
`httpx2[socks]` from 2.16.2 to 2.18.1. The lock upgrades `httpx2` and transitive
`httpcore2` to 2.18.1, updates their exact package artifacts/hashes and updates
the project metadata constraint. All other lock package records and lock-level
metadata are unchanged; the package set is unchanged. The `huggingface-hub`
package remains exactly 2.4.0 with identical artifacts and metadata.

This later dependency update is part of present-main requalification. Qualifying
only the PR #259 launcher version would leave current main unqualified. It
affects the actual Hub download transport because `huggingface-hub` depends on
`httpx2`; it is not used for numerical calculation in the frozen consumers. No
claim about upstream transport equivalence is inferred from version numbers:
actual immutable readback is required.

## Historical executions and output baseline

Read-only GitHub observation: 2026-12-14 13:47:50 UTC.

- **Lane:** First results

  **Scientific run:**
  [48696921838](https://github.com/edithatogo/rare-venomics/actions/runs/48696921838)

  **Strict CI run:**
  [48696921855](https://github.com/edithatogo/rare-venomics/actions/runs/48696921855)

  **Artifact ID:** 16479199845

  **Artifact SHA-256:**
  `9491365e656764644fd8b6ad7938d7d28f77826190c469f07a4993571d9f4c5c`

- **Lane:** VIT

  **Scientific run:**
  [48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213)

  **Strict CI run:**
  [48780946121](https://github.com/edithatogo/rare-venomics/actions/runs/48780946121)

  **Artifact ID:** 16521272176

  **Artifact SHA-256:**
  `a9522dbdd85fb773e60a604739205776b80971632e07555460d964762261a743`

GitHub reports all four runs completed successfully on main at their recorded
exact source revisions. Both artifacts are unexpired; their API digests and
sizes agree with committed provenance. The separate scope reviewer obtained both
historical ZIPs. This reviewer independently checked both full archive sizes and
SHA-256 against the live API metadata, ran ZIP CRC validation, and compared
every selected scientific output byte with the committed baseline and original
execution receipt. Compressed committed CSVs were decompressed for comparison.
Both archives and all eight selected scientific outputs matched exactly. No
archive was extracted into the source tree.

The fixed inputs also match the original execution receipt exactly: 20
first-results objects totaling 10,510,423 bytes and 3 VIT objects totaling
8,894,330 bytes. The local AIHW projection is separately frozen and unchanged.
`input-output-bindings.json` records every original input tuple, the exact
original outputs, their stored payload paths and decompressed identities.

- **Lane:** first_results

  **Scientific output:** `bothrops/results.json`

  **Original size (bytes):** 40,371

  **Required SHA-256:**
  `33d7aebf0033b94e9e4ed577907ad87da99b390a9fdac9ee7061da0081c3f7b1`

- **Lane:** first_results

  **Scientific output:** `t06/excluded-features.csv`

  **Original size (bytes):** 1,985,043

  **Required SHA-256:**
  `fc7f3f9624dff50d0d84964c40a1f17af40eef5a5d6c5861388a3c14798bc1b5`

- **Lane:** first_results

  **Scientific output:** `t06/feature-response.csv`

  **Original size (bytes):** 12,266,170

  **Required SHA-256:**
  `7df6111b0a47427cf42689a2db63ed971e064f524006b473c96e1b0c0ffe7d81`

- **Lane:** first_results

  **Scientific output:** `t06/receipt.json`

  **Original size (bytes):** 6,602

  **Required SHA-256:**
  `6e5188c0f711b57498333e1d034990e0c71e3685c8cc94a9132ec4d3c52ad9f6`

- **Lane:** first_results

  **Scientific output:** `v01/results.json`

  **Original size (bytes):** 25,453

  **Required SHA-256:**
  `9015d19bc0749ce5db4a02915fe3973ea16d481e4c46ae6b7304f58b49d6b4ec`

- **Lane:** vit

  **Scientific output:** `excluded-features.csv`

  **Original size (bytes):** 19

  **Required SHA-256:**
  `50afe534fa56f73b3055806c7616deb22d74d05657674cae4a22ae7190dc5b9d`

- **Lane:** vit

  **Scientific output:** `feature-response.csv`

  **Original size (bytes):** 3,738,047

  **Required SHA-256:**
  `a8880524e1ab82aa7c47324e62f8702307be7a2b4c531a33b429b9403480c9a1`

- **Lane:** vit

  **Scientific output:** `receipt.json`

  **Original size (bytes):** 2,828

  **Required SHA-256:**
  `990234485e9f17de0ebdcbf9501d391292dcd4f862e04c3a9427c345ff5661d1`

## Minimum actual requalification evidence

1. Preserve the original freezes, N1 files, original execution/gate receipts,
  published payloads and historical scientific reviews. Add the reviewed
  dependency/launcher qualification as a new record. It must bind the original
  freeze and successful source, exact current dependency hashes, current
  wrapper/qualification implementation, fixed inputs, baseline outputs and
  independent review. It cannot act as a generic exception for subsequent
  changes.
2. Complete the normal exact-candidate installed native-hook and hosted Strict
  gates, including the existing focused synthetic numerical and orchestration
  tests. Changes to the qualification mechanism require meaningful positive and
  negative tests for exact admission, missing/stale evidence, altered inputs,
  unknown code drift and output divergence. This review does not replace those
  gates.
3. On the accepted current-main source, use the same two fixed read-only hosted
  consumers with the actual uv 0.13.15 / CPython 3.15.2 / frozen current lock
  environment. Receive the same 20 and 3 objects from the same immutable Hub
  revision through the actual current `public_download` stack. Retain complete
  input size/SHA-256 verification, run/source/environment identities, failure
  status and resource evidence. Mocked download tests do not qualify the changed
  transport.
4. Reproduce all four fixed scientific consumers and compare all five
  first-results outputs and all three VIT outputs with the original uncompressed
  size/SHA-256 values above. This compares the complete T06 response/exclusion
  family, complete VIT 18,487-feature family, V01 aggregate result and Bothrops
  full registered family. The existing validated-output whitelist and
  participant-label exclusions must remain enforced.
5. Allow new values only in separate outer execution, Strict gate and
requalification metadata (source revision, run identity, time, environment
observation and resource measurements). Do not mask fields, change order, round
values or normalise scientific output payloads to obtain a pass. A differing
scientific output needs retained failure and focused investigation; the
historical 1e-12 numerical oracle tolerance is not blanket authority to accept a
new byte mismatch.
6. Append the actual current-run receipt and complete differential outcome to
the new qualification evidence. Independent review can then accept that precise
source/environment binding. Exact complete output equivalence plus unchanged
scientific code lets the existing numerical and N1 acceptance remain
authoritative; no fresh scientific question, new model, new input family or
repeated novelty search is needed for this bounded reproducibility check. New
scientific differences would cross that boundary.

No new publication or overwriting release is necessary to establish rerun
equivalence. Preserve the original run/artifact identities and keep actual
current-main execution acceptance pending until observed.

## Evidence files

- `bindings.json`: all frozen/current code and evidence hashes, original
  execution comparisons and Git histories.
- Eight `.diff` files: complete exact changes for every mismatch in each lane.
- `semantic-delta.json`: publisher AST/source/import comparison, literal
  allowlist additions, workflow equality and full changed lock package records.
- `input-output-bindings.json`: protocol/manifest invariance, all selected
  inputs, and all baseline output identities.
- `historical-run-observation.json`: live run, Strict run and artifact metadata
  observations.
- `historical-archive-comparison.json`: independent full archive identity/CRC
  checks and complete raw-byte comparisons of the scope reviewer supplied
  original ZIPs.

Policy/source basis: `AGENTS.md`; `conductor/index.md`;
`conductor/policy/current.md`; `conductor/workflow.md`;
`conductor/capability-crosswalk.md`; `WP-VENOMICS-RESULTS-01` and
`WP-VENOMICS-CURATION-02`; both original analysis
READMEs/freezes/method-qualification records; original release execution,
packaging and independent numerical review records. These were treated as
repository evidence and current instructions according to Conductor, without
modifying historical acceptance.
