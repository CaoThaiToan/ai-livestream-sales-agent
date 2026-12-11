# Week 10 handoff — engineering checkpoint, 2026-12-06

Branch: `feature/week9-live-graph`. Current tested code: `da78e3ddff2e40c00c072bc8d1f1a95a1fd0485b`.
Task8 engineering review approved. Whole-branch review at698cfd6 found I1/I2/M1/M2/M3; all five are **fixed and approved by the final scoped re-review at e7d7066**. See [review resolution](../reports/week9/review_resolution_20261206.md). [New milestone](../reports/week9/post-review-20261206/README.md) records396run/394pass/2skip in main and separate clone,25native,20mock,data15,graph/exactpins/dryrun10/UI. [Pre-review gate snapshot](../reports/week9/post-review-20261206/acceptance_gates.json) keeps external acceptance pending; its historical review/push fields are retained. Engineering feature-branch push readiness is approved; no main merge; this is not final Week9 acceptance or LIVE freeze. Task8 results below remain historical at20093d3.

## What is implemented

Native TikTok receive-only observation → six-field canonical normalization →
bounded freshness/identity dispatcher → authenticated `/api/comments` → existing
per-SID queue → request-scoped graph retrieval → configured model → existing TTS
and WebRTC avatar pipeline. Automatic dispatch has no reconnect/retry/replay.
The legacy `answer_question(session_id, question)` still returns exactly
`answer`, `product_ids`, `status`. Ten waiting items beyond active, 120-second
audio timeout and finite per-SID dedupe remain the inherited contract.

Graph build/load uses source hashes and strict schema/provenance validation,
real graph indexes/traversal and private request-specific evidence. Graph mode
must be selected and pinned explicitly; the default remains `json_baseline`.
Missing/stale graph is an error, never successful JSON fallback. Technical
fixtures are simulated and human-review-pending. Neither graph provenance nor
mock success establishes answer correctness or human review.

Use the implemented [graph contract](week9_graph_contract.md),
[request trace](week9_retrieval_trace.md), [evaluation contract](week9_evaluation.md)
and [current operator guide](week9_operator_guide.md). Earlier Toản/Quỳnh plans
remain dated plans rather than implementation records.

## Historical Task8 engineering results — tested code 20093d3

At the historical Task8 tested commit `20093d3` the full suite ran **390 tests: 388 passed, 2 skipped** in
the media interpreter; the isolated collector probe suite ran **24/24**, including
the two native SDK checks. Mock **20/20**, simulated catalog validation **15**,
technical graph build and exact-pin load, **10** replay payload dry-runs and the
Node UI regression passed. A separate local `--no-hardlinks` clone detached at
that commit repeated the 390-test/2-skip result, data/graph/dry-run/UI checks and
produced the identical graph digest. It reused an existing absolute interpreter,
installed nothing, copied no `.env`, loaded no GPU assets and started no server.
This proves code reproduction in that dependency environment, not heard/live
rollback or a dependency installation on a new machine.

All exact commands, timestamps, exits and log hashes are in
[checks.json](../reports/week9/task8-checkpoint-20261206/checks.json).
The [manifest](../reports/week9/freeze_manifest.md) records source/case/graph,
asset identities, dependencies and actual dirty state. See the
[evidence index](../reports/week9/evidence_index.md) for bounded check reports.
The evaluator's new offline run plans 30 cases (21 content, 9 behavior), attempts
**0**, retains **30 not_run**, content denominator **0**, rate **null**; K9/L9
counts are unavailable. It is preparation, not measured improvement.

## Actual source observations and limits

Two preserved native receive-only observations captured 9 comments in 600s
(6 historical/3 postconnection), then 6 overlapping IDs in a separate 120s
reconnect observation. Private raw text/native IDs remain outside Git. These
observations establish neither five-comment human matching nor queue, graph,
answer or audio success. Public aggregates and original hashes are indexed;
they were not rewritten as new checkpoint captures.

## Remaining acceptance and report material

The user requested code first and cannot coordinate G1 now. Reviewed Quỳnh
source/CSV/alias/policy pack, locked K9/L9 golds, scoring and signoff remain
pending. The preflight found missing service/comment credentials and no 8010
listener; this task did not read keys, reconfigure services or launch one.
G1 and G4 native→request→private graph receipt→answer→complete heard audio remain
unverified. Both 20–30 minute soaks, 12 short-sentence timing measurements,
controlled recovery with audio, Quỳnh's fresh-session runbook trial, audible
Week 9 rollback, and two 5–7 minute demos (second after restart, video with sound)
remain **not_run**. Follow the remaining sequence in the operator guide and
[current gate records](../reports/week9/post-review-20261206/acceptance_gates.json).

Week 10 can cite the engineering architecture, technical fixture method,
source/provenance validation, test coverage and limitations now. Measured
LIVE/audio results, charts, screenshots/video and reviewed dataset conclusions
must wait for actual evidence. Keep failed attempts, raw expected/source hashes
and explicit retests; never turn an unrun row into a pass or claim graph-only
causal improvement from uncontrolled whole-system before/after comparisons.

## Contributions and ownership

Toản's engineering track contains source probe/normalizer, graph importer and
retriever, trace/receipt integration, bounded dispatcher, evaluation tooling and
this reproducibility handoff. Human run operation/listening and final acceptance
remain operator work. Quỳnh's reviewed data, scoring, runbook trial and signoff
are requested deliverables, not completed contributions asserted here. Retain
historical Week 7–8 confirmations with their original scope.

The final fix wave `da78e3d` addressed rejected-candidate recommendation evidence, explicit feature negation, probe cleanup exit, string object-ID validation and exact10,000 receipt capacity. All five are closed after final scoped re-review at `e7d7066`; the service incomplete-evidence guard and public API remain intact. Future Product IDs containing `:` require structured missing-fact association or equivalent hardening and regression tests before that pack is integrated; current technical products use SP IDs. Original Task8 performed no production fixes and its evidence remains unchanged. SDK deprecations, HTTP and Task6 AppKey/slow-task/expected failure diagnostics are retained with attribution; final triage explicitly defers local warning hygiene. No measured LIVE/audio quality or improvement follows from these engineering checks.

---

## Quỳnh Week 9 Data, Cases & Validation Handoff — 2026-12-11

- **Branch:** `feature/quynh-week9-validation` (synced to `115c04eb268a9bc75b4dab25feb0627b626e7b4b`)
- **Completed Quỳnh deliverables (independent offline track):**
  - Reconciled Week 7–8 baseline records without altering historical files: [week78_reconciliation.md](../reports/week9/week78_reconciliation.md).
  - Delivered and strictly validated the reviewed Knowledge Graph pack `data/week9/` (`quynh-week9-catalog-policy-v1`, `data_type=simulated`, `graph_version=4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`, `131` loaded nodes including `2` `SourceDocument` nodes, `200` facts, `51` aliases with explicit `ALIAS_AMBIGUOUS` entries for `Logitech` and `Baseus`), documented in [week9_data_dictionary.md](week9_data_dictionary.md) and [data_validation.md](../reports/week9/data_validation.md) (including `K9-12` rejection test).
  - Locked `tests/week9/knowledge_cases.csv` (`K9-01`..`K9-12`) and `tests/week9/live_cases.csv` (`L9-01`..`L9-08`), verified offline retrieval (`json_baseline` vs `graph` across 21 Week 8 + 12 K9 cases) in [knowledge_validation.md](../reports/week9/knowledge_validation.md), and offline normalization (`L9-02/04/05/08`) in [live_source_validation.md](../reports/week9/live_source_validation.md).
  - Prepared 50-case acceptance run template (`reports/week9/runs/quynh-prep-20261211/`), [reproducibility.md](../reports/week9/reproducibility.md), [evidence_index.csv](../reports/week9/evidence_index.csv), and [week9_quynh_result.md](week9_quynh_result.md).
- **Still pending before final Week 10 report claims (integrated LIVE / GPU track):**
  - Integrating `tests/week9/*.csv` schema into `scripts/evaluate_week9.py` (`W9-BUG-003`), Windows/POSIX trace compatibility review (`W9-BUG-002`), and executing real TikTok LIVE (`G1-HUMAN`) → Graph (`4fd24de8...`) → Gemini → Viettel `hn-leyen` → Avatar (`RUNTIME-G4`), 2×25-min soaks, 12 timing samples, audible Week 9 rollback, and 2 demo videos (`not_run`).
