# Task 8 bounded engineering check — 2026-12-06

Tested code `20093d338666823b261c7aba6b4ac00e298bd062`. This is a fresh
engineering check, not final LIVE/audio freeze, task review or whole-branch review.
Actual commands/cwd/start/end/exit/log SHA256 are in [checks.json](checks.json).

| Check | Result | Log |
|---|---|---|
| Full media suite | 390 run, 388 pass, 2 native-SDK skips; 8.502s, exit 0 | [unit](unit.txt) |
| Mock benchmark | 20/20; exit 0 | [mock](mock.txt), [CSV](mock-results.csv) |
| Simulated data | 15 products, SP003/SP012 sold out; exit 0 | [data](data.txt) |
| Technical graph | Built; 131 loaded nodes including 2 SourceDocument; 200 facts; exact source/version pin load | [build](graph-build.txt), [identity](graph_identity.json) |
| Replay dry-run | 10, all dry_run; no HTTP/request IDs; exit 0 | [dry-run](replay-dryrun.txt) |
| UI Node behavior | Passed; no browser/media run | [UI](ui.txt) |
| Isolated native SDK | 24 run, 24 pass, no skips; 3.371s | [native](native-isolated.txt) |
| Separate clone full suite | 390 run, 388 pass, 2 native-SDK skips; 8.534s | [clone unit](clone-unit.txt) |
| Separate clone data/build/dry-run/UI | All exit 0; identical graph.json; clean clone after checks | [reproduction](reproduction.json), [clone build](clone-graph-build.txt) |
| Offline evaluator | 30 planned, 0 attempted, 30 not_run; denominator0/rate null; K9/L9 unavailable | [preparation](evaluation-offline.txt), [unrun summary](../runs/technical-unrun-20261206-task8/summary.json) |

The native skips are the installed-client construction/cleanup and installed-proto
callback checks. They run in the separate pinned collector environment. Local
socket fixtures and fake external provider I/O are engineering tests, not TikTok
network/provider/media acceptance. Expected negative-path diagnostics are kept:
queue/TTS/provider/disk injection traces, Task6 string-AppKey warnings and fsync
slow-task diagnostics, plus isolated upstream SDK deprecations. Output is **not
pristine**, but every listed exit is 0. Nothing was globally suppressed.

The starting tracked diff was empty, but untracked parent documents and source
observations made the tree dirty. The separate clone checked out the committed
code, not untracked evidence; no production code changed during Task8. The
read-only code/fixture hash check records exact raw bytes. No fixture generator,
expected-answer modification, dependency installation, `.env` copy, service
startup or paid/network provider run occurred. Asset identities were imported
from the already computed read-only inventory, not interpreted as audio evidence.

Offline evaluator preparation keeps all original expected facts and no actual
answer. Its manifest accurately records commit plus dirty state. It cannot
supply a measured candidate/baseline improvement or semantic correctness rate.
See [run boundary](run.md), [soak status](soak.md), [rollback status](rollback.md)
and [gate records](acceptance_gates.json).
