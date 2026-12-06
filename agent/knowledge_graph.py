"""Deterministic, source-validated immutable Week 9 graph public boundary.

Human review is independent of successful provenance validation. This importer
supports structured JSON sources only; it makes no store_policy.md semantic claim.
"""
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from types import MappingProxyType
import unicodedata
from collections.abc import Mapping

from agent.knowledge_sources import (GraphValidationError, canonical_bytes, strict_json,
                                     verify_sources, resolve_selector)
from agent.policy_rules import POLICY_VERSION, canonical_rule

SCHEMA_VERSION = 'week9-kg-v1'
BUILD_VERSION = 'week9-builder-v1'
NORMALIZATION_VERSION = 'nfc-casefold-space-v1'
HEADERS = {
    'knowledge_sources':'source_id,path,snapshot,raw_sha256,lf_sha256,data_type,review_status,reviewed_by,reviewed_at',
    'entities':'entity_id,entity_type,label,source_id,source_selector',
    'facts':'fact_id,subject_id,predicate,object_id,literal_value,value_type,unit,source_id,source_selector',
    'aliases':'alias,entity_id,source_id,source_selector,notes',
}
TYPES = {'Product','Category','Feature','UseCase','PolicyClause'}
LITERALS = {'name':('string',''), 'description':('string',''), 'price_vnd':('integer','VND'),
            'stock':('integer','piece'), 'warranty_months':('integer','month')}
RELATIONS = {'IN_CATEGORY':('category','Category'), 'HAS_FEATURE':('features','Feature'),
             'SUITABLE_FOR':('suitable_for','UseCase')}


def normalize_alias(text):
    return ' '.join(unicodedata.normalize('NFC',text).casefold().split())


def _freeze(value):
    if isinstance(value,dict): return MappingProxyType({k:_freeze(v) for k,v in value.items()})
    if isinstance(value,list): return tuple(_freeze(v) for v in value)
    return value


@dataclass(frozen=True)
class KnowledgeGraph:
    graph_version: str
    entities: Mapping
    facts: Mapping
    sources: Mapping
    aliases: tuple
    outgoing: Mapping
    incoming: Mapping
    literals: Mapping
    alias_index: Mapping
    source_membership: Mapping
    manifest: Mapping

    def resolve_alias(self, text):
        """A tuple with 0/1/many IDs; callers must preserve ambiguity."""
        return self.alias_index.get(normalize_alias(text), ())


def _csv_rows(directory, name):
    try:
        with (directory/(name+'.csv')).open(encoding='utf-8',newline='') as f:
            reader = csv.reader(f, strict=True)
            headers = next(reader, [])
            if headers != HEADERS[name].split(','):
                raise GraphValidationError('unexpected/missing/duplicate CSV headers: '+name)
            rows = []
            for values in reader:
                if len(values) != len(headers):
                    raise GraphValidationError('malformed/blank CSV row: '+name)
                rows.append(dict(zip(headers, values)))
            return rows
    except (OSError, UnicodeError, csv.Error) as exc:
        raise GraphValidationError('cannot read '+name+': '+str(exc)) from exc


def _unique(rows, key):
    indexed = {}
    for row in rows:
        ident = row[key]
        if not isinstance(ident,str) or not ident.strip() or ident in indexed:
            raise GraphValidationError('missing/duplicate '+key)
        indexed[ident] = row
    return indexed


def _selector(row):
    if not row['source_id'] or not row['source_selector']:
        raise GraphValidationError('missing provenance')
    return strict_json(row['source_selector']) if isinstance(row['source_selector'],str) else row['source_selector']


def _nfc(value):
    if not isinstance(value,str): raise GraphValidationError('expected source label text')
    return unicodedata.normalize('NFC',value)


def _indexes(entities, facts, aliases):
    outgoing = {}; incoming = {}; literals = {}; alias_index = {}; membership = {}
    for fact in facts:
        subject, eid = fact['subject_id'], fact['fact_id']
        if fact['object_id']:
            outgoing.setdefault(subject,[]).append(eid)
            incoming.setdefault(fact['object_id'],[]).append(eid)
        else:
            literals.setdefault(subject,{}).setdefault(fact['predicate'],[]).append(eid)
        if fact['predicate'] == 'policy_rule':
            membership.setdefault('source:'+fact['source_id'],[]).append(eid)
    for alias in aliases:
        alias_index.setdefault(normalize_alias(alias['alias']),set()).add(alias['entity_id'])
    return {'outgoing':outgoing, 'incoming':incoming, 'literals':literals,
            'alias_index':{key:sorted(ids) for key,ids in sorted(alias_index.items())},
            'source_membership':membership}


def _validate(pack, sources, entity_rows, fact_rows, alias_rows, documents, profile):
    """Revalidate both CSV-derived rows and untrusted persisted payloads."""
    if not isinstance(pack,dict) or set(pack) != {'schema_version','pack_kind','pack_id'}:
        raise GraphValidationError('pack.json requires exact v1 keys')
    if pack['schema_version'] != SCHEMA_VERSION or pack['pack_kind'] not in ('technical_fixture','reviewed_handoff') or not isinstance(pack['pack_id'],str) or not pack['pack_id'].strip():
        raise GraphValidationError('unsupported/invalid pack')
    if profile not in ('generic','current_catalog'):
        raise GraphValidationError('unsupported import profile')
    source_map = _unique(sources,'source_id')
    for source in sources:
        if set(source) != set(HEADERS['knowledge_sources'].split(',')):
            raise GraphValidationError('source schema mismatch')
        if pack['pack_kind'] == 'technical_fixture' and (source['data_type'] != 'simulated' or source['review_status'] != 'pending'):
            raise GraphValidationError('technical fixtures must remain simulated and review-pending')
    entities = _unique(entity_rows,'entity_id')
    for row in entity_rows:
        if set(row) != set(HEADERS['entities'].split(',')) or row['entity_type'] not in TYPES or not isinstance(row['label'],str) or not row['label']:
            raise GraphValidationError('invalid entity schema/type/label')
        eid, typ = row['entity_id'], row['entity_type']
        if eid.startswith('source:'):
            raise GraphValidationError('SourceDocument namespace reserved')
        if typ not in ('Product','PolicyClause') and (':' not in eid or re.fullmatch('SP[0-9]+',eid)):
            raise GraphValidationError('non-product entity requires namespaced ID')
        row['source_selector'] = _selector(row)
        subject, field, value = resolve_selector(documents,row['source_id'],row['source_selector'])
        required = {'Product':'name','PolicyClause':'label','Category':'category','Feature':'features','UseCase':'suitable_for'}[typ]
        if field != required or _nfc(value) != _nfc(row['label']):
            raise GraphValidationError('entity label/field does not match source')
        if typ in ('Product','PolicyClause') and subject != eid:
            raise GraphValidationError('entity subject does not match source record')
        row['label'] = _nfc(row['label'])
    _unique(fact_rows,'fact_id')
    functional = set()
    for row in fact_rows:
        if set(row) != set(HEADERS['facts'].split(',')):
            raise GraphValidationError('invalid fact schema')
        subject = entities.get(row['subject_id'])
        if subject is None:
            raise GraphValidationError('dangling fact subject')
        row['source_selector'] = _selector(row)
        source_subject, field, value = resolve_selector(documents,row['source_id'],row['source_selector'])
        if row['subject_id'] != source_subject:
            raise GraphValidationError('fact subject does not match resolved source subject')
        predicate = row['predicate']
        object_id = row['object_id']
        literal = row['literal_value']
        if not isinstance(object_id, str):
            raise GraphValidationError('object_id must be a string')
        # Empty CSV literals have already become None; object facts never carry values.
        if bool(object_id) == (literal is not None):
            raise GraphValidationError('fact needs exactly one object or literal')
        if predicate in RELATIONS:
            expected_field, expected_type = RELATIONS[predicate]
            target = entities.get(object_id)
            if subject['entity_type'] != 'Product' or row['value_type'] != 'entity' or row['unit'] or target is None or target['entity_type'] != expected_type or field != expected_field or _nfc(value) != target['label']:
                raise GraphValidationError('invalid source-backed relation')
        elif predicate in LITERALS:
            expected_type, unit = LITERALS[predicate]
            actual_type = int if expected_type == 'integer' else str
            if subject['entity_type'] != 'Product' or field != predicate or object_id != '' or row['value_type'] != expected_type or row['unit'] != unit or type(literal) is not actual_type or type(value) is not actual_type or literal != value:
                raise GraphValidationError('literal subject/field/type/unit/value mismatch')
            if actual_type is int and literal < 0:
                raise GraphValidationError('negative integer fact')
        elif predicate == 'policy_rule':
            if subject['entity_type'] != 'PolicyClause' or field != 'rule' or object_id != '' or row['value_type'] != 'json' or row['unit']:
                raise GraphValidationError('invalid policy fact type/field')
            try:
                rule = canonical_rule(literal); source_rule = canonical_rule(value)
            except (ValueError,TypeError) as exc:
                raise GraphValidationError(str(exc)) from exc
            if canonical_bytes(rule) != canonical_bytes(source_rule):
                raise GraphValidationError('policy rule differs from source')
            row['literal_value'] = rule
        else:
            raise GraphValidationError('unsupported predicate: '+str(predicate))
        if predicate not in RELATIONS:
            key = (row['subject_id'],predicate)
            if key in functional:
                raise GraphValidationError('duplicate/conflicting functional fact')
            functional.add(key)
    seen_aliases = set()
    for row in alias_rows:
        if set(row) != set(HEADERS['aliases'].split(',')) or row['entity_id'] not in entities or not isinstance(row['alias'],str) or not normalize_alias(row['alias']):
            raise GraphValidationError('invalid alias schema/entity/text')
        row['source_selector'] = _selector(row)
        subject, field, value = resolve_selector(documents,row['source_id'],row['source_selector'])
        target = entities[row['entity_id']]
        if target['entity_type'] != 'Product' or subject != row['entity_id'] or field != 'name' or not re.search(r'(?<!\w)'+re.escape(normalize_alias(row['alias']))+r'(?!\w)',normalize_alias(value)):
            raise GraphValidationError('alias is not supported by source name tokens')
        key = canonical_bytes(row)
        if key in seen_aliases:
            raise GraphValidationError('duplicate alias row')
        seen_aliases.add(key)
    if profile == 'current_catalog':
        _check_catalog_complete(documents, entity_rows, fact_rows)
    # All PolicyClause nodes need their complete rule, even a generic partial graph.
    for eid, row in entities.items():
        if row['entity_type'] == 'PolicyClause' and (eid,'policy_rule') not in functional:
            raise GraphValidationError('PolicyClause missing rule')
    entity_rows.sort(key=lambda r:r['entity_id']); fact_rows.sort(key=lambda r:r['fact_id'])
    alias_rows.sort(key=canonical_bytes); sources.sort(key=lambda r:r['source_id'])
    return _indexes(entities,fact_rows,alias_rows)


def _check_catalog_complete(documents, entities, facts):
    products = {r['entity_id'] for r in entities if r['entity_type']=='Product'}
    for sid, records in documents.items():
        for record in records:
            if 'rule' in record: continue
            pid = record['id']
            if pid not in products: raise GraphValidationError('catalog profile omitted Product')
            relevant = [f for f in facts if f['subject_id']==pid and f['source_id']==sid]
            for predicate in LITERALS:
                if not any(f['predicate']==predicate for f in relevant):
                    raise GraphValidationError('catalog profile missing core fact: '+predicate)
            for predicate,(field,_) in RELATIONS.items():
                required = len(record[field]) if isinstance(record[field],list) else 1
                actual = [f['source_selector'].get('index') for f in relevant if f['predicate']==predicate]
                expected = list(range(required)) if isinstance(record[field],list) else [None]
                if sorted(actual,key=str) != sorted(expected,key=str):
                    raise GraphValidationError('catalog profile omitted/duplicated relation item')


def _payload(pack, sources, entities, facts, aliases, indexes, profile):
    return {'schema_version':SCHEMA_VERSION,'build_version':BUILD_VERSION,
            'normalization_version':NORMALIZATION_VERSION,'policy_version':POLICY_VERSION,
            'extractor_profiles':[], 'profile':profile,'pack':pack,
            'review_status':'provenance_validated_human_review_unverified',
            'sources':sources,'entities':entities,'facts':facts,'aliases':aliases,'indexes':indexes}


def _graph(payload, version, manifest):
    entities = {r['entity_id']:r for r in payload['entities']}
    for source in payload['sources']:
        sid = source['source_id']; eid = 'source:'+sid
        entities[eid] = dict(entity_id=eid,entity_type='SourceDocument',label=source['path'],source_id=sid,source_selector=None)
    indexes = payload['indexes']
    return KnowledgeGraph(version,_freeze(entities),_freeze({r['fact_id']:r for r in payload['facts']}),
                          _freeze({r['source_id']:r for r in payload['sources']}), _freeze(payload['aliases']),
                          *[_freeze(indexes[k]) for k in ('outgoing','incoming','literals','alias_index','source_membership')],_freeze(manifest))


def build_graph(pack_dir, artifact_root, *, source_root=None, transport_mode='strict', profile='generic'):
    """Validate fully, publish an immutable version atomically, return read-only graph."""
    directory = Path(pack_dir)
    root = Path(source_root) if source_root is not None else directory
    try:
        pack = strict_json((directory/'pack.json').read_text(encoding='utf-8'))
        sources = _csv_rows(directory,'knowledge_sources')
        _unique(sources,'source_id')
        documents, observations = verify_sources(sources,root,transport_mode)
        entities = _csv_rows(directory,'entities'); facts = _csv_rows(directory,'facts'); aliases = _csv_rows(directory,'aliases')
        for fact in facts:
            literal = fact['literal_value']
            if literal:
                parsed = strict_json(literal)
                if canonical_bytes(parsed).decode() != literal:
                    raise GraphValidationError('literal_value must use canonical JSON')
                fact['literal_value'] = parsed
            else:
                fact['literal_value'] = None
        indexes = _validate(pack,sources,entities,facts,aliases,documents,profile)
        payload = _payload(pack,sources,entities,facts,aliases,indexes,profile)
        raw = canonical_bytes(payload); version = hashlib.sha256(raw).hexdigest()
        manifest = {'graph_version':version, 'built_at':datetime.now(timezone.utc).isoformat(),
                    'source_observations':observations,'pack_kind':pack['pack_kind'],
                    'review_status':payload['review_status'],
                    'versions':{k:payload[k] for k in ('schema_version','build_version','normalization_version','policy_version')},
                    'counts':{k:len(payload[k]) for k in ('sources','entities','facts','aliases')},
                    'reproduction':{'pack_id':pack['pack_id'],'profile':profile,'transport_mode':transport_mode,
                                    'inputs':['pack.json']+[k+'.csv' for k in HEADERS],
                                    'source_paths':[s['path'] for s in sources]},
                    'files':{'graph':'graph.json','manifest':'manifest.json'}}
        # Record an observed builder commit only when Git can resolve this checkout.
        # It is not represented as an input source's commit or review evidence.
        try:
            commit = subprocess.run(['git','-C',str(Path(__file__).resolve().parents[1]),'rev-parse','HEAD'],
                                    capture_output=True,text=True,timeout=5,check=True).stdout.strip()
            if re.fullmatch('[0-9a-f]{40}',commit):
                manifest['checkout_commit'] = commit
        except (OSError,subprocess.SubprocessError):
            pass
        output = Path(artifact_root); output.mkdir(parents=True,exist_ok=True)
        target = output/version
        if target.exists():
            return load_graph(target,source_root=root,expected_graph_version=version,transport_mode=transport_mode)
        staging = Path(tempfile.mkdtemp(prefix='.graph-',dir=output))
        try:
            (staging/'graph.json').write_bytes(raw)
            (staging/'manifest.json').write_bytes(canonical_bytes(manifest))
            try:
                staging.rename(target)
            except FileExistsError:
                load_graph(target,source_root=root,expected_graph_version=version,transport_mode=transport_mode)
        finally:
            if staging.exists(): shutil.rmtree(staging)
        return load_graph(target,source_root=root,expected_graph_version=version,transport_mode=transport_mode)
    except GraphValidationError:
        raise
    except (OSError,UnicodeError,ValueError,KeyError,TypeError) as exc:
        raise GraphValidationError('graph build rejected: '+str(exc)) from exc


def load_graph(artifact_dir, *, source_root, expected_graph_version=None, expected_source_hashes=None, transport_mode='strict'):
    """Verify digest/version/schema/indexes and current source bytes; fail closed.

    expected_source_hashes, when supplied, must pin every source ID to a mapping
    containing exactly raw_sha256 and lf_sha256. No implicit baseline fallback.
    """
    directory = Path(artifact_dir)
    try:
        raw = (directory/'graph.json').read_bytes()
        payload = strict_json(raw.decode('utf-8'))
        manifest = strict_json((directory/'manifest.json').read_text(encoding='utf-8'))
        version = hashlib.sha256(raw).hexdigest()
        if version != directory.name or version != manifest.get('graph_version') or (expected_graph_version is not None and version != expected_graph_version):
            raise GraphValidationError('graph digest/version is corrupt or stale')
        if canonical_bytes(payload) != raw or not isinstance(payload,dict):
            raise GraphValidationError('graph payload must be canonical JSON')
        expected_keys = set(_payload({},[],[],[],[],{},'generic'))
        if set(payload) != expected_keys or payload['schema_version'] != SCHEMA_VERSION or payload['build_version'] != BUILD_VERSION or payload['normalization_version'] != NORMALIZATION_VERSION or payload['policy_version'] != POLICY_VERSION or payload['extractor_profiles'] != [] or payload['review_status'] != 'provenance_validated_human_review_unverified':
            raise GraphValidationError('unsupported graph schema/versions')
        if expected_source_hashes is not None:
            actual = {s['source_id']:{k:s[k] for k in ('raw_sha256','lf_sha256')} for s in payload['sources']}
            if actual != expected_source_hashes:
                raise GraphValidationError('stale expected source hashes')
        documents, observations = verify_sources(payload['sources'],source_root,transport_mode)
        # Compare full re-canonicalized payload, not just a digest supplied by a writer.
        rebuilt = _validate(payload['pack'],payload['sources'],payload['entities'],payload['facts'],payload['aliases'],documents,payload['profile'])
        if rebuilt != payload['indexes'] or canonical_bytes(payload) != raw:
            raise GraphValidationError('graph indexes/order/canonical facts do not match')
        expected_versions = {k:payload[k] for k in ('schema_version','build_version','normalization_version','policy_version')}
        expected_counts = {k:len(payload[k]) for k in ('sources','entities','facts','aliases')}
        if manifest.get('versions') != expected_versions or manifest.get('counts') != expected_counts or manifest.get('pack_kind') != payload['pack']['pack_kind'] or manifest.get('review_status') != payload['review_status']:
            raise GraphValidationError('manifest metadata does not match graph')
        required_manifest = {'graph_version','built_at','source_observations','pack_kind','review_status',
                             'versions','counts','reproduction','files'}
        if set(manifest) not in (required_manifest,required_manifest|{'checkout_commit'}):
            raise GraphValidationError('manifest schema mismatch')
        stamp = datetime.fromisoformat(manifest['built_at'].replace('Z','+00:00'))
        if stamp.tzinfo is None:
            raise GraphValidationError('manifest build time must have timezone')
        if 'checkout_commit' in manifest and not re.fullmatch('[0-9a-f]{40}',manifest['checkout_commit']):
            raise GraphValidationError('invalid checkout commit')
        if manifest['files'] != {'graph':'graph.json','manifest':'manifest.json'}:
            raise GraphValidationError('invalid manifest file paths')
        reproduction = manifest['reproduction']
        if not isinstance(reproduction,dict) or set(reproduction) != {'pack_id','profile','transport_mode','inputs','source_paths'}:
            raise GraphValidationError('invalid reproduction schema')
        if reproduction['pack_id'] != payload['pack']['pack_id'] or reproduction['profile'] != payload['profile'] or reproduction['inputs'] != ['pack.json']+[k+'.csv' for k in HEADERS] or reproduction['source_paths'] != [s['path'] for s in payload['sources']] or reproduction['transport_mode'] not in ('strict','lf_equivalent'):
            raise GraphValidationError('invalid reproduction metadata')
        if set(manifest['source_observations']) != {s['source_id'] for s in payload['sources']}:
            raise GraphValidationError('manifest missing source observations')
        for source in payload['sources']:
            observed = manifest['source_observations'][source['source_id']]
            if not isinstance(observed,dict) or set(observed) != {'observed_raw_sha256','observed_lf_sha256','raw_mismatch','transport_mode'}:
                raise GraphValidationError('invalid source observation schema')
            if not isinstance(observed['observed_raw_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',observed['observed_raw_sha256']) or observed['observed_lf_sha256'] != source['lf_sha256'] or type(observed['raw_mismatch']) is not bool or observed['raw_mismatch'] != (observed['observed_raw_sha256'] != source['raw_sha256']) or observed['transport_mode'] != reproduction['transport_mode'] or (observed['transport_mode']=='strict' and observed['raw_mismatch']):
                raise GraphValidationError('invalid source observation hash/mode')
        # Retain build observations, expose actual load verification separately.
        manifest['load_source_observations'] = observations
        return _graph(payload,version,manifest)
    except GraphValidationError:
        raise
    except (OSError,UnicodeError,ValueError,KeyError,TypeError,AttributeError) as exc:
        raise GraphValidationError('graph load rejected: '+str(exc)) from exc
