# Post-review engineering fixes — 2026-12-06

Tested code `da78e3ddff2e40c00c072bc8d1f1a95a1fd0485b` (source/tests committed first). All five findings are **fixed pending scoped review**. Task8 review is approved; the whole-branch review found these issues and its final scoped re-review remains pending. This milestone is engineering evidence, not Week9 acceptance, push approval or release freeze.

| Check | Fresh result | Evidence |
|---|---|---|
| Full media suite | 396 run,394 pass,2 optional native skips;8.963s;exit0 | [unit](unit.txt) |
| Separate code-only clone full suite |396 run,394 pass,2 optional native skips;8.874s;exit0 |[clone unit](clone-unit.txt),[reproduction](reproduction.json) |
| Isolated collector SDK |25/25;3.580s;exit0;no network capture |[native](native-isolated.txt) |
| Mock benchmark |20/20;exit0 |[log](mock.txt),[CSV](mock-results.csv) |
| Data |15 products;SP003/SP012 sold out;exit0 |[data](data.txt) |
| Graph build and pins |131 loaded nodes;200 facts;exact version/source pins;identical graph.json in clone |[identity](graph_identity.json),[manifest](graph_manifest.json),[pins](graph-pins.txt),[clone pins](clone-graph-pins.txt) |
| Replay |10 dry_run;no HTTP/request IDs;exit0 in both checkouts |[main](replay-dryrun.txt),[clone](clone-replay-dryrun.txt) |
| UI Node behavior |Pass;exit0 in both;no browser/media runtime |[main](ui.txt),[clone](clone-ui.txt) |

[checks.json](checks.json) records exact commands/cwd/start/end/exits/log SHA256; [source_hashes.json](source_hashes.json) binds263 tracked code/config/case/source files, all identical in the clone.116 existing Task8/run/technical-fixture files were compared byte-for-byte with698cfd6 and preserved. No historical run, gold, hash or snapshot was rewritten. Graph identity is unchanged; the new manifest records the real code commit and fresh build time.

Focused RED/GREEN is retained as `red-*.txt`/`green-*.txt`. Retriever32,service15,loader22,probe25(2 optional skips),receipt5 all GREEN. RED reproduced every finding; `red-dpi.txt` additionally exposes a negated numeric supported feature before its minimal parser fix. Provider I/O is replaced in service tests; the actual retrieval, validation, trace writes and receipt lifecycle run. Service missing-evidence guard is unchanged. The receipt boundary test synthesizes enumeration only, preserving real exclusive write/fsync/locking and old bytes.

Warnings and expected negative-path diagnostics remain visible: pinned upstream SDK/websockets deprecations and native construction slow-task output; pre-existing HTTP AppKey/state-mutation fixtures; Task6 dispatcher string-AppKey and fsync/cap slow-task diagnostics; injected queue/TTS/provider/disk/receipt failures. Output is not pristine. WARN-UPSTREAM/WARN-DISPATCH local fixture cleanup is explicitly deferred by final triage; no dependency upgrade or global suppression.

No install, secret or `.env` copy, service startup, paid/network provider calls, native live capture, asset/GPU/media inference or push. Local socket test fixtures are engineering I/O only. The clone uses the existing media interpreter and contains CODE, not a new-machine environment or private assets. [Gate records](acceptance_gates.json) keep G1/G4, reviewed Quỳnh sources/K9/L9/golds/scoring/signoff, audible recovery/rollback, two20–30min soaks,timing12,fresh-session runbook trial and two demos pending/not_run. Historical unrun evaluator packages stay untouched; no new measured improvement or answer/audio quality is claimed.
