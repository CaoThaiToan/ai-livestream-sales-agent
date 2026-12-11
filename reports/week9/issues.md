# Current integration issue disposition — 2026-12-12

Tested code8ba7ea3; [milestone](integration-20261212/README.md).
Task1 spec/quality/fix review approved; Task2/final whole-branch integration
review pending. No integration push or final LIVE freeze.

| Issue / gate | Current disposition |
|---|---|
| DATA-QUYNH | Pack/dictionary/K9/L9 delivered in8f019d5,strict graph/pins valid. Definitions accepted for tooling; human source review declared,not independently established. Independent completion only partially verifiable:10 cited report paths absent |
| W9-BUG-003 / locked-suite tooling | Implemented and Task1 review approved in8ba7ea3.50 planned,strict validation,raw rubrics,qualified paid content,per-suite content metrics/import/retest preserved |
| W9-BUG-002 | Referenced issue/report not supplied; no Windows media port performed. Exact-source POSIX existing-interpreter clone reproduced; broader portability not inferred |
| POLICY-MAPPING / K9-09 | Integration damage-flag interpretation and explicit coverage documented; awaiting Quỳnh confirmation; natural prose still needs typed context. Typed tests do not close it |
| K9-05 | Authored ok/40000 conflict with missing city destination; original gold retained,reviewed revision/context required |
| L9-08 / L9-01 | Original missing-platform-time rule conflicts with valid canonical received_at fallback; reserved namespace hash wording incomplete; reviewer-approved rubric revision needed,originals retained |
| G1-HUMAN / RUNTIME-G4 / STABILITY | Dec7 user reports all7 manual steps passed on old technical graph115c04e/efa50620,including heard TikTok response. Safe aggregate supports1native+2simulated receipts. Numeric timings,soak durations/logs and videos not supplied. New reviewed graph needs fresh same-request real/audio retest; no absent-evidence failed label or agent-measured completion |
| Receipt cap / probe exit / load types | Earlier da78e3d fixes approved ate7d7066 remain closed; cap exactly10,000 |
| Warnings / future colon Product IDs | Known diagnostics retained,warning hygiene deferred. Actual delivered SP IDs contain no colons; future generic colon IDs remain conditional integration gate |

[Detailed audit/remaining acceptance](integration-20261212/handoff_review.md),
[historical user confirmation](integration-20261212/historical_runtime.md),
[current gates](integration-20261212/acceptance_gates.json).

---

The following is the retained dated issue history. Its old pending/data/not_run
statements describe their original checkpoints and are superseded above.

# Week 9 — issues and acceptance dependencies

Started 2026-12-06. This is an execution log, not a completed acceptance sheet.
Closed issues retain their original cause and test evidence; do not delete failed
attempts or change historical expected answers/hashes.

| ID | Kind/status | Finding or dependency | Required evidence before close |
|---|---|---|---|
| G1-HUMAN | Acceptance/pending user availability | Real600s capture observed9comments (6before connection/3after); reconnect retained6sameIDs. No controlled5-comment human comparison. User requests codefirst. | Fresh coordinated comparison; private original linked to safe report; not just connection/count. |
| DATA-QUYNH | Dependency/deferred by user | Reviewed week9 sources/CSV/policy dictionary/golds and signoff not delivered. Generic backend uses labelled technical fixtures. | Actual handoff + validation + review; never invent reviewer/gold results. |
| RET-01 | Important/closed in3a38b26 after scoped review | Shared feature/use-case constraints can disappear in later budget subquery. | Behavioral RED then fix/GREEN and scoped review. |
| RET-02 | Important/closed in3a38b26 after scoped review | Negated/alternative destinations can establish false shipping eligibility. | Both reproductions RED, conservative fix/GREEN, positive-query regression, scoped review. |
| RET-03 / I1 | Important/closed in da78e3d after final scoped review | Rejected candidate unknowns poisoned fully supported recommendation/service status. | Candidate checks retained; ordinary returned evidence scoped; exhaustive/named/unsupported/no-match unknowns conservative; retriever/service RED/GREEN and full396/2skip; final scoped review approved at e7d7066. |
| RET-04 / I2 | Important/closed in da78e3d after final scoped review | Explicit negative wired phrase selected positive wired product. | Exact không có dây equivalent supported; other recognized negated features/DPI conservative, including later/inherited budget branch; RED/GREEN and final scoped review approved at e7d7066. |
| DISPATCH-01 | Important/closed inee0e404 after scoped review | An intent fsync stall could age a comment past the configured limit before POST. | Actual RED reproduction; freshness rechecked after intent, reserved not_sent/stale terminal, no POST;37 focused and8 overlapping isolated tests green; scoped review approved. |
| EVAL-01 | Important/closed in20093d3 after scoped review | Comparison cohort omits jointly unrun planned cases, hiding incomplete coverage. | RED partial/unrun comparison regression, planned cohort + explicit coverage, focused GREEN and scoped review. |
| EVAL-02 | Important/closed in20093d3 after scoped review | Graph artifact snapshot collection could copy unrelated neighboring files or symlink targets. | Allowlist validated graph/manifest, reject unsafe files, unrelated/symlink regressions and scoped review; no actual credential exposure was observed. |
| MIN-RECEIPT-CAP | Minor/closed in da78e3d after final scoped review | One lock +10,000 receipt capacity now refuses at10,000; old bytes/nonrotation preserved. | RED/GREEN9999/10000/10001, final suite396/2skip; final scoped review approved at e7d7066. |
| MIN-PROBE-EXIT | Minor/closed in da78e3d after final scoped review | Failed cleanup now produces nonzero CLI exit; report retained; absent cleanup field remains legacy success. | Mocked CLI report RED/GREEN; isolated25/25; final scoped review approved at e7d7066. |
| MIN-LOAD-TYPE | Minor/closed in da78e3d after final scoped review | String object IDs required; literal/policy exact empty string. | Rehashed false/null/0/1 malformed artifacts rejected; valid loads retained; final scoped review approved at e7d7066. |
| GRAPH-ID-COLON | Minor/deferred; conditional future-pack integration gate | Missing-fact key scoping splits Product IDs at the first colon. Current technical SP IDs are safe; future IDs containing `:` need hardening before use. | Check actual delivered Product IDs. If any contain `:`, use structured identity association and regression tests before integrating that pack; do not infer all generic packs are covered. |
| WARN-UPSTREAM | Minor/known | Pinned SDK deprecations/asyncio diagnostic and existing negative-path test logs remain visible. | Explicitly scoped expected diagnostics or documented upstream limitation; never global warning suppression. |
| WARN-DISPATCH | Minor/accepted diagnostic limitation; hygiene deferred | Task6 introduced aiohttp string-AppKey fixture warnings and slow-task diagnostics during fsync/cap tests; initial report attributed all fixture warnings to existing code. | Final triage explicitly defers local fixture cleanup; preserve warnings with accurate attribution, no upgrades/global suppression. |
| POLICY-MAPPING | Scope/pending reviewed data | Return prose eligibility fields are deliberately unknown; full rule is retained. No accepted natural K9-09 damage classification. | Reviewed mapping/exclusion dictionary and natural-case retest; typed fixture tests alone do not close it. |
| EVIDENCE-RECEIPT | Tooling/closed in0da117d after Task7 review | Ordinary JSONL stays pending/false; optional AGENT_ACCEPTANCE_RECEIPT_DIR now retains the actual pipeline helper receipt privately. | Queue→llm→service same-request success/fsync-failure tests and review; actual native-to-heard-audio correlation remains RUNTIME-G4 pending. |
| RUNTIME-G4 | Acceptance/pending | Week9 real Gemini/Viettel/avatar source-to-audio run not performed. Tool environment initially lacks configured keys and active8010 listener. | Actual configured run: nativecapture→request→graphtrace→answer→heardfullaudio. |
| STABILITY | Acceptance/not_run | Week9 two20–30min soaks,12sample timing, rollback+audio and2demo rehearsals not run. Week8 confirmation does not carry over. | After final candidate, actual dated attempts and human/recorded evidence. |

RET-01/02 closure: both originals reproduced among5 RED failures;34 focused tests GREEN after fix; independent scoped re-review found both addressed and no new Critical/Important. Original full315-test run predates this fix and is not relabelled as post-fix validation.

EVAL-01/02 closure: three actual RED failures reproduced the two findings;17 evaluator tests GREEN after20093d3 and scoped rereview confirmed both addressed. Historical run snapshots/results remain unchanged.


## Historical Task8 checkpoint update — 2026-12-06 (before its review)

Fresh checks at `20093d3`:390 total/388pass/2 native skips;24/24 native SDK in
isolated collector;20/20 mock;data15;graph build/exact-pin loads/dry-run10/UI pass.
Separate exact-commit local clone repeated390/2skip and identical graph bytes.
See [checkpoint evidence](task8-checkpoint-20261206/README.md). Historical results
above retain their original scope; Task8 review and whole-branch review remain PENDING.
No production fixes or LIVE/audio acceptance were performed by Task8.

MIN-RECEIPT-CAP remains deferred: implementation may admit10,001 receipts vs
10,000 documented. MIN-PROBE-EXIT and MIN-LOAD-TYPE remain deferred. SDK and
Task6 AppKey/slow-task diagnostics are retained in fresh logs and require final
triage; no claim of pristine output or global suppression. Code-only reproduction
does not close STABILITY/RUNTIME-G4/G1-HUMAN or DATA-QUYNH. Quỳnh trial, timing12,
two soaks, two demos and audible rollback stay not_run; no reviewer/signoff invented.

## Current post-review fix update — 2026-12-06

Task8 review approved. Whole-branch review at698cfd6 completed with five findings; all five were fixed in da78e3d and **approved by the final scoped review at e7d7066**. [Fresh milestone](post-review-20261206/README.md):396run/394pass/2skip main+clone,25native,20mock,data15,graph/exactpins/dryrun10/UI. Historical Task8/deferred statements above describe the earlier checkpoint, not current issue state. Warning hygiene explicitly deferred. All external acceptance rows remain open. Engineering checkpoint approved for the authorized feature-branch push; no main merge. See [final review resolution](review_resolution_20261206.md).
