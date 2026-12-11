# Week9 reviewed-pack integration — 2026-12-12

Tested source **`8ba7ea3d42411b6a242c616d7489ccabcf0abe83`**. Task1 spec/quality and scoped fix review approved;
**Task2 and final whole-branch integration review pending; no integration push,
main merge or final LIVE freeze.** This milestone is fresh engineering evidence,
separate from the original Quỳnh report and historical user acceptance.

| Check | Observed result / evidence |
|---|---|
| Main full suite, same source | Task1 retained421 run/419 pass/2 optional native SDK skips;47 focused. Hashed logs reused; main full suite not repeated for docs-only Task2 |
| Retained Task1 environment checks | native probe25/25,mock20/20,data15,UI,dryrun10; actual commands/exits/timestamps in checks.json, not relabelled as fresh Task2 runs |
| Main reviewed-pack regression |10 tests,exit0; real pack binding/aliases/pins/thresholds/policy unknowns and unchanged rubric conflicts |
| Fresh separate clone |421 run/419 pass/2 optional native SDK skips,exit0; data15/UI/dryrun10/build/exact pins,all exit0; clean local --no-hardlinks clone at exact tested commit |
| Graph build + strict pinned load main/clone |`4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`;131 nodes/200 facts/51 aliases; identical graph bytes |
| One new offline preparation |50 planned,0 attempted,50 not_run; core content21/knowledge10,combined31; attempted denominator0/rates null; no audio/latency/service success |
| Dec7 historical runtime |user reports7 manual steps passed on old graph; one native SP001 and two simulated receipts; no numeric timings/videos/soak durations delivered |

[Exact commands/exits/timestamps and log hashes](checks.json), [source hashes](source_hashes.json),
[clone reproduction](reproduction.json), [main graph identity](graph_identity.json),
[main manifest](graph_manifest.json), [clone identity](clone_graph_identity.json),
[clone manifest](clone_graph_manifest.json), [Task1 scoped review](task1_scoped_review.md),
[gate state](acceptance_gates.json). Source catalogue includes249 selected tracked
code/config/case/data/web files; current docs are deliberately excluded because
review/publication status will change. [Historical hash catalogue](historical_hashes.json)
binds166 protected reports/raw handoff files. [Artifact hashes](artifact_hashes.json)
bind this milestone excluding their own file; no circular self hash or future SHA.

The single [manifest](offline-prep-50/manifest.json), [results](offline-prep-50/results.csv)
and [summary](offline-prep-50/summary.json) snapshot all50 cases and raw grading
fields; prepared code commit is clean8ba7ea3. Offline `graph_identity` remains
null: definition hashes are recorded, but the evaluator does not load runtime
agents/providers. The separate graph checks establish build identity. No answer,
attempt,review,measurement or improvement is inferred from preparation.

[Handoff review](handoff_review.md) classifies the valid pack, accepted suite
definitions,10 missing cited report paths,unverified author run claims,and
K9-05/K9-09/L9-08/L9-01 rubric issues. Pure retrieval observation includes
K9-05/09 need_clarification,K9-07 missing_facts; this is not10 passed Gemini
answers. The [historical runtime record](historical_runtime.md) preserves user
attestation and safe dispatcher/receipt aggregates only on old graph `efa50620…`.
Private native identity/text/request/query bodies and secrets are excluded.

Reproduction reuses `/home/thaitoan/miniconda3/envs/livetalking/bin/python` in a
separate clean local clone; it installs no packages or services, reads/copies no
.env/keys,loads no media assets and performs no live/provider call. Dependency
installation on a new machine and Windows media support were not tested.
No new human/audio/provider/GPU run occurred. Existing HTTP/AppKey/state mutation
warnings and asyncio slow-task diagnostics are visible in logs, as are expected
injected-failure diagnostics; no new ResourceWarning or warning suppression.
The clone has three slow-task diagnostics (0.108/0.181/0.122s),not latency samples
or performance acceptance. Native skips are covered separately by the retained
native-interpreter probe; main/clone unit output is not represented as421 passes.

[Current operator guide](../../../docs/week9_operator_guide.md) defaults to
`data/week9` with explicit exact pins and labelled technical fallback. Remaining
work includes semantic/mapping/rubric review,missing author reports,human scoring,
and fresh native→same-request reviewed graph→Gemini→Viettel hn-leyen→heard avatar
acceptance after graph switch. Preserve failed attempts and earlier evidence.

Staged hygiene preserves evaluator-native CRLF in results.csv and byte-exact
code snapshots (two inherited whitespace-only catalog.py lines). The ordinary
`git diff --cached --check` reports those preserved bytes (exit2); the scoped
check uses `core.whitespace=cr-at-eol` and excludes immutable snapshots,exit0.
Current docs/reports have no whitespace errors; raw evidence was not normalized.
