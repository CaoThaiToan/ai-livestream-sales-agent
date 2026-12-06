"""Strict v1 store policy shapes and three-valued evaluation (no executable prose)."""
import json
from collections.abc import Mapping

POLICY_VERSION = 'store-rules-v1'
_FIELDS = {
    'delivery_type': str, 'order_total_vnd': int, 'destination_zone': str,
    'days_since_receipt': int, 'manufacturer_fault': bool, 'box_present': bool,
    'accessories_complete': bool, 'manual_present': bool, 'gift_state': str,
    'has_excluded_damage': bool,
}
# These are the explicit v1 interface, not output inferred from policy names.
_SHAPES = {
    'free_shipping': ([('delivery_type','eq','standard'), ('order_total_vnd','gte',300000)], {'shipping_fee_vnd':0}),
    'standard_shipping_inner': ([('delivery_type','eq','standard'), ('order_total_vnd','lt',300000), ('destination_zone','eq','inner_hn_hcm')], {'shipping_fee_vnd':20000}),
    'standard_shipping_other': ([('delivery_type','eq','standard'), ('order_total_vnd','lt',300000), ('destination_zone','eq','outer_or_other')], {'shipping_fee_vnd':30000}),
    'express_shipping_inner': ([('delivery_type','eq','express'), ('destination_zone','eq','inner_hn_hcm')], {'shipping_fee_vnd':40000}),
    'manufacturer_return': ([('days_since_receipt','gte',0), ('days_since_receipt','lte',7), ('manufacturer_fault','eq',True), ('box_present','eq',True), ('accessories_complete','eq',True), ('manual_present','eq',True), ('gift_state','in',['not_supplied','all_supplied_present']), ('has_excluded_damage','eq',False)], {'exchange_ratio':'1_to_1'}),
}


def _plain(value):
    if isinstance(value, Mapping):
        return {k:_plain(v) for k,v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def _json(value):
    return json.dumps(_plain(value), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def canonical_rule(rule):
    """Validate a complete supported atomic rule and canonicalize its condition set."""
    if not isinstance(rule, Mapping) or set(rule) != {'kind','scope','when','then'}:
        raise ValueError('policy_rule requires exactly kind/scope/when/then')
    kind = rule['kind']
    if not isinstance(kind, str) or kind not in _SHAPES or rule['scope'] != {'kind':'store'}:
        raise ValueError('unsupported policy kind or scope')
    when = rule['when']
    if not isinstance(when, Mapping) or set(when) != {'all'} or not isinstance(when['all'], (list,tuple)):
        raise ValueError('policy requires when.all')
    conditions = []
    for condition in when['all']:
        if not isinstance(condition, Mapping) or set(condition) != {'field','op','value'}:
            raise ValueError('invalid policy condition')
        field, op, value = condition['field'], condition['op'], condition['value']
        if not isinstance(field,str) or field not in _FIELDS or op not in ('eq','lt','lte','gt','gte','in'):
            raise ValueError('unknown policy field/operator')
        values = value if op == 'in' else [value]
        if not isinstance(values,(list,tuple)) or not values or any(type(v) is not _FIELDS[field] for v in values):
            raise ValueError('invalid policy value type')
        if op in ('lt','lte','gt','gte') and _FIELDS[field] is not int:
            raise ValueError('ordered comparisons require integer fields')
        conditions.append({'field':field,'op':op,'value':_plain(value)})
    keys = [_json(c) for c in conditions]
    if len(set(keys)) != len(keys):
        raise ValueError('duplicate policy condition')
    sort_key = lambda c:(c['field'], c['op'], _json(c['value']))
    conditions.sort(key=sort_key)
    expected, outcome = _SHAPES[kind]
    expected = sorted([dict(field=f,op=o,value=v) for f,o,v in expected], key=sort_key)
    if _json(conditions) != _json(expected) or _json(rule['then']) != _json(outcome):
        raise ValueError('incomplete or altered policy conditions/outcome')
    return {'kind':kind,'scope':{'kind':'store'},'when':{'all':conditions},'then':_plain(outcome)}


def evaluate_rule(rule, context):
    """Return applicable, inapplicable, or need_more_context; absence is unknown."""
    rule = canonical_rule(rule)
    outcomes = []
    for c in rule['when']['all']:
        value = context.get(c['field'])
        if value is None:
            outcomes.append(None)
            continue
        if type(value) is not _FIELDS[c['field']]:
            raise ValueError('invalid context type for '+c['field'])
        expected = c['value']
        outcomes.append({'eq':lambda:value == expected, 'lt':lambda:value < expected,
                         'lte':lambda:value <= expected, 'gt':lambda:value > expected,
                         'gte':lambda:value >= expected, 'in':lambda:value in expected}[c['op']]())
    if False in outcomes:
        return 'inapplicable'
    return 'need_more_context' if None in outcomes else 'applicable'
