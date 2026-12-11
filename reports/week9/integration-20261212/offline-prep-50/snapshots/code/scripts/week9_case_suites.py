"""Strict stdlib boundary for delivered definitions, never runtime acceptance.

Pack provenance below verifies local declared bytes/references only. The graph
builder remains authoritative for fact bindings, policy semantics and runtime pins.
"""
import csv
import io
import json
from pathlib import Path

from scripts.week9_records import digest, identity

WEEK8_HEADER = 'case_id,group,question_or_action,expected_status,expected_product_ids,expected_facts,evidence,is_critical'
AGENT_STATUSES = {'ok', 'no_data', 'need_clarification', 'error'}
WEEK8_OPERATION_STATUSES = {
    'F01': 'accepted -> duplicate', 'F02': 'accepted x2',
    'F03': 'accepted x5 -> completed FIFO', 'F04': 'accepted xL -> rejected/full ở L+1',
    'F05': 'cancelled', 'E01': 'error', 'E02': 'tts_error / tts_no_audio',
    'E03': 'session_disconnected / failed', 'E04': 'stopped -> recovered',
}
KNOWLEDGE_HEADER = 'case_id,question,expected_status,expected_product_ids,required_facts,required_evidence_ids,required_relation_or_rule,forbidden_claims,source_version,notes'
LIVE_HEADER = 'case_id,group,input_mode,platform,operation_or_input,expected_canonical,expected_outcome,notes'
PACK_HEADERS = {
    'knowledge_sources.csv': 'source_id,path,snapshot,raw_sha256,lf_sha256,data_type,review_status,reviewed_by,reviewed_at',
    'entities.csv': 'entity_id,entity_type,label,source_id,source_selector',
    'facts.csv': 'fact_id,subject_id,predicate,object_id,literal_value,value_type,unit,source_id,source_selector',
    'aliases.csv': 'alias,entity_id,source_id,source_selector,notes',
}
PACK_ID = 'quynh-week9-catalog-policy-v1'
LIVE_KINDS = [
    ('live_intake', 'live'), ('dedupe_reconnect', 'live_or_offline_adapter'),
    ('distinct_native_id', 'live'), ('normalization_threshold', 'live_or_offline_adapter'),
    ('normalization_unicode', 'live_or_offline_adapter'), ('disconnect_reconnect', 'live'),
    ('invalid_or_offline_room', 'live_probe'), ('boundary_rejection', 'offline_fixture'),
]


def csv_rows(raw, header):
    """Reject duplicate/missing/extra columns and ragged/empty rows."""
    try:
        reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
        if next(reader, None) != header.split(','):
            raise ValueError('invalid CSV header')
        fields = header.split(',')
        rows = []
        for values in reader:
            if len(values) != len(fields):
                raise ValueError('invalid CSV row width')
            rows.append(dict(zip(fields, values)))
        return rows
    except (UnicodeError, csv.Error) as exc:
        raise ValueError('invalid CSV encoding or syntax') from exc


def validate_week8_statuses(rows):
    """Validate loaded Week8 golds without normalizing authored composites."""
    for row in rows:
        operation = WEEK8_OPERATION_STATUSES.get(row['case_id'])
        allowed = {operation} if operation is not None else AGENT_STATUSES | {'ok / no_data'}
        if row['expected_status'] not in allowed:
            raise ValueError(row['case_id'] + ': invalid Week8 expected_status')


def _unique(rows, key):
    values = [row[key] for row in rows]
    if any(not value.strip() for value in values) or len(set(values)) != len(values):
        raise ValueError('missing or duplicate ' + key)
    return set(values)


def _references(raw, allowed, label):
    values = raw.split(';') if raw else []
    if any(not value or value != value.strip() for value in values) or len(values) != len(set(values)) or not set(values) <= allowed:
        raise ValueError('invalid ' + label)


def _pack(directory):
    snapshots = {name: (directory / name).read_bytes() for name in ('pack.json', *PACK_HEADERS)}
    pack = json.loads(snapshots['pack.json'])
    if pack != dict(pack_id=PACK_ID, pack_kind='reviewed_handoff', schema_version='week9-kg-v1'):
        raise ValueError('unknown reviewed definition pack/schema')
    rows = {name: csv_rows(snapshots[name], header) for name, header in PACK_HEADERS.items()}
    sources = rows['knowledge_sources.csv']
    if _unique(sources, 'source_id') != {'catalog', 'policy'}:
        raise ValueError('invalid declared pack sources')
    source_hashes = {}
    documents = {}
    for source in sources:
        # This locked pack declares only these two local files. No glob/private
        # directory copying, path traversal or source-supplied absolute paths.
        name = {'catalog': 'products.json', 'policy': 'policies.json'}[source['source_id']]
        if source['path'] != name:
            raise ValueError('invalid declared source path')
        raw = (directory / name).read_bytes()
        lf = raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
        if (source['raw_sha256'] != digest(raw) or source['lf_sha256'] != digest(lf)
                or source['snapshot'] != 'sha256:' + digest(raw)):
            raise ValueError('declared source hash mismatch')
        snapshots[name] = raw
        source_hashes[source['source_id']] = digest(raw)
        documents[source['source_id']] = json.loads(raw)
    entities = rows['entities.csv']
    entity_ids = _unique(entities, 'entity_id')
    facts = rows['facts.csv']
    fact_ids = _unique(facts, 'fact_id')
    products = {row['entity_id'] for row in entities if row['entity_type'] == 'Product'}
    if products != {product['id'] for product in documents['catalog']}:
        raise ValueError('declared product references differ from catalog')
    for fact in facts:
        if fact['subject_id'] not in entity_ids or (fact['object_id'] and fact['object_id'] not in entity_ids):
            raise ValueError('invalid declared fact reference')
    provenance = dict(pack_id=pack['pack_id'], pack_kind=pack['pack_kind'], schema_version=pack['schema_version'],
                      input_sha256={name: digest(raw) for name, raw in snapshots.items()},
                      declared_source_hashes=source_hashes,
                      verification='local_declared_bytes_and_references_only_graph_not_invoked',
                      review_status='source_review_declarations_not_attempt_review')
    return provenance, products, fact_ids, {'definition_pack/' + name: raw for name, raw in snapshots.items()}


def optional_suites(directory, pack_directory):
    """Load known exact memberships; absent optional files retain legacy fixtures."""
    directory, pack_directory = Path(directory), Path(pack_directory)
    suites, cases, snapshots = {}, {}, {}
    present = any((directory / name).exists() for name in ('knowledge_cases.csv', 'live_cases.csv'))
    if present:
        provenance, products, evidence, snapshots = _pack(pack_directory)
    for suite, name, header, count in [('knowledge', 'knowledge_cases.csv', KNOWLEDGE_HEADER, 12),
                                        ('live', 'live_cases.csv', LIVE_HEADER, 8)]:
        path = directory / name
        if not path.exists():
            suites[suite] = dict(path=str(path), availability='unavailable', case_count=None, content_count=None,
                                 reason='optional locked definitions not supplied')
            continue
        raw = path.read_bytes()
        rows = csv_rows(raw, header)
        prefix = 'K9' if suite == 'knowledge' else 'L9'
        if _unique(rows, 'case_id') != {f'{prefix}-{n:02d}' for n in range(1, count + 1)}:
            raise ValueError('incorrect locked ' + suite + ' case membership/count')
        for row in rows:
            optional = {'expected_product_ids', 'required_evidence_ids'} if suite == 'knowledge' else set()
            if any(not value.strip() for key, value in row.items() if key not in optional):
                raise ValueError('missing required ' + suite + ' rubric field')
            number = int(row['case_id'].split('-')[1])
            case = dict(row, original_row=dict(row), case_hash=identity(row))
            if suite == 'knowledge':
                role = 'content' if number <= 10 else 'technical'
                statuses = AGENT_STATUSES if role == 'content' else {'technical_validation'}
                if row['expected_status'] not in statuses or row['source_version'] != provenance['pack_id']:
                    raise ValueError('invalid knowledge status or source_version')
                if role == 'content' and len(row['question']) > 500:
                    raise ValueError('content question exceeds 500 characters')
                _references(row['expected_product_ids'], products, 'expected product IDs')
                _references(row['required_evidence_ids'], evidence, 'required evidence IDs')
                case.update(role=role, question_or_action=row['question'], expected_facts=row['required_facts'])
            else:
                if (row['group'], row['input_mode']) != LIVE_KINDS[number - 1] or row['platform'] != 'tiktok':
                    raise ValueError('invalid live group/mode/platform')
                case.update(role='live', question_or_action=row['operation_or_input'], expected_facts=row['expected_outcome'])
            cases[suite + ':' + row['case_id']] = case
        snapshots['suites/' + suite + '.csv'] = raw
        suites[suite] = dict(path=str(path.resolve()), sha256=digest(raw), availability='loaded',
                             case_count=count, content_count=10 if suite == 'knowledge' else 0,
                             technical_count=2 if suite == 'knowledge' else 0, live_count=8 if suite == 'live' else 0,
                             source_pack=provenance)
    return suites, cases, snapshots


def content_keys(selections, cases):
    """Bare IDs retain the Week8 API; all other selections need a full key."""
    keys = []
    for selection in selections:
        key = selection if ':' in selection else 'week8:' + selection
        if ':' not in selection and sum(candidate.split(':', 1)[1] == selection for candidate in cases) != 1:
            raise ValueError('unknown or ambiguous bare case ID; use a qualified suite/case key')
        if key not in cases or cases[key]['role'] != 'content' or key in keys:
            raise ValueError('services subset must contain distinct eligible content IDs; actions are never questions')
        keys.append(key)
    return keys
