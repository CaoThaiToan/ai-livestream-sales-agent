# Separate checkout reproduction / rollback boundary — 2026-12-06

Actual isolated local clone: `/tmp/week9-task8-reproduction-20093d3`, created via
`git clone --no-hardlinks --no-checkout` and detached checkout of
`20093d338666823b261c7aba6b4ac00e298bd062`. Exact commands, logs/exits and timestamps
are in [checks.json](checks.json). Existing interpreter
`/home/thaitoan/miniconda3/envs/livetalking/bin/python` reused by absolute path;
no installation or media environment mutation. Full suite390/2skips, data15,
10-payload dry-run and UI passed. Technical graph rebuilt from committed inputs,
byte digest matched the original build; both loaded with actual version and all
raw/LF source pins. Graph manifest contains checkout commit and build timestamp;
its timestamp-dependent bytes need not equal those from another build.

No `.env` copied, no model/avatar link or load, no provider or server call; clone
status after checks was empty. See [reproduction.json](reproduction.json),
[graph_identity.json](graph_identity.json), [asset_identity.json](asset_identity.json).
This is **CODE-only reproduction**, not heard rollback or a portable clean-machine
install proof. Runtime graph artifacts are ignored and must be rebuilt/provisioned
and digest-checked; code alone does not provision media or secrets.

Audible Week9 price/out-of-stock/duplicate checks: **not_run**. Real collector
recovery on this checkout: **not_run**. Before calling it runtime recovery, operator
must deliberately configure local credentials without copying sibling `.env`,
provide hash-verified assets with explicit read-only reuse, pin intended reviewed
graph/source bytes, start configured media on a non-conflicting local port and
listen/record these checks. Reusing Week8 recovery does not close Week9 rollback.
No original worktree was checked out over a running service.
