#!/usr/bin/env python3
"""Exclusive Week9 offline records and optional authorized direct-agent text runs.

Default execution only reads local files. It imports no agent/network/media module.
Every output is a new run; observations are preserved, never automatically graded.
"""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.prepare_week78_acceptance import load_cases
from scripts.week9_records import digest, identity, summarize, compare_runs
from scripts.week9_case_suites import WEEK8_HEADER, csv_rows, validate_week8_statuses, optional_suites, content_keys

VERSION = 'week9-evaluator-v1'
SUITE_DIR = ROOT / 'tests/week9'
EXTRA_FIELDS = ['run_id', 'suite', 'case_hash', 'version_group', 'attempt_started_at', 'recorded_at', 'retest_of',
                'reviewer', 'observation_basis', 'assessment_reason', 'retrieval_verdict', 'error_type',
                'trace_reference', 'retrieved_evidence_ids', 'sid', 'latency_ms', 'fault_mechanism', 'recovery_observation']
CONTENT_GROUPS = {'product_price_stock', 'budget_filter', 'info_policy', 'missing_ambiguous', 'anti_hallucination'}


def now():
    return datetime.now(timezone.utc).isoformat()


def _json(raw):
    return (json.dumps(raw, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def _suites(cases_path):
    raw = cases_path.read_bytes()
    csv_rows(raw, WEEK8_HEADER)
    products = json.loads((ROOT / 'data/products.json').read_bytes())
    rows = load_cases(raw, {p['id'] for p in products})
    validate_week8_statuses(rows)
    snapshots = {'suites/week8.csv': raw}
    suites = {'week8': dict(path=str(cases_path.resolve()), sha256=digest(raw), availability='loaded',
                           case_count=30, content_count=21, behavior_count=9)}
    cases = {}
    for row in rows:
        cases['week8:' + row['case_id']] = dict(row, role='content' if row['group'] in CONTENT_GROUPS else 'behavior', case_hash=identity(row))
    extra_suites, extra_cases, extra_snapshots = optional_suites(SUITE_DIR, ROOT / 'data/week9')
    suites.update(extra_suites)
    cases.update(extra_cases)
    snapshots.update(extra_snapshots)
    return suites, cases, snapshots


def _settings(args, snapshots):
    source_paths = ['data/products.json', 'data/store_policy.md']
    for name in sorted((ROOT / 'agent').glob('*.py')):
        relative = str(name.relative_to(ROOT))
        snapshots['code/' + relative] = name.read_bytes()
    for name in ('llm.py', 'scripts/evaluate_week9.py', 'scripts/week9_records.py', 'scripts/week9_case_suites.py', 'scripts/prepare_week78_acceptance.py', 'config.yaml'):
        snapshots['code/' + name] = (ROOT / name).read_bytes()
    hashes = {}
    for path in source_paths:
        raw = (ROOT / path).read_bytes()
        snapshots['sources/' + path] = raw
        hashes[path] = digest(raw)
    diff = subprocess.check_output(['git', 'diff', 'HEAD', '--binary'], cwd=ROOT)
    snapshots['code/working-tree.diff'] = diff
    code = dict(commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                dirty=bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)),
                diff_sha256=digest(diff),
                source_sha256={key: digest(raw) for key, raw in snapshots.items() if key.startswith('code/')})
    settings = dict(code=code, source_hashes=hashes, input_mode=args.input_mode, origin_platform=args.origin_platform,
                    service_mode='real' if args.execution_mode == 'services' else 'mock',
                    provider='unconfigured', provider_endpoint_identity=None, model='unconfigured', generation={'temperature': 0.2}, retrieval_mode=args.retrieval_mode,
                    graph_identity=None, speech_scope='text_only',
                    runtime={'config_sha256': digest((ROOT / 'config.yaml').read_bytes()), 'invoked': False,
                             'scope': 'direct_agent_or_offline_no_media_runtime'},
                    prompt_identity=digest((ROOT / 'agent/prompts.py').read_bytes()),
                    context_identity=identity({k: digest(v) for k, v in snapshots.items() if k.startswith('code/agent/') and any(n in k for n in ('retrieval', 'catalog', 'query', 'graph'))}),
                    error_logic_identity=digest((ROOT / 'agent/service.py').read_bytes()),
                    question_order=args.case or 'suite_order', session_policy='stateless_agent_no_conversation_history')
    definition_hashes = {key: digest(raw) for key, raw in snapshots.items() if key.startswith('definition_pack/')}
    if definition_hashes:
        settings['definition_pack_hashes'] = definition_hashes
    return settings


def _service_config(args, settings, snapshots, cases):
    if not args.allow_paid_services or not args.sid or not args.case:
        raise ValueError('services require --allow-paid-services, --sid and explicit --case subset')
    if not 1 <= len(args.sid) <= 128 or args.sid != args.sid.strip():
        raise ValueError('SID must contain 1-128 characters')
    if args.observations or args.import_run:
        raise ValueError('cannot import observations while executing services')
    if args.interval < 1 or not math.isfinite(args.interval):
        raise ValueError('services interval must be finite and at least one second')
    args.case_keys = content_keys(args.case, cases)
    # All imports below are unreachable in default/offline mode. No .env copying.
    from agent import service
    if (os.getenv('AGENT_RETRIEVAL_MODE') or 'json_baseline').strip() != args.retrieval_mode:
        raise ValueError('requested retrieval mode does not match actual configured mode')
    provider, model, _, _ = service._provider_config()
    settings.update(provider=provider, model=model, provider_endpoint_identity=digest((os.getenv('LLM_BASE_URL') or 'provider_default').encode()))
    if args.retrieval_mode == 'graph':
        graph = service._runtime_graph()  # Validate actual source pins before any attempt/provider.
        settings['graph_identity'] = graph.graph_version
        settings['source_hashes'] = {key: src['raw_sha256'] for key, src in graph.sources.items()}
        root = Path(os.environ['AGENT_GRAPH_SOURCE_ROOT'])
        # Snapshot only validated sources, never an entire operator directory
        # which may also contain credentials or unrelated private material.
        for source in graph.sources.values():
            relative = source['path']
            snapshots['graph_sources/' + relative] = (root / relative).read_bytes()
        artifact = Path(os.environ['AGENT_GRAPH_ARTIFACT_DIR'])
        # The graph loader validates exactly these files. Neighboring exports or
        # credentials are not evidence; never enumerate or follow file symlinks.
        directory_fd = os.open(artifact, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            artifact_bytes = {}
            for name in ('graph.json', 'manifest.json'):
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
                with os.fdopen(fd, 'rb') as handle:
                    if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                        raise ValueError('graph artifact must be a regular file')
                    artifact_bytes[name] = handle.read()
        finally:
            os.close(directory_fd)
        if digest(artifact_bytes['graph.json']) != graph.graph_version:
            raise ValueError('graph artifact changed after validation')
        from agent.knowledge_sources import strict_json
        expected_manifest = json.loads(json.dumps(
            {key: value for key, value in graph.manifest.items() if key != 'load_source_observations'}, default=dict))
        if strict_json(artifact_bytes['manifest.json'].decode('utf-8')) != expected_manifest:
            raise ValueError('graph manifest changed after validation')
        snapshots.update({'graph_artifact/' + name: raw for name, raw in artifact_bytes.items()})
    return service


def _blank(manifest, key):
    case = manifest['cases'][key]
    row = dict(run_id=manifest['run_id'], suite=key.split(':', 1)[0], case_id=case['case_id'], case_hash=case['case_hash'],
                version_group=manifest['pinned_group'], expected_facts=case['expected_facts'],
                recorded_at=now(), attempt_started_at='', attempt_id='', source=manifest['groups'][manifest['pinned_group']]['input_mode'],
                commit=manifest['groups'][manifest['pinned_group']]['code']['commit'],
                content_verdict='not_run', flow_verdict='not_run', retrieval_verdict='not_run', audio_result='not_observed')
    for field in ('expected_status', 'expected_product_ids', 'required_evidence_ids', 'required_relation_or_rule',
                  'forbidden_claims', 'source_version', 'expected_canonical'):
        if field in case:
            row[field] = case[field]
    if 'original_row' in case:
        row['rubric_notes'] = case['notes']
        row['declared_input_mode'] = case.get('input_mode', '')
        row['declared_platform'] = case.get('platform', '')
    return row


def _read_run(path):
    manifest = json.loads((path / 'manifest.json').read_text())
    for name, hashed in manifest['snapshots'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or digest((path / 'snapshots' / relative).read_bytes()) != hashed:
            raise ValueError('imported snapshot hash mismatch or unsafe path')
    with (path / 'results.csv').open(encoding='utf-8-sig', newline='') as source:
        return manifest, list(csv.DictReader(source))


def _write_results(path, rows):
    # Existing Week8 column order is an import contract; unknown imported fields survive.
    with (ROOT / 'reports/week8/results.csv').open(encoding='utf-8-sig') as source:
        fields = next(csv.reader(source))
    fields += [key for key in EXTRA_FIELDS if key not in fields]
    fields += sorted(set().union(*(set(r) for r in rows)) - set(fields))
    with path.open('x', encoding='utf-8', newline='') as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        target.flush()
        os.fsync(target.fileno())


def _execute(service, args, manifest, rows, directory):
    # Crash journal is exclusive, flushed before dispatch and after each result.
    # A surviving 'started' event means interrupted/unknown, never safe to retry.
    with (directory / 'attempts.jsonl').open('x', encoding='utf-8') as journal:
        for index, key in enumerate(args.case_keys):
            suite, cid = key.split(':', 1)
            row = next(r for r in rows if r['suite'] == suite and r['case_id'] == cid and r.get('run_id') == manifest['run_id'] and not r.get('attempt_started_at'))
            row.update(attempt_id=uuid.uuid4().hex, attempt_started_at=now(), sid=args.sid,
                       source=args.input_mode, live_id='', comment_id='', request_id=uuid.uuid4().hex,
                       retest_of=args.retest_of or '',
                       observation_basis='direct_agent_text_only', notes='No HTTP/TTS/avatar/capture/audio acceptance.')
            def record(event):
                journal.write(json.dumps(dict(event=event, row=row), ensure_ascii=False) + '\n')
                journal.flush()
                os.fsync(journal.fileno())
            record('started')
            start = time.perf_counter()
            try:
                response, trace = service.answer_question_with_trace(args.sid, manifest['cases'][key]['question_or_action'], request_id=row['request_id'])
                row.update(actual_answer=response['answer'], actual_ids=json.dumps(response['product_ids']), actual_status=response['status'])
                # Returned receipt attests its prior ordinary trace write, not this future file.
                trace_path = directory / 'private' / (row['attempt_id'] + '.json')
                trace_path.parent.mkdir(mode=0o700, exist_ok=True)
                fd = os.open(trace_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(_json(dict(receipt_kind='prior_trace_write_receipt', trace=trace)))
                    handle.flush()
                    os.fsync(handle.fileno())
                row['trace_reference'] = str(trace_path.relative_to(directory))
                if response['status'] == 'error':
                    row.update(error=trace.get('reason', 'agent_error'), error_type='agent_error')
                elif trace.get('persistence', {}).get('status') != 'written':
                    row.update(error='trace_storage_unavailable', error_type='evidence_error')
            except Exception:
                # No raw exception may contain credentials/provider response text.
                row.update(error='direct_agent_or_receipt_failure', error_type='execution_error')
            row.update(latency_ms=str(round((time.perf_counter()-start)*1000, 3)), recorded_at=now())
            record('finished')
            if row.get('error'):
                break  # All remaining prepared rows stay not_run, no implicit retries.
            if index + 1 < len(args.case):
                time.sleep(args.interval)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--cases', type=Path, default=ROOT / 'tests/week8/acceptance_cases.csv')
    parser.add_argument('--execution-mode', choices=['offline', 'services'], default='offline')
    parser.add_argument('--allow-paid-services', action='store_true')
    parser.add_argument('--sid')
    parser.add_argument('--case', action='append')
    parser.add_argument('--interval', type=float, default=2)
    parser.add_argument('--variant', choices=['baseline', 'candidate'], default='candidate')
    parser.add_argument('--input-mode', choices=['simulated', 'replay'], default='simulated')
    parser.add_argument('--origin-platform', choices=['simulated', 'captured_replay'], default='simulated')
    parser.add_argument('--retrieval-mode', choices=['json_baseline', 'graph'], default='json_baseline')
    parser.add_argument('--observations', type=Path, help='legacy CSV; no invented execution timestamps or modes')
    parser.add_argument('--import-run', type=Path, help='immutable manifest+results+snapshots from an earlier run')
    parser.add_argument('--compare-baseline', type=Path)
    parser.add_argument('--retest-run', type=Path, help='prior run whose failed/history rows must be retained')
    parser.add_argument('--retest-of', help='one explicit prior attempt ID; subset must name exactly that case')
    args = parser.parse_args(argv)
    try:
        if args.output_dir.exists():
            raise ValueError('run directory already exists; overwriting runs is forbidden')
        if bool(args.retest_run) != bool(args.retest_of):
            raise ValueError('retest requires --retest-run and --retest-of together')
        if args.retest_run and (args.execution_mode != 'services' or args.import_run or args.observations):
            raise ValueError('explicit retest uses services and separate prior run')
        if args.observations and args.import_run:
            raise ValueError('choose observations or import-run')
        if (args.input_mode == 'replay') != (args.origin_platform == 'captured_replay'):
            raise ValueError('replay input requires captured_replay origin; no LIVE adapter in evaluator')
        suites, cases, snapshots = _suites(args.cases)
        settings = _settings(args, snapshots)
        service = _service_config(args, settings, snapshots, cases) if args.execution_mode == 'services' else None
        gid = identity(settings)
        run_id = args.output_dir.name
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', run_id):
            raise ValueError('invalid run ID')
        manifest = dict(schema_version='week9-run-v1', run_id=run_id, created_at=now(), evaluator_version=VERSION,
                        variant=args.variant, execution_mode=args.execution_mode,
                        execution_path='direct_agent' if service else 'offline_records', text_only=True,
                        permitted_scope='technical_evaluation_not_human_acceptance', review_provenance='not_reviewed',
                        suites=suites, cases=cases, pinned_group=gid, groups={gid: settings})
        rows = [_blank(manifest, key) for key in cases]
        if args.observations:
            raw = args.observations.read_bytes()
            snapshots['imports/original-results.csv'] = raw
            imported = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
            rows = [dict(row, suite=row.get('suite') or 'week8') for row in imported]
            # Legacy records have unknown mode/version unless they carry a verified manifest.
            if any(row.get('attempt_started_at') or row.get('version_group') for row in rows):
                raise ValueError('versioned attempts require --import-run with source manifest/snapshots')
        if args.import_run:
            previous, rows = _read_run(args.import_run)
            if previous['cases'] != cases:
                raise ValueError('imported cases/rubric differ from selected snapshot')
            manifest['groups'].update(previous['groups'])
            manifest['pinned_group'] = previous['pinned_group']
            snapshots['imports/original-results.csv'] = (args.import_run / 'results.csv').read_bytes()
            manifest['imported_run_id'] = previous['run_id']
            manifest['imported_manifest'] = previous
            for name, hashed in previous['snapshots'].items():
                snapshots['imports/' + name] = (args.import_run / 'snapshots' / name).read_bytes()
        if args.retest_run:
            previous, prior_rows = _read_run(args.retest_run)
            summarize(previous, prior_rows)
            targets = [r for r in prior_rows if r.get('attempt_id') == args.retest_of and r.get('attempt_started_at')]
            if (len(targets) != 1 or args.case_keys != [targets[0]['suite'] + ':' + targets[0]['case_id']]
                    or previous['cases'] != cases):
                raise ValueError('retest target must be one known prior attempt of the exact selected case/rubric')
            manifest['groups'].update(previous['groups'])
            snapshots['prior/original-results.csv'] = (args.retest_run / 'results.csv').read_bytes()
            manifest['prior_run_manifest'] = previous
            rows = prior_rows + rows
            for name in previous['snapshots']:
                snapshots['prior/' + name] = (args.retest_run / 'snapshots' / name).read_bytes()
        summarize(manifest, rows)  # Fail closed before any output or execution.
        baseline = _read_run(args.compare_baseline) if args.compare_baseline else None
        manifest['snapshots'] = {name: digest(raw) for name, raw in snapshots.items()}
        args.output_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
        for name, raw in snapshots.items():
            path = args.output_dir / 'snapshots' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        (args.output_dir / 'manifest.json').write_bytes(_json(manifest))
        if service:
            _execute(service, args, manifest, rows, args.output_dir)
        _write_results(args.output_dir / 'results.csv', rows)
        (args.output_dir / 'summary.json').write_bytes(_json(summarize(manifest, rows)))
        if baseline:
            (args.output_dir / 'comparison.json').write_bytes(_json(compare_runs(*baseline, manifest, rows)))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        # Validation messages are our own; never expose provider exceptions.
        parser.exit(1, f'Evaluation failed: {type(exc).__name__}: {exc}\n')
    print(f'Recorded {args.output_dir}; acceptance/audio remain independently unverified.')
    return 1 if service and any(r.get('error') and r.get('run_id') == run_id for r in rows) else 0


if __name__ == '__main__':
    raise SystemExit(main())
