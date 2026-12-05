# Week 9 request-scoped retrieval and trace

Engineering integration dated 2026-12-06. Technical fixtures are simulated,
human-review-pending regression inputs. This integration does not establish
Quỳnh review, production handoff, gold answers or heard-avatar acceptance.

## Interfaces and mode configuration

The legacy entry point remains exactly `answer_question(session_id, question)`.
It returns only `answer`, `product_ids`, `status`, with the existing statuses
`ok`, `need_clarification`, `no_data`, `error`. Its request ID is freshly generated.
The processor calls the internal boundary instead:

```python
from agent.service import answer_question_with_trace

response, trace = answer_question_with_trace(
    session_id, question,
    request_id=server_owned_request_id,
    origin_reference=None,  # optional source/live_id/comment_id/capture_reference
    policy_context=None,    # optional exact Task 4 typed policy inputs
)
```

`llm_response` explicitly passes `datainfo['_timing']['request_id']` inside the
processor thread. A direct legacy processor call without timing gets a fresh ID.
Comment metadata supplies only the allowlisted origin reference; the private
trace is never attached to speech metadata, comment API responses or callbacks.
There is no global last trace and no request context inherited implicitly across
threads. Cancellation is checked before the agent and again before callbacks/TTS;
late provider completions cannot enqueue speech after cancellation.

`AGENT_RETRIEVAL_MODE` defaults to **`json_baseline`** for existing callers.
That mode uses the existing JSON selector and full catalog/policy formatter,
wrapped in the retrieval contract's canonical context JSON. It claims no graph
evidence. A graph run requires explicit `AGENT_RETRIEVAL_MODE=graph` and all of:

| Variable | Meaning |
|---|---|
| `AGENT_GRAPH_ARTIFACT_DIR` | Local immutable graph artifact version directory |
| `AGENT_GRAPH_SOURCE_ROOT` | Explicit local source trust root |
| `AGENT_GRAPH_VERSION` | Pinned intended graph version digest |
| `AGENT_GRAPH_SOURCE_HASHES` | Exact JSON map of every source ID to raw/LF SHA256 pins |

For example, the *shape* of the hashes setting is
`{"catalog":{"raw_sha256":"<digest>","lf_sha256":"<digest>"},"policy":{"raw_sha256":"<digest>","lf_sha256":"<digest>"}}`.
Use actual pins from an intentionally selected graph and its verified manifest;
do not copy this illustrative value. Build/load details and the distinction
between provenance validation and human review are in `week9_graph_contract.md`.
Hash pins alone are not evidence of human review.

Every graph request reloads with the existing `load_graph` and verifies the
intended version, complete source pins and current source bytes before creating
a provider client. Missing/invalid/stale configuration returns public `error`
and a private retrieval error; no fallback or cached success is used. Unknown
retrieval modes fail similarly. Existing provider/key/model/base-URL selection
remains in place; no new dependency or provider is introduced.

In graph mode model product IDs must belong to **both** verified graph Product
entities and that request's retrieved `final_ids`. The default JSON catalog does
not constrain valid graph Product IDs. A model `ok` cannot promote retrieval
`missing_facts`, `no_data` or `need_clarification`; invalid output returns safe
`error`. This validates schema, IDs and incomplete-evidence status, not arbitrary
natural-language factual correctness. Source-grounded context, every independent
subquery and its constraints, and complete conditional policy rules reach the
model. Natural return prose fields remain unknown; bare/negated/alternative
shipping destinations retain Task 4's conservative behavior. The complete
manufacturer return rule retains all eight conditions. No deterministic natural
K9-09 damage classification or acceptance is claimed.

## Private trace and persistence receipt

`trace` contains request/session IDs, timezone-aware creation time, allowlisted
origin references when known, the detached `RetrievalResult.to_dict()` including
query, source versions/hashes, graph metadata in context, subqueries, entities,
actual fact IDs/records, traversal/derived provenance links, filters, policy
rules/evaluations, exact model context and its SHA256, plus final public response,
mode/outcomes/reasons, provider/model/call-attempt flag and retrieval/provider/total
timing in milliseconds. `total_ms` ends just before persistence. No API key,
provider exception body, raw provider failure response or arbitrary metadata is
recorded. Error categories are sanitized in logs and traces.

The trace has three distinct observations:

- `retrieval.outcome` and top-level `outcome` describe retrieval and the validated
  model/service response. An `ok` response is not proof of semantic correctness.
- Returned `persistence.status=written` confirms the sink's append/flush/fsync
  completed. `evidence_recorded=true` requires this receipt plus a matched graph
  retrieval and `ok` response. It is not a human-review or acceptance verdict.
- `speech_delivery=not_observed` is always explicit here. Existing audio lifecycle
  events and human listening are separate evidence; a completed model call after
  cancellation is not proof of spoken output.

To avoid an on-disk success claim when fsync fails, **JSONL stores the prewrite
snapshot**, with `persistence.status=pending` and `evidence_recorded=false`.
Only the helper's returned receipt can say written; it is not attached to public
responses. Reading a stored row alone must not be counted as a durable receipt,
policy acceptance or speech success. After an I/O failure a partial/unsynced row
may remain; offline consumers must reject malformed rows and cannot infer a
successful receipt from `outcome=ok`.

`AGENT_TRACE_DIR` selects storage; unset defaults to the repository's
`.week9-build/private-traces`. Relative configured paths use the process working
directory. The sink requires a user-owned private directory (0700), opens only
user-owned regular single-link files with no final symlink following and sets
0600 permissions. It serializes threads and uses a nonblocking cross-process
file lock. Records larger than 10 MiB are rejected; `retrieval.jsonl` rotates to
`retrieval.jsonl.1` so at most two 10 MiB logs and one lock file remain. Rotation
is size-based and older evidence is discarded; export needed private evidence
before that bound is reached. Storage errors/lock contention warn without private
exception details, return `persistence.status=failed`, set evidence false, and do
not change the public answer or speech lifecycle. Disk operations are local and
synchronous; lock acquisition is bounded, but a stalled filesystem remains an
operational dependency. Traces contain private queries/answers: keep the directory
local and outside public serving/export paths.

## Verification and pending external gates

Deterministic tests replace only external provider completions for the service
boundary, use real verified technical graph artifacts, and exercise concurrent
requests with distinct evidence. Existing queue/callback/error/cancellation/TTS
lifecycle tests target the internal tuple helper where they replace the service.
No production mock-detection branch is used.

Real Gemini + configured graph context, actual quota/mode/answer/trace capture and
heard avatar (`wav2lip256_avatar1`, Viettel `hn-leyen`, WebRTC) remain pending
external gates. The parent preflight reports missing Gemini/LLM/Viettel/comment
credentials and no listener at `127.0.0.1:8010`. No fake-key network trial, copied
`.env`, new service startup or media change was made to substitute for those gates.
