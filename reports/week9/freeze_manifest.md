# Current integration manifest — 2026-12-12

**Task1 review approved; Task2 and final whole-branch integration review PENDING.**
No integration push,main merge or final LIVE freeze is claimed.

| Identity / gate | Current value |
|---|---|
| Tested source |8ba7ea3d42411b6a242c616d7489ccabcf0abe83; documentation commit resolved via git history,no self-referential future SHA |
| Handoff |8f019d54ef2811e7de356df9cea493480cdce910;12files,valid pack/suite definitions with open gold conflicts and missing author evidence |
| Reviewed graph |4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e;data/week9,131nodes/200facts/51aliases;[identity/pins](integration-20261212/graph_identity.json),[manifest](integration-20261212/graph_manifest.json) |
| Source declarations |reviewed_handoff,simulated,declared Quynh review;provenance_validated_human_review_unverified |
| Verification |retained main421run/419pass/2skip+47focused/native25/mock20/data15/UI/dryrun10;fresh clean exact-source clone421/419/2+data/UI/dryrun10/build/pins;main10 actual-pack tests |
| Preparation |single50case run,0attempted/50not_run,planned content21core/10knowledge,attempted denominator0/nullrates;[manifest](integration-20261212/offline-prep-50/manifest.json) |
| Prior user acceptance |Dec7 all7steps user-reported passed on oldtechnicalgraph115c04e/efa50620;one native SP001+two simulated receipts;numeric timing/soak/video evidence not supplied;not transferred to reviewed graph |
| Remaining |missing author reports,human semantic/damage mapping/rubric confirmation and scoring/signoff;fresh reviewed-graph same-request native/Gemini/Viettel/full heard avatar acceptance;[gates](integration-20261212/acceptance_gates.json) |
| Reproduction/integrity |existing media interpreter;no dependency install,.env/assets copy or service startup;[clone](integration-20261212/reproduction.json),[sources](integration-20261212/source_hashes.json),[historical](integration-20261212/historical_hashes.json),[artifacts](integration-20261212/artifact_hashes.json),[integrity](integration-20261212/integrity.json) |

[Evidence index](evidence_index.md),[milestone](integration-20261212/README.md),
[audit](integration-20261212/handoff_review.md),[historical runtime](integration-20261212/historical_runtime.md).
Earlier snapshots below are immutable dated records; their old pending/data/not_run
states do not erase Dec7 user attestation or imply acceptance of the new graph.

---

The following manifest is the historical Dec6 engineering checkpoint.

# Week 9 checkpoint manifest — 2026-12-06

**Current status: ENGINEERING REVIEW APPROVED; LIVE freeze NOT ACCEPTED.**
Task8 review approved. Whole-branch review completed at698cfd6; I1/I2/M1/M2/M3 fixed in `da78e3ddff2e40c00c072bc8d1f1a95a1fd0485b` and final scoped re-review approved at `e7d7066`. [Review resolution](review_resolution_20261206.md) approves engineering feature-branch push readiness. No main merge or LIVE acceptance.

| Current identity | Value / boundary |
|---|---|
| Tested code | `da78e3ddff2e40c00c072bc8d1f1a95a1fd0485b` |
| Fresh verification |396run/394pass/2skip main+clone;25native;20mock;data15;graph/exactpins/dryrun10/UI |
| Evidence |[post-review milestone](post-review-20261206/README.md),[commands/log hashes](post-review-20261206/checks.json),[reproduction](post-review-20261206/reproduction.json) |
| Graph |Same graph/version `efa506207cc018ee00d964d0dd4a4fe74e3a9bce87fd0a6e64578315a928b957`;[new manifest](post-review-20261206/graph_manifest.json),[identity](post-review-20261206/graph_identity.json) |
| Current gates |[Review resolution](review_resolution_20261206.md); [pre-review gate snapshot](post-review-20261206/acceptance_gates.json) is immutable; external gates remain pending/not_run |
| Warning triage |SDK/AppKey/slow-task/expected negative-path diagnostics retained; local cleanup explicitly deferred, no global suppression/upgrades |

## Historical Task8 checkpoint (original recorded state; retained)

**Status: ENGINEERING CHECKPOINT ONLY; final LIVE freeze NOT ACCEPTED.**
Task 8 task review: **PENDING**. Whole-branch review/final minor triage:
**PENDING**. Push: **not performed**. No main merge. Gate status is in
[acceptance_gates.json](task8-checkpoint-20261206/acceptance_gates.json).

| Identity | Recorded value / boundary |
|---|---|
| Branch | `feature/week9-live-graph` |
| tested_code_commit | `20093d338666823b261c7aba6b4ac00e298bd062` |
| documentation_commit | Later commit containing this file; resolve with `git log --oneline -- reports/week9/freeze_manifest.md`; no self-referential future SHA |
| Initial tracked diff | Empty; SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| Initial worktree | **Dirty**, including untracked parent progress/issues/D1 reports and new checkpoint source-hash report; [exact initial status](task8-checkpoint-20261206/initial_state.json) |
| At packaging | Documentation/evidence changes and original parent files intentionally included; [prestage status](task8-checkpoint-20261206/packaging_state.json) records exact state before staging |
| Code/fixture integrity | All 241 hashed tracked code/config/case/source inputs unchanged during checks; [source hashes](task8-checkpoint-20261206/source_hashes.json), [integrity](task8-checkpoint-20261206/source_integrity.json) |
| Case hashes | Exact raw bytes of inherited acceptance CSV, mock CSV and comments fixture in source_hashes.json; no golds/fixtures regenerated |
| Catalog | Simulated 15 products; raw SHA256 `2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f` |
| Markdown policy | Raw SHA256 `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`; not imported as structured graph policy |
| Graph | `efa506207cc018ee00d964d0dd4a4fe74e3a9bce87fd0a6e64578315a928b957` (also exact graph.json SHA256) |
| Graph manifest | SHA256 `249650dd03f02d3a37086501269cfc9cf34b9f8454cd05d4415930f2fc69ec2d`; [actual manifest copy](task8-checkpoint-20261206/graph_manifest.json) |
| Graph/source pins | [graph_identity.json](task8-checkpoint-20261206/graph_identity.json): catalog + structured technical policy raw/LF hashes, exact-pin load in both checkouts |
| Graph counts | 129 declared entities + 2 derived SourceDocument nodes = 131 loaded; 200 facts, 16 aliases, 2 sources |
| Review of data | `technical_fixture`, `provenance_validated_human_review_unverified`; no Quỳnh reviewed pack/signoff |
| Dependencies | [Allowlisted versions](task8-checkpoint-20261206/dependencies.json); existing media Python 3.12.16 / collector Python 3.12.3, no package installation |
| Asset identity | [Inventory summary](task8-checkpoint-20261206/asset_identity.json); model `b22d7ac86295df667644b17254dc71250c2600b89e20403e90e58812450bc173`, avatar tree `172c44b4c890671f4a1f716dc6967564006786f24360ac6dca829c8fb159e547`; reused read-only inventory, no inference |
| Intended media | wav2lip / `wav2lip256_avatar1`, Viettel `hn-leyen`, WebRTC; **not invoked** |
| Model identity | Configured repository default `gemini-3.5-flash-lite`; no provider/model call measured; offline evaluator correctly says unconfigured |
| Secrets/server | Historical preflight absent/unavailable; no keys printed/copied and no server launched by Task 8 |

## Tested platform/mode matrix

| Input / platform | Service / retrieval | What was actually established |
|---|---|---|
| Simulated technical data | Mock provider I/O; graph and explicit JSON baseline in tests | 390 unit tests: 388 pass / 2 native skips; full logs retained |
| TikTok SDK, isolated local environment | Native constructors/protobuf callbacks with no network | 24/24 probe tests; not LIVE |
| Inherited mock questions | `--mock` | 20/20; not real Gemini or audio |
| Simulated replay fixture | `--dry-run`, no HTTP | 10 valid payloads, no deliveries |
| Technical fixture graph | Build + load with source/version pins | Same graph bytes in separate Git clone |
| Offline evaluation | `offline`, simulated/mock, `json_baseline`, no model/media | 30 planned, 0 attempted, 30 not_run; K9/L9 unavailable |
| Actual native TikTok observations (historical) | Receive-only, no active SID/POST/graph/audio | 600s 9 captures + separate120s overlap6; G1 not verified |
| Week9 LIVE source→heard avatar / Facebook | Not run / no tested Facebook adapter | No acceptance/support claim |

Separate clone at `/tmp/week9-task8-reproduction-20093d3` detached the exact code
commit and had clean tracked/untracked status after its checks. Absolute existing
media interpreter reused; no secret or asset copy/link, no installs/service.
See [reproduction record](task8-checkpoint-20261206/reproduction.json) and
[rollback boundary](task8-checkpoint-20261206/rollback.md). This is a code-only
reproduction. Human audible/real-source recovery remains not_run.

## Evidence retention, ownership and next milestone

[Evidence index](evidence_index.md), [fresh check results](task8-checkpoint-20261206/README.md),
[open issues](issues.md), [Week10 handoff](../../docs/week10_handoff.md).
Public artifacts contain safe test data, aggregates and hashes; private native
text/IDs, keys, trace receipts and recordings are not bundled. Hashes bind
private captures but do not make their bytes publicly reviewable. Asset inventory
was prepared read-only at its recorded timestamp and was not refreshed by GPU use.
Allowlisted package versions are observations, not a complete lockfile.

Toản engineering vs pending Quỳnh/human deliverables is recorded in the handoff.
Deferred minors retain their original issue history. Original D1 observations and
parent progress/issues are intentionally committed in this package. Original
Task7 snapshots/golds/fixtures remain intact. Final task/branch review and any
review fixes precede a later acceptance freeze/push; code changes require a new
milestone and retest. Never replace this checkpoint with an unsupported final
acceptance claim.
