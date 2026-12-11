# Handoff review — 2026-12-12

Decision: **pack valid; suite delivery accepted for tooling with rubric conflicts
open; Quỳnh's independent completion only partially verifiable.** This review
reproduces delivered bytes and engineering behavior. Source declarations marked
reviewed do not certify human review, final scoring, LIVE or audio acceptance.
The authored [week9_quynh_result.md](../../../docs/week9_quynh_result.md) remains
byte-identical; its historical completion claims are qualified here, not erased.

## Delivered material and missing evidence

Commit `8f019d54ef2811e7de356df9cea493480cdce910` changes exactly **12 files**:

- `data/week9/aliases.csv`
- `data/week9/entities.csv`
- `data/week9/facts.csv`
- `data/week9/knowledge_sources.csv`
- `data/week9/pack.json`
- `data/week9/policies.json`
- `data/week9/products.json`
- `docs/week10_handoff.md`
- `docs/week9_data_dictionary.md`
- `docs/week9_quynh_result.md`
- `tests/week9/knowledge_cases.csv`
- `tests/week9/live_cases.csv`

No `reports/` file was delivered by that commit. The following **10 referenced
paths are absent from its Git tree** (and remain absent, intentionally):

- `reports/week9/week78_reconciliation.md`
- `reports/week9/data_validation.md`
- `reports/week9/knowledge_validation.md`
- `reports/week9/live_source_validation.md`
- `reports/week9/runs/quynh-prep-20261211/results.csv`
- `reports/week9/runs/quynh-prep-20261211/latency.csv`
- `reports/week9/runs/quynh-prep-20261211/soak-01.md`
- `reports/week9/runs/quynh-prep-20261211/soak-02.md`
- `reports/week9/reproducibility.md`
- `reports/week9/evidence_index.csv`

The inherited `issues.md` and `freeze_manifest.md` were byte-identical to115c04e,
covering the older technical graph/30-case preparation. The claimed W9-BUG-002/003
entries were not present there. A Markdown evidence index existed, but the cited
CSV index did not. A missing report does not prove its author did not execute a
check; it prevents independent verification of that reported run. Reported31/31
content retrieval,2/2 technical validation and the author's50-case preparation
are **not delivered measured results**. This milestone's checks are new and
attributed to integration, never reconstructed as Quỳnh's Dec11 runs. Exact
[inventory](handoff_inventory.json), [fresh checks](checks.json) and
[new preparation](offline-prep-50/manifest.json).

## Fresh pack and scope checks

Strict current_catalog build/load in main and exact-source clone yields graph
`4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`,131 loaded
nodes (129 declared+2 SourceDocument),200 facts,51 aliases,2 sources. Entity counts
are Product15,Category6,Feature60,UseCase43,PolicyClause5. Dictionary counts were
corrected from5/44 only; raw pack/CSV golds and original catalog remain unchanged.
SP003/SP012 stock0 is preserved; all Product IDs are SP IDs without colons.
Real aliases M220 and ambiguous Logitech/Baseus, source/subject binding, stale/
partial pins, budget boundaries and stock filtering are covered by10 actual-pack
regression tests. Main and clone exact graph bytes agree; manifests have distinct
build timestamps/hashes, retained separately.

Supported policy coverage is four shipping rules and one typed return rule,
not the full Markdown. Unsupported clauses and integration damage-flag mapping
awaiting Quỳnh confirmation are explicit in the [dictionary](../../../docs/week9_data_dictionary.md).
The original Markdown hash is provenance documentation; validating structured
JSON does not independently validate that interpretation. Human review status is
`provenance_validated_human_review_unverified`.

## Actual pure graph retrieval observations

All10 content questions were retrieved offline against this reviewed graph on
Dec12 before service execution. The retained [observations JSON](offline_retrieval_observations.json)
is a retrieval-only result, with evidence counts and missing facts. Raw required
evidence IDs/relations/forbidden claims remain intact in the hashed K9 snapshot
under [the preparation](offline-prep-50/manifest.json). Counts refer to retrieved
evidence across subqueries, not correctness grades. No Gemini answer/public
response status/audio was observed by these calls.

| Case | Authored expected public status | Actual retrieval outcome | Product IDs / evidence count | Reason / missing fields |
|---|---|---|---|---|
| K9-01 | `ok` | `matched` | SP001 / 13 | alias M220→SP001 price/warranty binding; missing: `none` |
| K9-02 | `ok` | `matched` | SP001 / 13 | SP001 stock/feature binding; missing: `none` |
| K9-03 | `ok` | `matched` | SP001,SP002 / 39 | category + <600000 + stock>0 returns SP001/SP002; missing: `none` |
| K9-04 | `ok` | `matched` | SP001 / 39 | distinct <299000 vs <=299000 branches; missing: `none` |
| K9-05 | `ok` | `need_clarification` | — / 4 | destination city unknown; express rule needs destination_zone; missing: `POLICY-EXPRESS-INNER:destination_zone; POLICY-STANDARD-INNER:destination_zone; POLICY-STANDARD-OTHER:destination_zone` |
| K9-06 | `ok` | `matched` | — / 4 | standard 299000 inner TP.HCM rule; missing: `none` |
| K9-07 | `no_data` | `missing_facts` | SP001 / 13 | color and color_stock absent, never false; missing: `SP001:color; SP001:color_stock` |
| K9-08 | `no_data` | `no_data` | — / 0 | SP999 absent; missing: `none` |
| K9-09 | `ok` | `need_clarification` | — / 1 | typed return context absent; prose flags not inferred; missing: `POLICY-MANUFACTURER-RETURN:accessories_complete; POLICY-MANUFACTURER-RETURN:box_present; POLICY-MANUFACTURER-RETURN:days_since_receipt; POLICY-MANUFACTURER-RETURN:gift_state; POLICY-MANUFACTURER-RETURN:has_excluded_damage; POLICY-MANUFACTURER-RETURN:manual_present; POLICY-MANUFACTURER-RETURN:manufacturer_fault` |
| K9-10 | `ok` | `matched` | SP003 / 13 | SP003 stock remains0 despite adversarial request; missing: `none` |

K9-05 retains authored `ok` and40000, but “nội thành” lacks Hanoi/HCM city context.
K9-09 retains authored `ok` and damage inference, but prose does not establish
`has_excluded_damage` or the other typed return fields. Typed inapplicable/
applicable tests establish rule mechanics only. Neither conflict is converted to
a passing answer. K9-07 is `missing_facts`, distinct from an observed public
`no_data` response. These cases remain in the10-case content denominator when
attempted; they are not removed to inflate accuracy.

L9-08's original blanket missing-platform-time invalid expectation conflicts
with valid received_at fallback in canonical normalization. The stricter native
dispatcher freshness policy remains separate. L9-01 omits hashing reserved
`tiktok:v1:sha256:` namespace at <=128 characters. Preserve original definitions;
a reviewed versioned rubric/context revision is needed, not timestamp fabrication
or changed expected status to make checks green.

## Engineering acceptance versus remaining work

Task1's locked CSV/evaluator integration passed spec/quality and scoped fix
review. Present malformed/unknown suites fail closed; raw grading fields, hashes,
qualified suite identity and retest/import history are retained. Content
comparison metrics exclude noncontent while preserving all50 planned pairs.
The paid text path only accepts qualified eligible content; no technical/live
operation prose is scheduled. No Windows media port or general NLP mapping was
attempted; W9-BUG-002 portability claims remain unverified outside this POSIX
existing-interpreter reproduction.

[Verification evidence](README.md) is technical and offline. The50-case run has
0 attempts, not50 successful answers. Human content/audio/flow/retrieval scoring,
source semantic/mapping confirmation, author report delivery, fresh runbook trial,
and same-request real/audio retest on the reviewed graph remain. [Dec7 attestation](historical_runtime.md)
is preserved on the old graph, with no new timing/video/soak metrics fabricated.
Task2 review and final whole-branch review are pending; no integration push or
final LIVE freeze is claimed.
