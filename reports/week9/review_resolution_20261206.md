# Week 9 — final engineering review resolution, 2026-12-06

**Engineering checkpoint approved for the authorized feature-branch push.**
This is a code-review verdict, not final Week 9 LIVE/audio acceptance.
Branch: `feature/week9-live-graph`; baseline: `e089af9`.
Tested source/tests: `da78e3ddff2e40c00c072bc8d1f1a95a1fd0485b`.
Final scoped review head: `e7d70667007bacbce74402f66c75d7c328275cf5`.
This later documentation update changes no production code or tests.

The whole-branch review at `698cfd6` found two Important and three Minor issues.
One fix wave and one scoped re-review were completed. All five findings are
addressed; no blocking regression was found in that fix wave.

| Finding | Resolution and retained regression evidence |
|---|---|
| I1 / RET-03 | Ordinary recommendations scope missing evidence to proven returned products; named/exhaustive/unsupported/no-match controls remain conservative. Real service validation is covered; its guard is unchanged. |
| I2 / RET-04 | Exact `không có dây` means wireless; other recognized explicit feature/DPI negations stay unknown rather than positive, including inherited comparison branches. |
| M1 / MIN-PROBE-EXIT | A recorded cleanup failure returns nonzero; the report and compatibility with an absent cleanup field remain. |
| M2 / MIN-LOAD-TYPE | Rehashed literal/policy/relation artifacts reject non-string object IDs; literal and policy IDs must be exactly empty strings. |
| M3 / MIN-RECEIPT-CAP | The private receipt store enforces exactly 10,000 receipts, preserving exclusive write, locking and existing bytes. |

The reviewer independently corroborated the retained [post-review milestone](post-review-20261206/README.md):
396 tests run / 394 passed / 2 optional native skips in both main and a separate
code-only clone; isolated native 25/25, mock 20/20, catalog 15, graph/source pins,
10 replay dry-runs and UI checks successful. The review verified 38 artifact
hashes, 17 final command-log hashes, 10 focused log hashes and 263 source hashes
in both checkouts. These are retained executions from the fix milestone; the
review did not rerun the suites. Existing interpreter reuse is not a fresh-machine
installation or audible rollback test. Historical evidence was not rewritten.

## Remaining boundaries

- G1: five-comment human comparison remains unverified. Historical real capture
  observed 9 comments, including 6 before connection and 3 after; capture counts
  alone do not establish end-to-end delivery.
- Quỳnh: reviewed sources/CSV/aliases/policy dictionary, locked K9/L9 golds,
  scoring and signoff remain pending. Current graph data is a labelled technical fixture.
- G4: actual native comment → queue → same-request graph receipt → Gemini →
  Viettel/avatar → fully heard audio remains not_run.
- Two 20–30 minute soaks, 12 audio timing measurements, controlled runtime
  recovery, audible Week 9 rollback, Quỳnh's fresh-session runbook trial and
  two 5–7 minute recorded demos remain not_run.
- SDK/AppKey/slow-task/expected negative-path diagnostics remain visible;
  warning hygiene is explicitly deferred, with no global suppression or upgrade.
- Future-pack hardening: current Product IDs use SP IDs. If a delivered pack
  contains `:` in Product IDs, harden missing-fact identity association and add
  regression tests before integrating that pack. General language understanding
  and reviewed return-damage prose mapping are not established by this phrase fix.

The immutable [milestone gate snapshot](post-review-20261206/acceptance_gates.json)
was written before the final scoped review; its pending-review and unperformed-push
fields are historical. This note supersedes the review verdict only; external
gates remain open. Actual remote publication is verified separately by matching
the remote feature-branch SHA with local HEAD. No main merge or PR is included.

Follow [operator steps](../../docs/week9_operator_guide.md),
[current progress](../../docs/week9_progress.md),
[open issues](issues.md) and the [Week 10 handoff](../../docs/week10_handoff.md).
