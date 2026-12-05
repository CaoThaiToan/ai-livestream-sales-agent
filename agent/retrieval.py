"""Request-scoped retrieval contract and explicit graph / JSON baseline dispatch."""
from collections.abc import Mapping
from dataclasses import dataclass, fields
import hashlib
import json
from types import MappingProxyType


def plain(value):
    """JSON-compatible copy of frozen values, including retrieval dataclasses."""
    if hasattr(value, '__dataclass_fields__'):
        return {f.name: plain(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


def freeze(value):
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


def canonical_json(value):
    return json.dumps(plain(value), ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False)


@dataclass(frozen=True)
class SubqueryResult:
    query: str
    outcome: str
    reason: str = ''
    constraints: tuple = ()
    resolved_entity_ids: tuple = ()
    candidate_ids: tuple = ()
    final_ids: tuple = ()
    evidence_ids: tuple = ()
    evidence: tuple = ()
    traversal: tuple = ()
    literal_reads: tuple = ()
    checks: tuple = ()
    required_facts: tuple = ()
    missing_facts: tuple = ()
    policy_evaluations: tuple = ()


@dataclass(frozen=True)
class RetrievalResult:
    mode: str
    outcome: str
    reason: str
    query: str
    request_id: str
    graph_version: str = ''
    source_versions: Mapping = None
    subqueries: tuple = ()
    context: str = ''
    context_sha256: str = ''

    def to_dict(self):
        """A detached JSON-safe trace payload; no thread-global state."""
        return plain(self)


def make_result(mode, outcome, reason, query, request_id, *, graph_version='',
                source_versions=None, subqueries=(), context=None):
    context_text = canonical_json(context if context is not None else {'evidence': []})
    return RetrievalResult(mode, outcome, reason, query, request_id, graph_version,
                           freeze(source_versions or {}), tuple(subqueries), context_text,
                           hashlib.sha256(context_text.encode('utf-8')).hexdigest())


def retrieve(query, request_id, *, mode='graph', graph=None, catalog=None,
             policy_context=None, graph_error=None):
    if mode not in ('graph', 'json_baseline'):
        return make_result(mode, 'error', 'Unsupported retrieval mode', query, request_id)
    if mode == 'graph':
        if graph_error is not None or graph is None:
            return make_result(mode, 'error', str(graph_error or 'Graph not configured'), query, request_id)
        from agent.graph_retriever import GraphRetriever
        return GraphRetriever(graph).retrieve(query, request_id, policy_context=policy_context)
    # This legacy comparison mode deliberately retains the old selector, including
    # its old one-budget parsing and full policy prose. It claims no graph evidence.
    from agent.query import select_products
    from agent.catalog import default_catalog
    catalog = catalog if catalog is not None else default_catalog
    try:
        products, instructions = select_products(catalog, query)
        ids = tuple(p['id'] for p in products)
        subquery = SubqueryResult(query, 'matched' if ids else 'no_matches', instructions,
                                  candidate_ids=ids, final_ids=ids)
        return make_result(mode, subquery.outcome, instructions, query, request_id,
                           subqueries=(subquery,),
                           context={'baseline_context': catalog.format_context_for_prompt(products),
                                    'instructions': instructions, 'evidence': []})
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return make_result(mode, 'error', str(exc), query, request_id)
