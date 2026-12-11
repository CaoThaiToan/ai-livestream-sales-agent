# Week9 evaluation tooling

This tooling prepares technical records. It does not establish Quynh acceptance,
G1/G4, live delivery, browser playback, or audible full speech. The integrated locked cohort has **50 cases**: Week8 30
(21 content + 9 behavior), knowledge 12 (10 content + 2 technical), and live 8.
Planned content denominators are **21 core / 10 knowledge**; combined content is
31. Attempted denominators remain zero until actual attempts. Technical K9-11/12
and all live/behavior actions stay outside content accuracy. The stdlib offline
loader accepts the explicit K9/L9 schemas, preserves every grading field and raw
suite bytes, and rejects malformed/unknown present suites before output/provider.
Missing optional suites remain supported for old fixtures.

Tested source: `8ba7ea3d42411b6a242c616d7489ccabcf0abe83`.
[Fresh integration preparation](../reports/week9/integration-20261212/offline-prep-50/summary.json)
has 50 planned, 0 attempted, 50 not_run and null content/audio/latency rates.
It records definition-pack hashes and all raw rubrics, but offline mode does not
load a runtime graph: `graph_identity=null` even with `--retrieval-mode graph`.
The separate [strict graph load](../reports/week9/integration-20261212/graph_identity.json)
proves the reviewed pack build, without implying a service attempt.

## Safe local preparation

```bash
python scripts/evaluate_week9.py --output-dir reports/week9/runs/technical-unrun-unique-id
python scripts/evaluate_week9.py --output-dir reports/week9/runs/legacy-import-unique-id \
  --observations reports/week8/results.csv
```

Offline is the default and imports no agent, HTTP, provider, TTS, avatar or media
module. It snapshots cases, source bytes, runtime config, relevant code including
the evaluator, Git commit and dirty diff. Every output directory is created
exclusively. Existing runs are never overwritten. All prepared results remain
`not_run/not_observed` and have no execution timestamp or fabricated answer.
Legacy CSVs retain original expected facts, source/hash labels and blank timestamps;
unknown execution history is reported separately, never pinned to the current code.

A run contains `manifest.json`, `results.csv`, `summary.json` and hashed `snapshots/`.
Programmatic entry points are `summarize(manifest, rows)` and
`compare_runs(baseline_manifest, baseline_rows, candidate_manifest, candidate_rows)`
from `scripts.week9_records` (also exported by the CLI module). Rows preserve all
Week8 columns, plus identity, execution timestamp, retest link, explicit version
group, reviewer/basis, retrieval assessment, errors, trace references and measured
latency. `attempt_started_at` establishes an attempt. IDs alone do not.

For reviewed versioned records, use a separate review staging copy of a run,
retain its immutable source snapshots and all original attempted rows, add honest
reviewer/observation/evidence fields to the observations, and import that copy:

```bash
python scripts/evaluate_week9.py --output-dir reports/week9/runs/review-import-unique-id \
  --import-run /private/review-staging-run
```

The original input CSV is retained as a hashed snapshot. The import verifies
snapshot hashes and validates case hashes, groups, timestamps, assessments and
retest links. Review is an explicit human-supplied observation, never automatic
substring grading. No tool can prove that a reviewer actually heard a recording.
Preserve the original run outside the staging directory as the raw evidence.

## Optional paid direct-agent text path

The operator must deliberately authorize paid services and configure a valid
provider/key/model and retrieval mode in their private environment. Do not put
keys in command arguments, reports, or Git. This command is a template, **not an
executed acceptance run**:

```bash
python scripts/evaluate_week9.py --output-dir /private/runs/services-unique-id \
  --execution-mode services --allow-paid-services --sid fresh-session-id \
  --retrieval-mode graph --case P01 --case knowledge:K9-01 --interval 2
```

This path calls the existing stateless `answer_question_with_trace` directly. It
makes **no HTTP, TTS, avatar, source collector or audio invocation**. It is labeled
`execution_path=direct_agent`, `text_only=true`; it cannot establish actual queue,
HTTP or speech acceptance. Source modes are simulated or captured replay only;
LIVE is rejected. Captured replay requires both `--input-mode replay` and
`--origin-platform captured_replay`; this label alone does not prove a capture.
The native dispatcher owns actual live input. Task6's TikTok transport is unchanged.

Only an explicit distinct content subset is accepted. `P01` retains its Week8
meaning; `week8:P01` and `knowledge:K9-01` are explicit suite-qualified identities.
Bare K9 IDs, ambiguous/unknown selections, K9-11/12 and every L9/F/E action are
rejected before provider configuration. Retests use the exact suite-qualified
identity and preserve prior case/rubric hashes. Flow/error action prose is
never sent as a question. Missing authorization/config, mismatched retrieval mode,
invalid graph/source pins, and invalid subsets fail before provider execution.
Only validated `graph.json` and `manifest.json` artifact files are snapshotted;
unrelated neighboring files are excluded and symlinks/non-regular files rejected.
Actual provider/model, generation, source/graph identity and code are recorded;
credential values are not. Graph configuration uses the existing four
`AGENT_GRAPH_*` pins. Each ordinary trace's returned receipt is retained privately,
not exposed as an API field. These receipts attest the previous ordinary trace
write; their payload does not certify their own future write.

The first failure stops scheduling: that attempted action remains in results,
and remaining cases stay not-run. Each action has a flushed/fsynced `started` and
`finished` journal record. If a process dies after `started`, delivery/outcome is
unknown; preserve the journal and do not retry automatically. No implicit retries
are installed. A retest explicitly retains the entire earlier history:

```bash
python scripts/evaluate_week9.py --output-dir /private/runs/retest-unique-id \
  --execution-mode services --allow-paid-services --sid fresh-session-id \
  --case P01 --retest-run /private/runs/prior-run --retest-of prior-attempt-id
```

The command exits nonzero when the newly executed attempt fails. A correct answer
still requires explicit content review. It never derives audible full speech from
`completed`, HTTP acceptance, server audio-end, or an absent measurement.

## Independent summaries and comparisons

Each resolved version/settings group reports all attempts, first attempt per case,
explicit retests, and latest attempt per case. The pinned candidate group never
inherits an older commit's pass. All attempted eligible content, including failed
LLM/TTS/transport, blocked assessments and missing answers, remains in the confirmed
content denominator. F/E, technical K9 and L9 are outside it. Planned views expose
planned = attempted unique + unattempted not-run + unattempted blocked. Audio,
retrieval, behavior and measured latency are independent. Zero denominators have
null rates. Text-only end-to-end speech scope is unavailable.

```bash
python scripts/evaluate_week9.py --output-dir reports/week9/runs/comparison-unique-id \
  --import-run /private/reviewed-candidate --compare-baseline /private/reviewed-baseline
```

Pairing requires exact suite/question/rubric and source hashes, model/provider,
generation, source/service modes, runtime settings and controlled question order.
Comparisons retain the full union of declared planned cases, including jointly
unrun cases, and expose planned/attempted/unattempted coverage for each side,
paired-attempt coverage and incomplete counts for every assessment dimension.
Pairs identify both attempt IDs and actual answer/evidence/trace fields. Different
source/settings are unmatched with reasons. Missing reviews, blocked/not-run and
unknown audio are incomplete, never fabricated improvements. Content, retrieval,
flow and audio each report improved, regressed, unchanged pass/fail or incomplete.
Attribution is conservatively whole-system before/after, never graph-only ablation.

## Private actual-pipeline receipt hook

Set `AGENT_ACCEPTANCE_RECEIPT_DIR` in the **server's local environment** only when
retaining a private acceptance run. Default is off. The real queue calls `llm`,
which retains the helper's returned trace before existing response callbacks and
TTS enqueue. No endpoint or public API field is added; no raw trace is copied
into speech metadata. The directory must be private and owned (0700). Files are
0600, exclusive and named by SHA256(request_id); request ID and graph/context
provenance stay inside. Prior trace fsync failure is preserved as
`persistence.failed/evidence_recorded=false` while speech can continue.

The acceptance sink never rotates or overwrites earlier attempts. It refuses new
receipts at its fixed capacity (10,000 receipts; 10 MiB payload maximum), logs a
sanitized warning and returns false on retention failure. The payload attests
only the **prior** trace write; file/directory fsync must succeed before the sink
returns true. A partial file after a failed fsync does not prove durable receipt
retention. Keep the original JSONL and retained receipts private and copy them
into the acceptance run explicitly; ordinary bounded trace rotation alone cannot
preserve an entire acceptance history. Disk/permission/fsync failure means that
attempt lacks confirmed evidence, not that the consultation or audio passed.

`tests/test_week9_pipeline_receipt.py` exercises the real queue → llm → agent →
trace sink with fake provider I/O. It proves engineering integration and same
request identity, not paid service or human audio acceptance. Literal service
fault injection, stop/cancel/disconnect/restart under actual media and K9/L9 human
review remain operator work; no public fault hook is installed.


## Locked rubric limitations — 2026-12-12

K9-05 still expects `ok`/40000 for unqualified “nội thành”; retrieval needs the
city-qualified destination. K9-09 still expects prose damage classification;
typed return context remains required. K9-07 correctly exposes missing color and
color-stock facts. These are content cases and remain in their content cohort.
L9-08's blanket rejection of missing platform time conflicts with canonical valid
`received_at` fallback; live dispatcher freshness is a separate stricter policy.
L9-01 also omits reserved-prefix hashing. Original golds are unchanged. A revised
question/context/rubric needs reviewer agreement and a new hash/version, retaining
the old run. See [audit and exact observations](../reports/week9/integration-20261212/handoff_review.md).
No technical test, pure retrieval outcome or user attestation is an automatically
graded content/audio pass or an improvement claim.
