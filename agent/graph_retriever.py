"""Deterministic graph traversal, source evidence and conservative query parsing.

This is a bounded Vietnamese technical query interface, not a general semantic
parser. Typed policy_context is the authoritative eligibility input; prose never
sets return-condition booleans. No policy default or JSON catalog fallback.
"""
from collections.abc import Mapping
import re

from agent.conversation import introduction
from agent.knowledge_graph import normalize_alias
from agent.policy_rules import canonical_rule, evaluate_rule
from agent.query import BUDGET_PATTERN, CATEGORY_NAMES, _models, _read_budget
from agent.retrieval import SubqueryResult, freeze, make_result, plain


class EvidenceError(ValueError):
    """An index references evidence with a broken binding."""


_POLICY_TYPES = {
    'delivery_type': str, 'order_total_vnd': int, 'destination_zone': str,
    'days_since_receipt': int, 'manufacturer_fault': bool, 'box_present': bool,
    'accessories_complete': bool, 'manual_present': bool, 'gift_state': str,
    'has_excluded_damage': bool,
}
_POLICY_ENUMS = {
    'delivery_type': {'standard', 'express'},
    'destination_zone': {'inner_hn_hcm', 'outer_or_other'},
    'gift_state': {'not_supplied', 'all_supplied_present', 'missing_supplied'},
}
_FEATURES = (
    ('không dây', ('không dây', 'wireless', 'bluetooth', '2.4g')),
    ('có dây', ('dây cáp', 'cáp usb', 'có dây', 'jack cắm')),
    ('bluetooth', ('bluetooth',)), ('chống ồn', ('chống ồn',)),
)
_USE_CASES = (('văn phòng', ('văn phòng',)), ('chơi game', ('game',)),
              ('học trực tuyến', ('học trực tuyến',)))


def _condition_outcome(condition, context):
    actual = context.get(condition['field'])
    if actual is None:
        return 'unknown'
    expected = condition['value']
    passed = {'eq': lambda: actual == expected, 'lt': lambda: actual < expected,
              'lte': lambda: actual <= expected, 'gt': lambda: actual > expected,
              'gte': lambda: actual >= expected, 'in': lambda: actual in expected}[condition['op']]()
    return 'pass' if passed else 'fail'


def _contains(text, phrase):
    return re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', text) is not None


def _product_requirements(text):
    """Parse supported requirement families separately from product/category scope."""
    # This exact equivalent is supported; other explicit negations stay unknown.
    text = re.sub(r'(?<!\w)không có dây(?!\w)', 'không dây', text)
    requested_features = []
    negated = []

    def is_negated(match):
        return bool(re.search(r'\b(?:không|chưa)(?:\s+(?:cần|muốn|dùng|phải|có))*\s+$',
                              text[:match.start()]))

    for term, options in _FEATURES:
        matches = list(re.finditer(r'(?<!\w)' + re.escape(term) + r'(?!\w)', text))
        if not matches:
            continue
        negative = any(is_negated(match) for match in matches)
        requested_features.append((term, () if negative else options))
        if negative:
            negated.append('negated_feature:' + term)
    dpi = re.search(r'\b(\d+)\s*dpi\b', text)
    if dpi:
        negative = is_negated(dpi)
        requested_features.append((dpi[0], () if negative else (dpi[0],)))
        if negative:
            negated.append('negated_feature:' + dpi[0])
    requested_uses = [(term, options) for term, options in _USE_CASES if _contains(text, term)]
    unsupported = list(negated)
    for term in ('chống nước', 'chống bụi', 'sạc không dây', 'wifi'):
        if _contains(text, term):
            unsupported.append('feature:' + term)
    if re.search(r'\bmàu\b|\b(?:đen|trắng|hồng|đỏ|xanh)\b', text):
        unsupported.append('color')
        if re.search(r'\b(?:kho|còn|bao nhiêu)\b', text):
            unsupported.append('color_stock')
    if 'tương thích' in text or re.search(r'\bps[45]\b', text):
        unsupported.append('compatibility')
    return dict(features=tuple(requested_features), uses=tuple(requested_uses), unsupported=tuple(unsupported))


def _policy_context(text, supplied):
    context = {}
    # Only unambiguous shipping phrases are extracted. In particular a city
    # mention, fee amount or day bound does not imply eligibility/destination.
    standard = bool(re.search(r'\b(?:tiêu chuẩn|giao thường)\b', text))
    express = 'hỏa tốc' in text
    negated_delivery = bool(re.search(r'\b(?:không|chưa)\s+(?:giao\s+)?(?:tiêu chuẩn|giao thường|hỏa tốc)\b', text))
    if standard != express and not negated_delivery:
        context['delivery_type'] = 'standard' if standard else 'express'
    inner = re.search(r'nội thành\s+(?:hà nội|hn|hcm|tp\.?\s*hcm|hồ chí minh)\b', text)
    other = re.search(r'\b(?:ngoại thành|tỉnh khác)\b', text)
    destinations = [match for match in (inner, other) if match is not None]
    # Prose only establishes one affirmative zone. Any preceding negation is
    # conservatively unknown; opposing zone mentions never imply precedence.
    negated_zone = destinations and re.search(r'\b(?:không|chưa)\b', text[:min(m.start() for m in destinations)])
    if bool(inner) != bool(other) and not negated_zone:
        context['destination_zone'] = 'inner_hn_hcm' if inner else 'outer_or_other'
    amounts = list(re.finditer(r'\bđơn(?: hàng)?(?: đúng)?\s+(\d+(?:[.,]\d+)*)\s*(triệu|nghìn|ngàn|vnđ|vnd|đồng|tr|k|đ)?(?!\w)', text))
    if len(amounts) == 1:
        parsed = _read_budget('tối đa ' + amounts[0][1] + (amounts[0][2] or ''))
        if parsed:
            context['order_total_vnd'] = parsed[0]
    if supplied is not None:
        if not isinstance(supplied, Mapping):
            raise ValueError('policy_context must be a mapping')
        for key, value in supplied.items():
            if key not in _POLICY_TYPES:
                raise ValueError('unknown policy_context field: ' + str(key))
            if value is None:
                context[key] = None
                continue
            if type(value) is not _POLICY_TYPES[key]:
                raise ValueError('invalid policy_context type: ' + key)
            if key in _POLICY_ENUMS and value not in _POLICY_ENUMS[key]:
                raise ValueError('unsupported policy_context value: ' + key)
            if key == 'order_total_vnd' and value < 0:
                raise ValueError('negative order total')
            if key in context and context[key] is not None and context[key] != value:
                raise ValueError('conflicting policy_context: ' + key)
            context[key] = value
    return context


class _Evidence:
    """One subquery's accumulation, never shared between requests."""
    def __init__(self, graph):
        self.graph = graph
        self.facts = {}
        self.traversal = []
        self.reads = []
        self.checks = []
        self.required = set()
        self.missing = set()

    def fact(self, evidence_id, subject=None, predicate=None, obj=None):
        fact = self.graph.facts.get(evidence_id)
        if fact is None or fact.get('fact_id') != evidence_id:
            raise EvidenceError('missing or mismatched evidence: ' + evidence_id)
        if ((subject is not None and fact['subject_id'] != subject)
                or (predicate is not None and fact['predicate'] != predicate)
                or (obj is not None and fact['object_id'] != obj)):
            raise EvidenceError('index/fact binding mismatch: ' + evidence_id)
        if fact['source_id'] not in self.graph.sources or not fact['source_selector']:
            raise EvidenceError('missing evidence provenance: ' + evidence_id)
        self.facts[evidence_id] = fact
        return fact

    def literal(self, subject, predicate, required=True):
        key = subject + ':' + predicate
        if required:
            self.required.add(key)
        ids = self.graph.literals.get(subject, {}).get(predicate, ())
        if not ids:
            if required:
                self.missing.add(key)
            return None
        if len(ids) != 1:
            raise EvidenceError('nonfunctional literal: ' + key)
        fact = self.fact(ids[0], subject, predicate, '')
        read = dict(subject_id=subject, predicate=predicate, evidence_id=ids[0], value=fact['literal_value'])
        if read not in self.reads:
            self.reads.append(read)
        return fact['literal_value']

    def relations(self, subject):
        facts = []
        for eid in self.graph.outgoing.get(subject, ()):
            fact = self.fact(eid, subject=subject)
            if not fact['object_id'] or fact['object_id'] not in self.graph.entities:
                raise EvidenceError('invalid outgoing relation: ' + eid)
            if eid not in self.graph.incoming.get(fact['object_id'], ()):
                raise EvidenceError('missing reverse relation: ' + eid)
            facts.append(fact)
            self.step(subject, fact['predicate'], eid, fact['object_id'])
        return facts

    def step(self, start, relation, eid, end, derived=False):
        step = dict(from_id=start, relation=relation, evidence_id=eid, to_id=end, derived=derived)
        if step not in self.traversal:
            self.traversal.append(step)

    def check(self, subject, field, op, expected, actual, outcome, ids=()):
        self.checks.append(dict(subject_id=subject, field=field, op=op, expected=expected,
                                actual=actual, outcome=outcome, evidence_ids=tuple(ids)))

    def result(self, query, outcome, reason='', **kwargs):
        return SubqueryResult(query=query, outcome=outcome, reason=reason,
                              evidence_ids=tuple(sorted(self.facts)),
                              evidence=tuple(freeze(self.facts[e]) for e in sorted(self.facts)),
                              traversal=tuple(freeze(s) for s in self.traversal),
                              literal_reads=tuple(freeze(r) for r in self.reads),
                              checks=tuple(freeze(c) for c in self.checks),
                              required_facts=tuple(sorted(self.required)),
                              missing_facts=tuple(sorted(self.missing)), **kwargs)


class GraphRetriever:
    def __init__(self, graph):
        self.graph = graph

    def retrieve(self, query, request_id, *, policy_context=None):
        """Return evidence-only context; errors retain graph mode and no success."""
        try:
            if not isinstance(query, str) or not query.strip():
                raise ValueError('query must be nonempty text')
            if not isinstance(request_id, str) or not request_id.strip():
                raise ValueError('request_id must be nonempty text')
            text = normalize_alias(query)
            context = _policy_context(text, policy_context)
            shipping = bool(re.search(r'\b(?:ship|shipping|giao hàng|vận chuyển|hỏa tốc|giao tiêu chuẩn)\b', text))
            returns = bool(re.search(r'\b(?:đổi trả|đổi hàng|đổi 1|được đổi|chính sách đổi)\b', text))
            subqueries = []
            if shipping or returns:
                subqueries.append(self._policies(query, text, context, shipping, returns))
            # Mixed product / policy questions keep both independent evidence sets.
            has_product = bool(re.search(r'\bsp\d+\b', text)) or bool(self._categories(text)) or bool(self._aliases(text)[0])
            if not subqueries or has_product:
                budgets = list(BUDGET_PATTERN.finditer(text))
                if budgets:
                    previous = 0
                    inherited = ''
                    inherited_requirements = {}
                    for index, match in enumerate(budgets):
                        end = budgets[index+1].start() if index+1 < len(budgets) else len(text)
                        prefix = text[previous:match.start()]
                        local = re.split(r'\s+(?:so với|còn|và)\s+|;', prefix)[-1] + text[match.start():match.end()]
                        # Scope after a budget (e.g. "dưới 600k cho văn phòng") belongs to this subquery.
                        suffix = re.split(r'\s+(?:so với|còn|và)\s+|;', text[match.end():end])[0]
                        local += suffix
                        local_requirements = _product_requirements(local)
                        if self._has_scope(local):
                            scope = local
                            requirements = local_requirements
                        else:
                            scope = inherited
                            # A new explicit requirement replaces its own family;
                            # omitted families retain the shared comparison constraint.
                            requirements = {key: value or inherited_requirements.get(key, ())
                                            for key, value in local_requirements.items()}
                        inherited = scope
                        inherited_requirements = requirements
                        subqueries.append(self._products(local, scope or local, _read_budget(match[0]),
                                                         requirements=requirements))
                        previous = match.end()
                else:
                    subqueries.append(self._products(query, text, None))
            outcomes = {s.outcome for s in subqueries}
            outcome = next((o for o in ('error', 'need_clarification', 'missing_facts', 'no_data') if o in outcomes),
                           'matched' if 'matched' in outcomes else 'no_matches')
            evidence = {e['fact_id']: e for sub in subqueries for e in sub.evidence}
            sources = {sid: {'snapshot': source['snapshot'], 'raw_sha256': source['raw_sha256'],
                             'lf_sha256': source['lf_sha256'], 'data_type': source['data_type'],
                             'review_status': source['review_status']} for sid, source in self.graph.sources.items()}
            payload = dict(graph_version=self.graph.graph_version, source_versions=sources,
                           graph_metadata={key: self.graph.manifest[key] for key in ('versions', 'pack_kind', 'review_status', 'reproduction')},
                           review_status='provenance_validated_human_review_unverified',
                           evidence=[evidence[e] for e in sorted(evidence)],
                           subqueries=[{key: value for key, value in plain(sub).items() if key != 'evidence'} for sub in subqueries])
            # Target labels are verified graph node labels; include them only for retrieved edges.
            payload['relation_targets'] = {e['object_id']: self.graph.entities[e['object_id']]['label']
                                           for e in evidence.values() if e['object_id']}
            return make_result('graph', outcome, '; '.join(s.reason for s in subqueries if s.reason), query,
                               request_id, graph_version=self.graph.graph_version, source_versions=sources,
                               subqueries=subqueries, context=payload)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            return make_result('graph', 'error', str(exc), query, request_id,
                               graph_version=getattr(self.graph, 'graph_version', ''))

    def _aliases(self, text):
        matches = [(alias, ids) for alias, ids in self.graph.alias_index.items() if _contains(text, alias)]
        # Full supported name wins over its own contained aliases; disjoint mentions remain.
        matches = [(alias, ids) for alias, ids in matches
                   if not any(alias != other and _contains(other, alias) for other, _ in matches)]
        ids = sorted({eid for _, values in matches for eid in values})
        return tuple(ids), any(len(values) > 1 for _, values in matches)

    def _categories(self, text):
        found = []
        for phrase, label in CATEGORY_NAMES:
            if phrase == 'chuột' and ('lót chuột' in text or 'di chuột' in text):
                continue
            if _contains(text, phrase):
                found.append((phrase, label))
        if 'di chuột' in text and not any(p == 'lót chuột' for p, _ in found):
            found.append(('lót chuột', 'Giá đỡ & Phụ kiện bàn làm việc'))
        return found

    def _has_scope(self, text):
        return bool(self._categories(text) or self._aliases(text)[0] or re.search(r'\bsp\d+\b', text))

    def _resolve(self, text):
        explicit = sorted({s.upper() for s in re.findall(r'\bsp\d+\b', text)})
        if explicit:
            unknown = [eid for eid in explicit if self.graph.entities.get(eid, {}).get('entity_type') != 'Product']
            return tuple(explicit), 'no_data' if unknown else ''
        aliases, ambiguous = self._aliases(text)
        if ambiguous:
            return aliases, 'need_clarification'
        models = _models(text) - {'ps4', 'ps5'}
        found = set(aliases)
        unknown = set(models)
        specifications = set()
        for eid, entity in self.graph.entities.items():
            label = normalize_alias(entity['label'])
            if entity['entity_type'] in ('Feature', 'UseCase'):
                specifications.update(_models(label))
            if entity['entity_type'] != 'Product':
                continue
            tokens = _models(label)
            numeric_model = any(_contains(text, token) for token in re.findall(r'\b\d{4,}\b', label))
            phrase_model = any(phrase in label and phrase in text for phrase in ('deathadder essential', 'i-wok 3'))
            if tokens & models or numeric_model or phrase_model:
                found.add(eid)
                unknown -= tokens
        if unknown - specifications:
            return (), 'no_data'
        return tuple(sorted(found)), ''

    def _products(self, query, scope, budget, *, requirements=None):
        ev = _Evidence(self.graph)
        text = normalize_alias(query)
        named, resolution = self._resolve(scope)
        constraints = []
        if budget:
            constraints.append(freeze(dict(field='price_vnd', op='lte' if budget[1] else 'lt', value=budget[0])))
        if resolution:
            return ev.result(query, resolution, 'Unknown product ID/model or ambiguous alias',
                             constraints=tuple(constraints), resolved_entity_ids=named)
        candidates = set(named)
        categories = self._categories(scope)
        if not named and categories:
            for phrase, label in categories:
                for eid, entity in self.graph.entities.items():
                    if entity['entity_type'] != 'Category' or entity['label'] != label:
                        continue
                    for fid in self.graph.incoming.get(eid, ()):
                        fact = ev.fact(fid, predicate='IN_CATEGORY', obj=eid)
                        pid = fact['subject_id']
                        if self.graph.entities.get(pid, {}).get('entity_type') != 'Product':
                            raise EvidenceError('category relation does not lead to Product')
                        if fid not in self.graph.outgoing.get(pid, ()):
                            raise EvidenceError('missing outgoing category relation')
                        ev.step(eid, 'IN_CATEGORY', fid, pid)
                        if phrase in ('lót chuột', 'giá đỡ', 'đèn'):
                            name = ev.literal(pid, 'name')
                            if name is None or phrase not in normalize_alias(name):
                                continue
                        candidates.add(pid)
        if not named and not categories and (budget or introduction(query) == 'catalog'):
            candidates = {eid for eid, entity in self.graph.entities.items() if entity['entity_type'] == 'Product'}
        if not candidates and not categories and not budget:
            return ev.result(query, 'need_clarification', 'Specify a product ID, alias, category or budget')
        recommendation = not named or bool(re.search(r'\b(?:gợi ý|tư vấn|nên mua|đề xuất)\b', text))
        if recommendation:
            constraints.append(freeze(dict(field='stock', op='gt', value=0)))
        requirements = requirements if requirements is not None else _product_requirements(text)
        requested_features = requirements['features']
        requested_uses = requirements['uses']
        unsupported = requirements['unsupported']
        final = []
        for pid in sorted(candidates):
            values = {field: ev.literal(pid, field) for field in ('name', 'description', 'price_vnd', 'stock', 'warranty_months')}
            edges = ev.relations(pid)
            fits = True
            if budget:
                field, op, expected = 'price_vnd', 'lte' if budget[1] else 'lt', budget[0]
                actual = values[field]
                passed = actual is not None and (actual <= expected if op == 'lte' else actual < expected)
                ev.check(pid, field, op, expected, actual, 'unknown' if actual is None else 'pass' if passed else 'fail',
                         self.graph.literals.get(pid, {}).get(field, ()))
                # Named factual lookup retains a product even if it exceeds a quoted budget.
                if recommendation:
                    fits &= passed
            if recommendation:
                stock = values['stock']
                ev.check(pid, 'stock', 'gt', 0, stock, 'unknown' if stock is None else 'pass' if stock > 0 else 'fail',
                         self.graph.literals.get(pid, {}).get('stock', ()))
                fits &= stock is not None and stock > 0
            for predicate, requests in [('HAS_FEATURE', requested_features), ('SUITABLE_FOR', requested_uses)]:
                for term, options in requests:
                    supporting = [e for e in edges if e['predicate'] == predicate and
                                  any(option in normalize_alias(self.graph.entities[e['object_id']]['label']) for option in options)]
                    ev.check(pid, predicate, 'supports', term, tuple(e['object_id'] for e in supporting),
                             'pass' if supporting else 'unknown', tuple(e['fact_id'] for e in supporting))
                    if not supporting:
                        ev.missing.add(pid + ':' + predicate + ':' + term)
                        if recommendation:
                            fits = False
                    ev.required.add(pid + ':' + predicate + ':' + term)
            for field in unsupported:
                ev.required.add(pid + ':' + field)
                ev.missing.add(pid + ':' + field)
            if unsupported and recommendation:
                fits = False
            if fits:
                final.append(pid)
        # A normal recommendation only asserts evidence for returned products.
        # Unknowns for rejected candidates remain in checks, but cannot prevent
        # a fully evidenced match. Exhaustive and named lookups stay conservative.
        exhaustive = bool(re.search(r'\b(?:tất cả|toàn bộ|mọi)\b', scope + ' ' + text))
        if recommendation and not named and final and not unsupported and not exhaustive:
            returned = set(final)
            ev.required = {key for key in ev.required if key.split(':', 1)[0] in returned}
            ev.missing = {key for key in ev.missing if key.split(':', 1)[0] in returned}
        outcome = 'missing_facts' if ev.missing else 'matched' if final else 'no_matches'
        reason = 'Required evidence unavailable' if ev.missing else 'Retrieved product facts' if final else 'No proven in-stock matches'
        return ev.result(query, outcome, reason, constraints=tuple(constraints), resolved_entity_ids=named,
                         candidate_ids=tuple(sorted(candidates)), final_ids=tuple(final))

    def _policies(self, query, text, context, shipping, returns):
        ev = _Evidence(self.graph)
        evaluations = []
        clauses = []
        for source in sorted(self.graph.sources):
            source_node = 'source:' + source
            for fid in self.graph.source_membership.get(source_node, ()):
                fact = ev.graph.facts.get(fid)
                if fact is None:
                    raise EvidenceError('missing policy evidence: ' + fid)
                rule = canonical_rule(fact['literal_value'])
                is_return = rule['kind'] == 'manufacturer_return'
                if not (returns if is_return else shipping):
                    continue
                if fact['source_id'] != source or self.graph.entities[fact['subject_id']]['entity_type'] != 'PolicyClause':
                    raise EvidenceError('policy membership binding mismatch')
                clause = fact['subject_id']
                frozen_rule = ev.literal(clause, 'policy_rule')
                ev.step(source_node, 'SOURCE_MEMBERSHIP', fid, clause, derived=True)
                verdict = evaluate_rule(frozen_rule, context)
                missing = sorted({c['field'] for c in rule['when']['all'] if context.get(c['field']) is None})
                ev.required.update(clause + ':' + c['field'] for c in rule['when']['all'])
                ev.missing.update(clause + ':' + key for key in missing)
                for condition in rule['when']['all']:
                    # All complete conditions stay in the evidence; evaluation never uses a fee alone.
                    ev.check(clause, condition['field'], condition['op'], condition['value'],
                             context.get(condition['field']), _condition_outcome(condition, context), (fid,))
                evaluations.append(freeze(dict(policy_id=clause, evidence_id=fid, kind=rule['kind'], outcome=verdict,
                                               missing_fields=missing, rule=frozen_rule, context=context)))
                clauses.append(clause)
        applicable = [p for p in evaluations if p['outcome'] == 'applicable' and p['kind'] != 'manufacturer_return']
        if len({p['rule']['then']['shipping_fee_vnd'] for p in applicable}) > 1:
            raise EvidenceError('conflicting applicable shipping policies')
        # A rule-description query can show a complete conditional rule without asserting eligibility.
        descriptive = bool(re.search(r'\b(?:chính sách|điều kiện|quy định)\b', text)) and not context and not re.search(r'\b(?:tôi|mình|được đổi|được miễn)\b', text)
        group_outcomes = []
        for is_return, requested in ((False, shipping), (True, returns)):
            if not requested:
                continue
            group = [p for p in evaluations if (p['kind'] == 'manufacturer_return') == is_return]
            known = any(p['outcome'] == 'applicable' for p in group)
            unknown = any(p['outcome'] == 'need_more_context' for p in group)
            group_outcomes.append('no_data' if not group else 'matched' if descriptive or known
                                  else 'need_clarification' if unknown else 'no_matches')
        outcome = next((o for o in ('need_clarification', 'no_data') if o in group_outcomes),
                       'matched' if 'matched' in group_outcomes else 'no_matches')
        return ev.result(query, outcome, 'Conditional policy evidence; eligibility requires all conditions',
                         resolved_entity_ids=tuple(clauses), candidate_ids=tuple(clauses),
                         policy_evaluations=tuple(evaluations))
