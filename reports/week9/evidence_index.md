# Week9 public evidence index — 2026-12-06

Current tested code: `da78e3d`; [post-review milestone](post-review-20261206/README.md), [commands/exits/hashes](post-review-20261206/checks.json), [gate state](post-review-20261206/acceptance_gates.json). Task8 review and the final scoped re-review approved; all five whole-branch findings addressed. [Final review resolution](review_resolution_20261206.md) records the engineering push verdict and remaining gates. LIVE/audio freeze not accepted; no main merge. Original Task8 evidence below remains historical at `20093d3`. Paths below are included
in this documentation package. Private captures/receipts/video and ignored runtime
graphs are not contained in a public clone; a hash is not public access to them.

| Public path | Claim supported / limit |
|---|---|
| [Post-review fixes](post-review-20261206/README.md), [reproduction](post-review-20261206/reproduction.json), [graph](post-review-20261206/graph_identity.json), [source hashes](post-review-20261206/source_hashes.json) |396unit/2skip main+clone;25native;20mock;data15;graph/exactpins/dryrun10/UI; review approved separately at e7d7066; milestone files retain their pre-review snapshot, no external acceptance |
| [D0 baseline](d0-baseline-20261206/unit-tests.txt) | Historical220-test baseline, not current count |
| [D0 mock](d0-baseline-20261206/mock-tests.txt) | Historical mock execution only |
| [D1 observation](d1-source-20261206-01/README.md), [summary](d1-source-20261206-01/summary.json), [normalization](d1-source-20261206-01/normalization-preview.json) |600s native receive-only9(6historical/3postconnection); safe aggregates and private capture hashes; G1 not_verified |
| [Reconnect observation](d1-source-20261206-02-reconnect/README.md), [summary](d1-source-20261206-02-reconnect/summary.json) |120s overlap6, unchanged canonical identity; no POST/audio |
| [Task7 first unrun](runs/technical-unrun-20261206-task7/summary.json) | Original pre-fix technical preparation; no measured attempts |
| [Task7 final unrun](runs/technical-unrun-20261206-task7-final/summary.json) | Original later preparation; not relabelled as20093d3 validation |
| [Task8 checks](task8-checkpoint-20261206/README.md), [commands/exits/log hashes](task8-checkpoint-20261206/checks.json) | Fresh390unit/2skip,24native,20mock,data15,build/pin-load/dry-run10/UI and separate clone checks |
| [Task8 offline preparation](runs/technical-unrun-20261206-task8/manifest.json), [summary](runs/technical-unrun-20261206-task8/summary.json), [results](runs/technical-unrun-20261206-task8/results.csv) |30planned,0attempted,30not_run, no content/audio pass; unavailable K9/L9; immutable snapshots |
| [Source hashes](task8-checkpoint-20261206/source_hashes.json), [integrity](task8-checkpoint-20261206/source_integrity.json) | Actual tracked code/config/case/source bytes unchanged; no generator run |
| [Graph identity](task8-checkpoint-20261206/graph_identity.json), [build manifest](task8-checkpoint-20261206/graph_manifest.json), [runtime smoke](task8-checkpoint-20261206/runtime-pin-smoke.txt) | Technical simulated/pending graph reproducible; exact pins load without provider; not human reviewed |
| [Dependencies](task8-checkpoint-20261206/dependencies.json), [assets](task8-checkpoint-20261206/asset_identity.json) | Allowlisted local version observations, prior read-only asset identity; not install/inference proof |
| [Initial state](task8-checkpoint-20261206/initial_state.json), [packaging state](task8-checkpoint-20261206/packaging_state.json) | Actual dirty/untracked parent docs/source evidence included; no claim initial tree was clean |
| [Run boundary](task8-checkpoint-20261206/run.md), [soaks/timing](task8-checkpoint-20261206/soak.md), [rollback](task8-checkpoint-20261206/rollback.md), [gate status](task8-checkpoint-20261206/acceptance_gates.json) | Explicit pending/not_run runtime/human gates; CODE-only clone is separate from audible rollback |
| [Checkpoint manifest](freeze_manifest.md), [open issues](issues.md) | Identities, deferred minors and acceptance dependencies preserved |
| [Handoff](../../docs/week10_handoff.md), [operator](../../docs/week9_operator_guide.md), [progress](../../docs/week9_progress.md) | Current implementation and remaining acceptance sequence, contribution scope |

[Artifact hash catalogue](task8-checkpoint-20261206/artifact_hashes.json) binds
checkpoint docs/reports/logs, parent source reports and new offline run bytes at
packaging. It excludes its own file and packaging_state.json to avoid a cycle;
it is not a cryptographic signature or a review approval. Historical task7 and D0
artifacts keep their original manifests/results and were not rewritten.
