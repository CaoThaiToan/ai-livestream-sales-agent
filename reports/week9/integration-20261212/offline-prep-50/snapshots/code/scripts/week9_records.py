"""Pure evaluation validation, denominator selection, and paired comparison."""
from collections import Counter
from datetime import datetime
import hashlib
import json
import math

VERDICTS = {'pass', 'fail', 'not_run', 'blocked', 'not_applicable'}
AUDIO = {'full', 'cut', 'silent', 'not_observed', 'not_applicable'}
DIMENSIONS = ('content', 'flow', 'retrieval')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode())


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.utcoffset() is None:
        raise ValueError('timestamp must include timezone')
    return parsed


def validate_rows(manifest, rows):
    cases = manifest['cases']
    ids = {}
    for row in rows:
        key = row['suite'] + ':' + row['case_id']
        if key not in cases:
            raise ValueError('unknown suite/case')
        if row.get('case_hash') and row['case_hash'] != cases[key]['case_hash']:
            raise ValueError('case/rubric hash mismatch')
        if row.get('version_group') and row['version_group'] not in manifest['groups']:
            raise ValueError('unknown version group')
        for dimension in DIMENSIONS:
            value = (row.get(dimension + '_verdict') or 'not_run')
            if value not in VERDICTS:
                raise ValueError('invalid verdict')
            if value in {'blocked', 'not_applicable'} and not row.get('assessment_reason'):
                raise ValueError('assessment requires reason')
        if (row.get('audio_result') or 'not_observed') not in AUDIO:
            raise ValueError('invalid audio assessment')
        if row.get('audio_result') == 'full' and not (row.get('reviewer') and row.get('observation_basis') and row.get('evidence_path')):
            raise ValueError('full audio requires independent observation and evidence')
        if row.get('audio_result') == 'not_applicable' and not row.get('assessment_reason'):
            raise ValueError('audio not applicable requires reason')
        if row.get('recorded_at'):
            timestamp(row['recorded_at'])
        if row.get('attempt_started_at'):
            timestamp(row['attempt_started_at'])
            if not row.get('recorded_at'):
                raise ValueError('attempt requires recorded_at')
            if not row.get('attempt_id') or not row.get('version_group') or not row.get('case_hash'):
                raise ValueError('attempt requires ID and exact case/version pins')
            if row['attempt_id'] in ids:
                raise ValueError('duplicate attempt ID')
            ids[row['attempt_id']] = row
    for row in rows:
        if row.get('retest_of'):
            prior = ids.get(row['retest_of'])
            if (prior is None or prior is row or prior['suite'] != row['suite'] or prior['case_id'] != row['case_id']
                    or timestamp(prior['attempt_started_at']) > timestamp(row['attempt_started_at'])):
                raise ValueError('invalid retest link')
            seen = {row['attempt_id']}
            while prior:
                if prior['attempt_id'] in seen:
                    raise ValueError('cyclic retest')
                seen.add(prior['attempt_id'])
                prior = ids.get(prior.get('retest_of'))
    return rows


def rate(numerator, denominator, unit, selection):
    return dict(numerator=numerator, denominator=denominator, unit=unit,
                selection_rule=selection, rate=numerator / denominator if denominator else None)


def _graded(row, dimension):
    value = (row.get(dimension + '_verdict') or 'not_run')
    # A raw label without an actual review is not a confirmed score.
    if value in {'pass', 'fail'} and not (row.get('reviewer') and row.get('observation_basis')):
        return 'not_run'
    if dimension == 'content' and value == 'pass' and (not row.get('actual_answer') or row.get('actual_status') == 'error'):
        return 'not_run'
    return value


def _view(manifest, selected, planned, unit, selection, group, suite=None):
    cases = manifest['cases']
    keys = {r['suite'] + ':' + r['case_id'] for r in selected}
    eligible = [r for r in selected if cases[r['suite'] + ':' + r['case_id']]['role'] == 'content']
    # All attempted eligible content stays in denominator, including blocked/error/no answer.
    passes = sum(_graded(r, 'content') == 'pass' for r in eligible)
    unattempted = [r for key, r in planned.items() if key not in keys]
    blocked = sum(any(r.get(d + '_verdict') == 'blocked' for d in DIMENSIONS) for r in unattempted)
    audio = Counter((r.get('audio_result') or 'not_observed') for r in selected)
    result = dict(n_planned=len(planned), n_attempted=len(selected), n_unique_attempted=len(keys),
                  n_not_run=len(unattempted)-blocked, n_blocked=blocked,
                  selected_attempt_ids=[r['attempt_id'] for r in selected],
                  system_errors=sum(bool(r.get('error')) for r in selected),
                  content=rate(passes, len(eligible), unit, selection),
                  audio={value: audio[value] for value in sorted(AUDIO)})
    for dimension in DIMENSIONS:
        counts = Counter(_graded(r, dimension) for r in (eligible if dimension == 'content' else selected))
        result[dimension + '_verdicts'] = {value: counts[value] for value in sorted(VERDICTS)}
    result['content'].update(cohort=suite + '_content' if suite else 'combined_content',
                             n_planned=sum(cases[key]['role'] == 'content' for key in planned),
                             failed=sum(_graded(r, 'content') == 'fail' for r in eligible),
                             unassessed=sum(_graded(r, 'content') not in {'pass', 'fail'} for r in eligible),
                             system_or_no_answer=sum(bool(r.get('error')) or not r.get('actual_answer') for r in eligible))
    result['attempted_but_unassessed'] = sum(all(_graded(r, d) not in {'pass', 'fail'} for d in DIMENSIONS) for r in selected)
    result['behavior'] = [{k: r.get(k, '') for k in ('suite', 'case_id', 'attempt_id', 'flow_verdict', 'error', 'fault_mechanism', 'recovery_observation')}
                          for r in selected if cases[r['suite'] + ':' + r['case_id']]['role'] != 'content']
    if group['speech_scope'] != 'independently_observed':
        result['end_to_end'] = dict(scope='unavailable_text_only', numerator=None, denominator=len(eligible),
                                   rate=None, unit=unit, selection_rule=selection)
    else:
        successful = sum(_graded(r, 'content') == 'pass' and _graded(r, 'flow') == 'pass'
                         and r.get('audio_result') in {'full', 'not_applicable'} and not r.get('error') for r in eligible)
        result['end_to_end'] = dict(scope='consultation', **rate(successful, len(eligible), unit, selection))
    samples = [float(r['latency_ms']) for r in selected if r.get('latency_ms')]
    if any(v < 0 or not math.isfinite(v) for v in samples):
        raise ValueError('invalid measured latency')
    result['latency_ms'] = dict(n=len(samples), missing=len(selected)-len(samples),
                                errors=result['system_errors'], mean=sum(samples)/len(samples) if samples else None)
    if suite is None:
        result['by_suite'] = {
            name: _view(manifest, [r for r in selected if r['suite'] == name],
                        {key: row for key, row in planned.items() if key.split(':', 1)[0] == name},
                        unit, selection, group, name)
            for name in manifest['suites']
        }
    roles = {cases[key]['role'] for key in planned}
    result['by_role'] = {role: dict(n_planned=sum(cases[key]['role'] == role for key in planned),
                                   n_attempted=sum(cases[r['suite'] + ':' + r['case_id']]['role'] == role for r in selected))
                         for role in sorted(roles)}
    return result


def summarize(manifest, rows):
    validate_rows(manifest, rows)
    groups = {}
    attempted = [r for r in rows if r.get('attempt_started_at')]
    for gid, group in manifest['groups'].items():
        matching = [r for r in attempted if r['version_group'] == gid]
        matching.sort(key=lambda r: (timestamp(r['attempt_started_at']), timestamp(r['recorded_at']), r['attempt_id']))
        first, latest = {}, {}
        for row in matching:
            key = row['suite'] + ':' + row['case_id']
            first.setdefault(key, row)
            latest[key] = row
        planned = {key: {'content_verdict': 'not_run'} for key in manifest['cases']}
        for row in rows:
            if not row.get('attempt_started_at') and row.get('version_group') == gid:
                planned[row['suite'] + ':' + row['case_id']] = row
        groups[gid] = {'resolved_settings': group}
        for name, selected, unit in [('all_attempts', matching, 'attempts'), ('first', list(first.values()), 'unique_cases'),
                                     ('retests', [r for r in matching if r.get('retest_of')], 'attempts'),
                                     ('latest', list(latest.values()), 'unique_cases')]:
            groups[gid][name] = _view(manifest, selected, planned, unit, name + ' within exact version/settings group', group)
    return dict(schema_version='week9-summary-v1', groups=groups,
                legacy_observations=sum(not r.get('attempt_started_at') and bool(r.get('actual_answer') or r.get('request_id')) for r in rows),
                suites=manifest['suites'], audio_note='completed/HTTP/server end is never independent full audio evidence')


def compare_runs(bm, br, cm, cr):
    validate_rows(bm, br)
    validate_rows(cm, cr)
    bg, cg = bm['groups'][bm['pinned_group']], cm['groups'][cm['pinned_group']]
    common = ('source_hashes', 'input_mode', 'service_mode', 'origin_platform', 'provider', 'provider_endpoint_identity', 'model', 'generation', 'runtime', 'question_order', 'session_policy', 'speech_scope')
    mismatch = [key for key in common if bg[key] != cg[key]]
    if bg.get('definition_pack_hashes') != cg.get('definition_pack_hashes'):
        mismatch.append('definition_pack_hashes')
    changes = [key for key in ('retrieval_mode', 'graph_identity', 'prompt_identity', 'context_identity', 'error_logic_identity', 'code') if bg[key] != cg[key]]
    def latest(manifest, rows):
        selected = {}
        valid = sorted((r for r in rows if r.get('attempt_started_at') and r['version_group'] == manifest['pinned_group']),
                       key=lambda r: (timestamp(r['attempt_started_at']), timestamp(r['recorded_at']), r['attempt_id']))
        for row in valid:
            selected[row['suite'] + ':' + row['case_id']] = row
        return selected
    before, after = latest(bm, br), latest(cm, cr)
    pairs = []
    cohort = set(bm['cases']) | set(cm['cases'])
    content_cohort = {key for manifest in (bm, cm) for key, case in manifest['cases'].items()
                      if case['role'] == 'content'}
    for key in sorted(cohort):
        b, c = before.get(key), after.get(key)
        reasons = list(mismatch)
        if not b or not c:
            reasons.append('missing_attempt')
        if key not in bm['cases'] or key not in cm['cases'] or bm['cases'].get(key) != cm['cases'].get(key):
            reasons.append('case_question_rubric_hash')
        pair = dict(case=key, comparability='unmatched' if reasons else 'comparable', reasons=reasons,
                    baseline_attempt_id=b.get('attempt_id') if b else None, candidate_attempt_id=c.get('attempt_id') if c else None,
                    baseline_observation=b, candidate_observation=c)
        for dim in (*DIMENSIONS, 'audio'):
            if dim == 'content' and key not in content_cohort:
                pair[dim] = None
                continue
            bv = b.get('audio_result') if dim == 'audio' and b else _graded(b, dim) if b else None
            cv = c.get('audio_result') if dim == 'audio' and c else _graded(c, dim) if c else None
            if dim == 'audio':
                bv = 'pass' if bv == 'full' else 'fail' if bv in {'cut', 'silent'} else None
                cv = 'pass' if cv == 'full' else 'fail' if cv in {'cut', 'silent'} else None
            pair[dim] = ('incomplete' if reasons or bv not in {'pass', 'fail'} or cv not in {'pass', 'fail'} else
                         'improved' if (bv, cv) == ('fail', 'pass') else 'regressed' if (bv, cv) == ('pass', 'fail') else 'unchanged_' + bv)
        pairs.append(pair)
    counts = {d: dict(Counter(p[d] for p in pairs if p[d] is not None)) for d in (*DIMENSIONS, 'audio')}
    coverage = dict(n_planned=len(cohort),
                    baseline=dict(n_planned=len(bm['cases']), n_attempted=len(before),
                                  n_unattempted=len(bm['cases'])-len(before)),
                    candidate=dict(n_planned=len(cm['cases']), n_attempted=len(after),
                                   n_unattempted=len(cm['cases'])-len(after)),
                    n_both_attempted=len(set(before) & set(after)),
                    n_missing_attempt=len(cohort - (set(before) & set(after))),
                    incomplete={d: counts[d].get('incomplete', 0) for d in counts})
    # Graph-only attribution is deliberately conservative: code changes may alter any component.
    return dict(attribution='whole_system_before_after', changed_components=changes, pairs=pairs,
                counts=counts, coverage=coverage)
