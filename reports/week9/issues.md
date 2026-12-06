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
| DISPATCH-01 | Important/closed inee0e404 after scoped review | An intent fsync stall could age a comment past the configured limit before POST. | Actual RED reproduction; freshness rechecked after intent, reserved not_sent/stale terminal, no POST;37 focused and8 overlapping isolated tests green; scoped review approved. |
| EVAL-01 | Important/closed in20093d3 after scoped review | Comparison cohort omits jointly unrun planned cases, hiding incomplete coverage. | RED partial/unrun comparison regression, planned cohort + explicit coverage, focused GREEN and scoped review. |
| EVAL-02 | Important/closed in20093d3 after scoped review | Graph artifact snapshot collection could copy unrelated neighboring files or symlink targets. | Allowlist validated graph/manifest, reject unsafe files, unrelated/symlink regressions and scoped review; no actual credential exposure was observed. |
| MIN-RECEIPT-CAP | Minor/deferred to final review | Receipt count limit is off by one versus documented 10,000. | Exact capacity boundary regression and final triage. |
| MIN-PROBE-EXIT | Minor/deferred to final review | Probe CLI can exit0 although cleanup_status=failed was recorded. Evidence report is preserved. | Focused exit-code regression and fix if final triage requires. |
| MIN-LOAD-TYPE | Minor/deferred to final review | Rehashed literal object_id=false can load instead of exact empty string; provenance was not bypassed. | Exact type check + focused regression if final triage requires. |
| WARN-UPSTREAM | Minor/known | Pinned SDK deprecations/asyncio diagnostic and existing negative-path test logs remain visible. | Explicitly scoped expected diagnostics or documented upstream limitation; never global warning suppression. |
| WARN-DISPATCH | Minor/deferred to final review | Task6 introduced aiohttp string-AppKey fixture warnings and slow-task diagnostics during fsync/cap tests; initial report attributed all fixture warnings to existing code. | Corrected report attribution; final triage can contain expected diagnostics locally without suppressing unexpected failures. |
| POLICY-MAPPING | Scope/pending reviewed data | Return prose eligibility fields are deliberately unknown; full rule is retained. No accepted natural K9-09 damage classification. | Reviewed mapping/exclusion dictionary and natural-case retest; typed fixture tests alone do not close it. |
| EVIDENCE-RECEIPT | Tooling/closed in0da117d after Task7 review | Ordinary JSONL stays pending/false; optional AGENT_ACCEPTANCE_RECEIPT_DIR now retains the actual pipeline helper receipt privately. | Queue→llm→service same-request success/fsync-failure tests and review; actual native-to-heard-audio correlation remains RUNTIME-G4 pending. |
| RUNTIME-G4 | Acceptance/pending | Week9 real Gemini/Viettel/avatar source-to-audio run not performed. Tool environment initially lacks configured keys and active8010 listener. | Actual configured run: nativecapture→request→graphtrace→answer→heardfullaudio. |
| STABILITY | Acceptance/not_run | Week9 two20–30min soaks,12sample timing, rollback+audio and2demo rehearsals not run. Week8 confirmation does not carry over. | After final candidate, actual dated attempts and human/recorded evidence. |

RET-01/02 closure: both originals reproduced among5 RED failures;34 focused tests GREEN after fix; independent scoped re-review found both addressed and no new Critical/Important. Original full315-test run predates this fix and is not relabelled as post-fix validation.

EVAL-01/02 closure: three actual RED failures reproduced the two findings;17 evaluator tests GREEN after20093d3 and scoped rereview confirmed both addressed. Historical run snapshots/results remain unchanged.


## Task8 checkpoint update — 2026-12-06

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
