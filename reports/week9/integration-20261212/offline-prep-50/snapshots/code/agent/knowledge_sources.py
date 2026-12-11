"""Source verification and narrow non-executable selectors for the graph importer."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from datetime import datetime


class GraphValidationError(ValueError):
    """An entire graph package/artifact was rejected; never a partial success."""


def canonical_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise GraphValidationError('duplicate JSON key: '+key)
            result[key] = value
        return result
    def invalid(value):
        raise GraphValidationError('non-finite JSON: '+value)
    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)
    except (ValueError, TypeError) as exc:
        raise GraphValidationError('invalid JSON: '+str(exc)) from exc


def verify_sources(rows, source_root, transport_mode):
    if transport_mode not in ('strict','lf_equivalent'):
        raise GraphValidationError('transport_mode must be strict or lf_equivalent')
    root = Path(source_root).resolve()
    documents, observations = {}, {}
    for source in rows:
        sid = source['source_id']
        path = source['path']
        relative = PurePosixPath(path)
        if not path or '\\' in path or relative.is_absolute() or '..' in relative.parts or ':' in path:
            raise GraphValidationError('source path must remain within source root')
        target = (root/path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise GraphValidationError('missing or escaping source: '+sid)
        for key in ('raw_sha256','lf_sha256'):
            if not re.fullmatch('[0-9a-f]{64}',source[key]):
                raise GraphValidationError('invalid declared '+key)
        snapshot = source['snapshot']
        immutable = bool(re.fullmatch(r'(?:sha256:)[0-9a-f]{64}|(?:git:)?[0-9a-f]{40}', snapshot))
        if not immutable:
            raise GraphValidationError('snapshot must be a content hash or actual immutable Git reference')
        if snapshot.startswith('sha256:') and snapshot[7:] != source['raw_sha256']:
            raise GraphValidationError('snapshot content label disagrees with declared raw hash')
        if source['data_type'] not in ('simulated','real') or source['review_status'] not in ('pending','reviewed'):
            raise GraphValidationError('invalid source classification')
        if source['review_status'] == 'pending':
            if source['reviewed_by'] or source['reviewed_at']:
                raise GraphValidationError('pending review must not claim reviewer/time')
        else:
            try:
                stamp = datetime.fromisoformat(source['reviewed_at'].replace('Z','+00:00'))
            except ValueError as exc:
                raise GraphValidationError('invalid review timestamp') from exc
            if not source['reviewed_by'].strip() or stamp.tzinfo is None:
                raise GraphValidationError('reviewed source requires reviewer and zoned time')
        raw = target.read_bytes()
        try:
            text = raw.decode('utf-8')
        except UnicodeError as exc:
            raise GraphValidationError('source is not UTF-8: '+sid) from exc
        raw_hash = hashlib.sha256(raw).hexdigest()
        lf_hash = hashlib.sha256(text.replace('\r\n','\n').replace('\r','\n').encode()).hexdigest()
        mismatch = raw_hash != source['raw_sha256']
        if lf_hash != source['lf_sha256'] or (mismatch and transport_mode == 'strict'):
            raise GraphValidationError('source hash mismatch: '+sid)
        observations[sid] = {'observed_raw_sha256':raw_hash,'observed_lf_sha256':lf_hash,'raw_mismatch':mismatch,'transport_mode':transport_mode}
        # v1 only supports structured JSON, never a line/hash-only semantic claim.
        documents[sid] = strict_json(text)
        _validate_document(documents[sid])
        for record in documents[sid]:
            if 'rule' not in record and record['data_type'] != source['data_type']:
                raise GraphValidationError('product/source data_type mismatch')
    return documents, observations


def _validate_document(records):
    if not isinstance(records,list):
        raise GraphValidationError('source JSON must be a list of records')
    seen = set()
    for row in records:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str) or not row['id'] or row['id'] in seen:
            raise GraphValidationError('source record IDs missing/duplicate')
        seen.add(row['id'])
        if 'rule' in row:
            from agent.policy_rules import canonical_rule
            if set(row) != {'id','label','rule'} or not isinstance(row['label'],str) or not row['label']:
                raise GraphValidationError('invalid policy source record')
            try: canonical_rule(row['rule'])
            except (ValueError,TypeError) as exc: raise GraphValidationError(str(exc)) from exc
            continue
        required = {'id','name','category','description','price_vnd','stock','warranty_months','features','suitable_for','data_type'}
        if not required.issubset(row):
            raise GraphValidationError('incomplete product source schema')
        for key in ('name','category','description','data_type'):
            if not isinstance(row[key],str) or not row[key]:
                raise GraphValidationError('invalid source string: '+key)
        for key in ('price_vnd','stock','warranty_months'):
            if type(row[key]) is not int or row[key] < 0:
                raise GraphValidationError('invalid source integer: '+key)
        for key in ('features','suitable_for'):
            if not isinstance(row[key],list) or any(not isinstance(v,str) or not v for v in row[key]):
                raise GraphValidationError('invalid source string list: '+key)


def resolve_selector(documents, source_id, selector):
    if source_id not in documents or not isinstance(selector,dict):
        raise GraphValidationError('missing source/selector')
    kind = selector.get('kind')
    if kind == 'product_field':
        required = {'kind','product_id','field'}
        if set(selector) not in (required, required|{'index'}):
            raise GraphValidationError('invalid product selector keys')
        identifier = selector['product_id']; field = selector['field']
        allowed = {'name','description','category','price_vnd','stock','warranty_months','features','suitable_for'}
        if not isinstance(field,str) or field not in allowed:
            raise GraphValidationError('unsupported product field')
    elif kind == 'policy_record':
        if set(selector) != {'kind','policy_id','field'} or selector['field'] not in ('label','rule'):
            raise GraphValidationError('invalid policy selector')
        identifier = selector['policy_id']; field = selector['field']
    else:
        raise GraphValidationError('unsupported selector; Markdown extraction is not implemented')
    matches = [r for r in documents[source_id] if r['id'] == identifier]
    if len(matches) != 1 or field not in matches[0]:
        raise GraphValidationError('selector must resolve exactly one record and field')
    row = matches[0]
    if (kind == 'product_field') == ('rule' in row):
        raise GraphValidationError('selector/source record type mismatch')
    value = row[field]
    if field in ('features','suitable_for'):
        index = selector.get('index')
        if type(index) is not int or not 0 <= index < len(value):
            raise GraphValidationError('list selector needs an in-bounds integer index')
        value = value[index]
    elif 'index' in selector:
        raise GraphValidationError('index on scalar field')
    return identifier, field, value
