# Week 10 handoff — reviewed-pack integration, 2026-12-12

Tested code: `8ba7ea3d42411b6a242c616d7489ccabcf0abe83` on `feature/week9-live-graph`.
Task1 spec/quality and scoped fix review approved. **Task2 and final whole-branch
integration review pending; this milestone has not been pushed or accepted as a
final LIVE freeze.** [Fresh evidence](../reports/week9/integration-20261212/README.md).

The delivered `8f019d5` handoff contains 12 files: seven pack files, dictionary,
K9/L9 definitions, authored summary and a handoff addition. The pack is valid;
the suite definitions are accepted for tooling with gold/context conflicts open.
Quỳnh's independent completion is only partially verifiable: ten cited report/run
paths are missing from that commit. Preserve [the original authored summary](week9_quynh_result.md)
and raw CSVs; [supplemental audit](../reports/week9/integration-20261212/handoff_review.md)
records missing evidence without inventing historical reports or runs.

Graph `4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e` is built from `data/week9`, with131 nodes/200 facts/51 aliases and exact
source pins. Catalog remains simulated, `SP001`–`SP015`; source declarations say
Quynh reviewed, while loader status remains human-review-unverified. The
[dictionary](week9_data_dictionary.md) bounds five supported rules, excluded
Markdown clauses and the integration damage-flag interpretation awaiting Quỳnh.
Do not describe this as full original-policy semantic preservation.

The implemented path remains native TikTok → six-field normalization → freshness/
identity dispatcher → authenticated comments API → per-SID queue → request-scoped
graph → configured Gemini → Viettel `hn-leyen` → `wav2lip256_avatar1`/WebRTC.
Public API, auth, queue/dedupe, cancellation and speech lifecycle are unchanged.
No Facebook/all-room/public-deployment or Windows media support claim is added.
Default retrieval remains explicit `json_baseline`; [operator guide](week9_operator_guide.md)
now selects the reviewed pack deliberately and pins all graph settings.

Main Task1 same-source logs:421 run/419 pass/2 optional native skips,47 focused,
25 native SDK,20 mock,data15,UI,dryrun10. New separate clean local clone at the
exact commit repeats421/419/2, data/UI/dryrun10 and strict build/pins with identical
graph bytes; main adds10 actual-pack regression tests. Existing media interpreter
is reused; no dependency installation, .env/assets copy, paid calls or server/GPU
startup. [Commands/exits/log hashes](../reports/week9/integration-20261212/checks.json),
[source identities](../reports/week9/integration-20261212/source_hashes.json),
[reproduction](../reports/week9/integration-20261212/reproduction.json).

The single [new offline preparation](../reports/week9/integration-20261212/offline-prep-50/summary.json)
contains50 planned: Week8 30 (21 content+9 behavior),K9 12 (10 content+2 technical),
L9 8. It attempts0 and leaves50 not_run; per-suite content planned21/10,
combined31; attempted denominator0, rates null. It preserves every raw rubric
and snapshots, does not load a runtime graph or call providers/media.
Pure retrieval is separately observed: K9-05/09 need clarification,K9-07 missing
facts; no claim of10 passed answers or measured improvement follows.

On Dec7 the user reported all seven manual steps passed and heard the TikTok
answer for one same request on old technical graph `efa50620…`/115c04e.
[Redacted historical aggregates](../reports/week9/integration-20261212/historical_runtime.md)
support one native SP001 receipt and two simulated receipts; dispatcher captures7,
quarantines6 historical and accepts1. Timing samples, per-soak durations/logs and
videos were not supplied. Retain that user attestation; no agent measured numbers,
failed label from absence, or acceptance transfer to the new reviewed graph.

Remaining work: review K9-05 city context,K9-09 typed damage mapping,L9-08 valid
received-at fallback and L9-01 reserved namespace wording with Quỳnh; version any
revised rubric without rewriting originals. Obtain missing author reports or
qualify their claims, human scoring/signoff and fresh-session runbook trial.
After graph switch, perform native→same-request reviewed-graph receipt→Gemini→
Viettel→full heard avatar retest, controlled recovery/rollback, two soaks,12 timing
samples and two demos with actual evidence for this candidate. Keep the historical
Dec7 attestation separate from missing numeric/video evidence and new-graph
acceptance. The [evaluation contract](week9_evaluation.md) separates content21/10,
technical/live, audio,flow,retrieval and latency; failures stay in attempted
content denominators. No unrun or user-reported result becomes an agent-measured
pass or graph-only causal improvement.

Toản owns importer/retriever/dispatcher/evaluator engineering; Quỳnh supplied pack
and definitions with declared review. This integration reproduces the bytes and
engineering checks; human semantic confirmation/scoring/signoff remain separate.
Original [Task8 checkpoint](../reports/week9/task8-checkpoint-20261206/README.md),
[396-test post-review milestone](../reports/week9/post-review-20261206/README.md)
and [approved earlier review resolution](../reports/week9/review_resolution_20261206.md)
retain their dated scope. Receipt cap is exactly10,000 after approved e7d7066 fixes;
warning hygiene remains deferred with visible diagnostics. Current SP IDs have no
colon; generic future colon IDs remain a conditional gate. Workspace is retained;
no main merge, force push or PR is part of this handoff.
