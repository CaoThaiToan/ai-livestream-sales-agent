# Week 10 handoff — engineering checkpoint, 2026-12-06

Branch: `feature/week9-live-graph`. Tested code: `20093d338666823b261c7aba6b4ac00e298bd062`.
Task 8 documentation commit is a later commit; find it with
`git log --oneline -- docs/week10_handoff.md`. This checkpoint is not final
Week 9 acceptance or a LIVE freeze. Task 8 review and whole-branch review remain
**PENDING**; no push or main merge was performed for this handoff.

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

## Fresh engineering results

At the tested commit the full suite ran **390 tests: 388 passed, 2 skipped** in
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
[gate records](../reports/week9/task8-checkpoint-20261206/acceptance_gates.json).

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

Open minors remain final triage: probe can exit 0 with failed cleanup; literal
`object_id=false` exact type gap; receipt capacity can reach 10,001 versus the
documented 10,000; SDK deprecations and test diagnostics, including Task 6 AppKey
and slow-task messages. No production fixes were made in Task 8. A later code
change requires a new tested-code milestone and relevant retesting before freeze.
