# Week 9 graph interface v1 — Toản implementation contract

Implemented engineering interface, dated 2026-12-06. This is **not** Quỳnh's
reviewed dictionary, production pack, gold answers, or acceptance/signoff.
The committed inputs under `tests/fixtures/week9/technical_fixture/` are
simulated, human-review-pending technical regression data. There is no
production `data/week9` package in this change.

## Build and load

```python
from agent.knowledge_graph import build_graph, load_graph, GraphValidationError

graph = build_graph(
    pack_dir, artifact_root,
    source_root=None,             # default: pack_dir; explicit local trust root
    transport_mode="strict",     # or explicit "lf_equivalent"
    profile="generic",            # or "current_catalog" completeness checks
)
graph = load_graph(
    artifact_dir, source_root=source_root,
    expected_graph_version=pinned_version,
    expected_source_hashes=pinned_hashes,
    transport_mode="strict",
)
```

`build_graph` returns a `KnowledgeGraph`, publishes to
`<artifact_root>/<graph_version>/{graph,manifest}.json`, and verifies/reuses an
existing version without overwriting it. A temporary sibling directory is
renamed only after complete input validation. Any failure raises
`GraphValidationError`; there is no catalog fallback or partial graph.
`load_graph` requires the source root and rechecks source bytes, digest,
directory name, manifest, supported versions, schema, fact provenance and
indexes. Pin both expected version and source hashes in runtime configuration
when integrating. Omitting pins still verifies integrity/current source bytes;
it does not assert that this is the operator's intended version.
`expected_source_hashes` is an exact map of **all** source IDs to
`{"raw_sha256": "…", "lf_sha256": "…"}`.

Graph identity is SHA256 of canonical UTF-8 JSON with sorted object keys,
compact separators, no nonfinite numbers and stable entity/fact/alias ordering.
Policy condition order is canonicalized. Versions inside the payload are
`week9-kg-v1`, `week9-builder-v1`, `nfc-casefold-space-v1`, and `store-rules-v1`.
Timestamps and checkout information occur only in the separate manifest.
Absolute checkout paths do not enter either artifact. Source paths remain
relative to the explicit source root. Build versions must change when builder
semantics change.

## Input package

Exactly these five package files are consumed, all UTF-8; sources may be beside
them or inside another explicit source root. CSV accepts LF/CRLF and normal
quoting, but rejects unexpected/missing/duplicate columns, blank or malformed
records, duplicate IDs and invalid JSON. Header order is the order shown.
Extra files in the directory are not imported.

`pack.json` has exactly `schema_version`, `pack_kind`, and `pack_id`.
`schema_version` is `week9-kg-v1`; `pack_kind` is `technical_fixture` or
`reviewed_handoff`; `pack_id` is a nonempty stable descriptive name.
**Neither `pack_kind` nor a successful import proves human review.** The graph
and manifest report `provenance_validated_human_review_unverified` even if the
input asserts `reviewed_handoff`. Input source review declarations are retained
as declarations, separately from provenance validation.

```csv
source_id,path,snapshot,raw_sha256,lf_sha256,data_type,review_status,reviewed_by,reviewed_at
entity_id,entity_type,label,source_id,source_selector
fact_id,subject_id,predicate,object_id,literal_value,value_type,unit,source_id,source_selector
alias,entity_id,source_id,source_selector,notes
```

These are respectively `knowledge_sources.csv`, `entities.csv`, `facts.csv`,
and `aliases.csv`. Nested JSON must be properly CSV-quoted. Literal cells are
canonical JSON (strings include JSON quotes). Exactly one of object/literal is
present; object facts have `value_type=entity` and empty unit. Empty CSV cells
mean absent, never false/zero. An empty string literal is unsupported.

Source snapshots accept `sha256:<64 lowercase hex>` content labels (must match
the declared raw hash), or a 40-character immutable Git object identifier with
optional `git:` prefix. The latter is a source declaration bound to verified
file hashes; the importer does not access Git history to establish that claim.
`HEAD`, `latest`, remote fetching, path traversal and symlink escape are rejected.
Source rows use `data_type=simulated|real`, `review_status=pending|reviewed`.
Pending rows have empty reviewer/time; reviewed declarations require a reviewer
and an ISO timestamp with timezone. Technical packs require simulated/pending
sources. The current fixture has no invented reviewer, date or source commit.

Raw SHA256 hashes exact bytes. LF SHA256 hashes UTF-8 decoded text replacing
CRLF and lone CR with LF, without stripping BOM/whitespace or Unicode
normalization. Strict mode requires both. LF-equivalent mode explicitly permits
raw mismatch only if LF matches. Declared hashes remain unchanged;
manifest `source_observations` records actual build hashes/mode/mismatch, and
`load_source_observations` on the returned graph records current load checks.
The latter is not written into the immutable manifest file. A newly declared
raw hash changes graph identity even for LF-equivalent content.

## Entities, selectors and facts

Types: `Product`, `Category`, `Feature`, `UseCase`, `PolicyClause`.
SourceDocument nodes are derived as `source:<source_id>`. Products and clauses
must have the exact selected source record ID. Other entity IDs are namespaced;
their labels equal selected text after NFC normalization. Each relation checks
its own source occurrence, even when a shared entity cites another occurrence.

Structured product sources are JSON lists with unique IDs and the existing
core fields: id/name/category/description/price_vnd/stock/warranty_months,
features/suitable_for string lists, and data_type. Numeric fields are exact
nonnegative integers, excluding booleans/floats. Each product's data_type must
match its source declaration. Additional source fields create no inferred facts.

```json
{"kind":"product_field","product_id":"SP001","field":"price_vnd"}
{"kind":"product_field","product_id":"SP001","field":"features","index":3}
{"kind":"policy_record","policy_id":"TEST-POLICY-FREE","field":"rule"}
```

Selector keys and fields are allowlisted; list indices must be nonnegative
in-bounds integers. Entity selectors use product `name`, policy `label`, or
category/features/suitable_for as appropriate. Arbitrary JSONPath/expressions
and index-only product pointers are unsupported. Source record ID, subject,
field, exact typed value and graph range must all agree. Another product's
equal price still fails (K9-12-style technical regression).

| Predicate | Subject → range | Source field | Type/unit |
|---|---|---|---|
| name | Product → literal | name | string / empty |
| description | Product → literal | description | string / empty |
| price_vnd | Product → literal | price_vnd | integer / VND |
| stock | Product → literal | stock | integer / piece |
| warranty_months | Product → literal | warranty_months | integer / month |
| IN_CATEGORY | Product → Category | category | entity / empty |
| HAS_FEATURE | Product → Feature | features[index] | entity / empty |
| SUITABLE_FOR | Product → UseCase | suitable_for[index] | entity / empty |
| policy_rule | PolicyClause → complete rule | rule | json / empty |

Unknown predicates, dangling nodes, wrong target labels/types, missing source,
and duplicate functional facts fail. `fact_id` is the evidence ID; use
`(graph_version, fact_id)` across versions. Generic imports may omit product
facts; consumers must report them missing. `current_catalog` requires all
source products, all five core literals and every original relation item.
Every PolicyClause always requires its rule. Missing color creates no negative
fact, parsed DPI, Brand, or other invented assertion.

Aliases retain original spelling and source selectors. Lookup normalizes NFC,
casefold and whitespace. Supported aliases are source product names or a name
substring with token boundaries. Identical duplicate rows fail. A normalized
alias shared by different IDs is a valid ambiguity set; callers must clarify
unless an explicit ID independently disambiguates.

## Policies

Only structured JSON policy sources are implemented. Each source record has
exactly `id`, `label`, `rule`. Rules have exactly `kind`, `scope`, `when`, `then`,
with store scope and `when.all` conditions containing field/op/value. The full
rule must match the selected structured source and the supported complete v1
shape. This is structural/provenance validation, **not** validation of an
interpretation of `data/store_policy.md`. That Markdown is not imported.

`agent.policy_rules.canonical_rule(rule)` validates and canonicalizes the five
v1 kinds:

- `free_shipping`: standard delivery and total >=300000 → fee 0.
- `standard_shipping_inner`: standard, total <300000, inner_hn_hcm → fee 20000.
- `standard_shipping_other`: standard, total <300000, outer_or_other → fee 30000.
- `express_shipping_inner`: express and inner_hn_hcm → fee 40000.
- `manufacturer_return`: days >=0 and <=7, manufacturer_fault true, box_present
  true, accessories_complete true, manual_present true, gift_state in
  [not_supplied, all_supplied_present], has_excluded_damage false →
  exchange_ratio `1_to_1`.

Duplicate/missing conditions, incorrect comparators, scope, types, thresholds
or outcomes fail, even if an incomplete source and fact agree. Current v1
shapes are fixed; different policies need an explicitly versioned interface
update, not guesswork from labels. Technical `has_excluded_damage` is a typed
request input; no extractor or interpretation of return/warranty damage prose
is claimed. A future reviewed source must define the exclusion mapping before
production use.

`evaluate_rule(rule, context)` returns `applicable`, `inapplicable`, or
`need_more_context`. Missing/None values remain unknown; an explicitly false
condition establishes inapplicability; all conditions true establish
applicability. Context types are exact (1 cannot stand in for True). Inputs may
be recursively frozen mappings/tuples. The helper evaluates one rule; callers
must detect conflicting applicable shipping rules and preserve all conditions
when rendering evidence.

## Immutable retrieval boundary

`KnowledgeGraph` is a frozen dataclass; all nested maps are read-only and lists
are tuples. It exposes:

- `graph_version`; `entities[entity_id]`, including derived SourceDocument nodes;
  `facts[fact_id]`, `sources[source_id]`, `aliases` and `manifest`.
- `outgoing[subject_id]` and `incoming[object_id]`: relation evidence-ID tuples.
- `literals[subject_id][predicate]`: literal evidence-ID tuples; each fact has
  typed `literal_value`, empty `object_id`, source ID and parsed selector.
- `alias_index[normalized_alias]`: sorted ID tuples;
  `resolve_alias(text)` returns a tuple with zero, one or multiple IDs.
- `source_membership["source:" + source_id]`: policy-rule evidence-ID tuples,
  explicitly derived provenance links. These are not invented relation facts.

Indexes are reproduced from verified facts during load and must match stored
indexes exactly. Missing keys mean no evidence, not a default value. Task 4
must traverse these indexes/facts and retain actual evidence IDs; decorating
`select_products()` output does not establish graph retrieval.

## Reproduction and technical limitations

```bash
python tests/fixtures/week9/generate_technical_fixture.py
python scripts/build_week9_graph.py \
  --pack tests/fixtures/week9/technical_fixture \
  --artifact-root .week9-build --profile current_catalog
python -m unittest tests.test_knowledge_graph -v
```

The generator copies `data/products.json` byte-for-byte and writes separate,
visibly technical policy records. It does not write `data/week9`, Quỳnh's
dictionary, gold cases, review reports or signatures. Generated runtime graph
artifacts stay under ignored `.week9-build`; committed CSV/JSON inputs and the
generator reproduce them. No network, dependencies, Gemini, TTS, avatar or
collector integration is part of Task 3. Source review and production handoff
remain deferred; successful technical tests do not establish acceptance.
