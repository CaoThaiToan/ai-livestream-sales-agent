#!/usr/bin/env python3
"""Bounded TikTok-to-existing-SID sidecar. Retry POST only for verified HTTP 429 full.

Read the bearer only from --token-env. Choose a trusted loopback/LAN origin and
fresh private output directory. Accepted/duplicate acknowledge queue identity,
never graph correctness, audio completion, or G4 acceptance. Ctrl-C stops intake
and abandons backlog; an in-flight POST can remain unknown_delivery.
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

PROJECT_ROOT=Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path: sys.path.insert(0,str(PROJECT_ROOT))

from collectors.contracts import CaptureEvent
from collectors.dispatch_evidence import EvidenceFailure, EvidenceLedger
from collectors.dispatch_transport import PostTransport
from collectors.dispatcher import Dispatcher, utcnow
from collectors.tiktok import ProviderUnavailable, TikTokProvider, parse_target

PROGRESS_INTERVAL = 30
STATUS_INTERVAL = 2
CONNECT_DELAY = 2


def _notice(message):
    # Keep stdout machine-readable. A closed terminal must not stop dispatch.
    try:
        print(f'[TikTok] {message}', file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


def _counts(counters):
    return (f"đã thu {counters.get('received', 0)} · máy chủ nhận {counters.get('accepted', 0)} lượt riêng"
            f" · đã gộp {counters.get('grouped', 0)} · đã lọc {counters.get('filtered', 0)}"
            f" · không gửi {counters.get('not_sent', 0)} · số lần đầy {counters.get('queue_full', 0)}"
            f" · bị từ chối {counters.get('rejected', 0)} · chưa rõ kết quả {counters.get('unknown_delivery', 0)}")


def _stop_notice(report):
    reason = report['stop_reason']
    status = report.get('rejection_http_status')
    if reason == 'duration':
        reason = f"hết thời gian ({report['duration_limit_seconds']:g} giây). Chạy lại bộ thu với thư mục mới để tiếp tục."
    elif reason == 'http_rejection' and status:
        reason = f'máy chủ từ chối (HTTP {status}).'
    _notice(f"Đã dừng bộ thu · {reason} · {_counts(report['counters'])}")


async def run_collector(target, base_url, sessionid, output_dir, token_env, *, duration=600,
                        max_age=30, future_tolerance=5, provider=None, transport=None, environ=None,
                        show_progress=False, connect_attempts=1):
    """One connection epoch; immutable room/SID and independent 2s cleanup."""
    handle=parse_target(target)
    if connect_attempts not in (1, 2):
        raise ValueError('invalid_connect_attempts')
    if duration is not None and (not isinstance(duration, (int, float)) or not math.isfinite(duration)
                                 or not 0 < duration <= 3600):
        raise ValueError('invalid_duration')
    if any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0 <= v <= 3600 for v in (max_age,future_tolerance)):
        raise ValueError('invalid_policy')
    if not isinstance(sessionid,str) or not 1 <= len(sessionid.strip()) <= 128:
        raise ValueError('invalid_sessionid')
    if not isinstance(token_env,str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}',token_env):
        raise ValueError('invalid_token_env')
    # Validate both production destination and token even with injectable transport.
    configured=PostTransport(base_url,(os.environ if environ is None else environ).get(token_env,''))
    transport=transport or configured
    ledger=EvidenceLedger(output_dir, compact=duration is None)
    d=None; connected=asyncio.Event(); tasks=[]; condition='provider_ended'; accepting=True
    cleanup_status='ok'
    status_task = None
    before_connection = 0
    loop = asyncio.get_running_loop()
    connected_at = None

    def remaining_time():
        deadline = timer.when()
        return None if deadline is None else max(0, math.ceil(deadline - loop.time()))


    def include_early_comments(report):
        # status() provides a fresh counters dict for each snapshot.
        if before_connection:
            for name in ('received', 'not_sent'):
                report['counters'][name] = report['counters'].get(name, 0) + before_connection
        return report

    async def send_status(report, remaining, elapsed):
        counts = report['counters']
        state = 'stopped' if report['stopped'] else ('backpressure' if report['backpressure'] else 'connected')
        payload = {
            'sessionid': d.config.sessionid, 'run_id': report['run_id'], 'state': state,
            'received': counts.get('received', 0), 'not_sent': counts.get('not_sent', 0),
            'buffered': report['buffered'], 'unknown_delivery': counts.get('unknown_delivery', 0),
            'elapsed_seconds': elapsed, 'stop_reason': report['stop_reason'],
        }
        try:
            if remaining is not None:
                payload['remaining_seconds'] = remaining
            return await transport.send_status(payload)
        except Exception:
            # An unavailable dashboard must not interrupt speech or hide the final report.
            return False

    async def publish_status():
        await connected.wait()
        reachable = True
        while not d.stopped:
            ok = await send_status(include_early_comments(d.status()), remaining_time(),
                                   int(loop.time() - connected_at))
            if reachable and not ok and show_progress:
                _notice('Chưa cập nhật được bảng theo dõi. Kiểm tra máy chủ và SID.')
            reachable = ok
            await asyncio.sleep(STATUS_INTERVAL)

    def progress():
        remaining = remaining_time()
        if remaining == 0 or (d is not None and d.stopped):
            return
        state = 'Đang chờ kết nối' if d is None else 'Đã kết nối'
        if d is not None and d.status()['backpressure']:
            state = 'Đang chờ hàng đợi trống chỗ (HTTP 429), sẽ tự gửi lại'
        counts = '' if d is None else ' · ' + _counts(include_early_comments(d.status())['counters'])
        timing = ''
        if remaining is not None:
            timing = f' · còn {remaining // 60:02d}:{remaining % 60:02d}'
        elif connected_at is not None:
            elapsed = int(loop.time() - connected_at)
            timing = f' · đã kết nối {elapsed // 3600:02d}:{elapsed // 60 % 60:02d}:{elapsed % 60:02d}'
        _notice(f'{state}{timing}{counts}')

    def emit(event):
        nonlocal d, before_connection, connected_at
        if not accepting or (d is not None and d.stopped): return
        if event.kind == 'connected':
            if d is not None:
                d.stop('reconnected'); return
            d=Dispatcher(sessionid,event.native_live_id,utcnow(),transport,ledger,
                         max_age=max_age,future_tolerance=future_tolerance,
                         target=handle,endpoint=configured.endpoint,collector_version=provider.version)
            connected_at = loop.time()
            connected.set()
            if show_progress: progress()
        elif event.kind == 'disconnected':
            if d is not None: d.stop('disconnected')
        elif event.kind == 'comment':
            captured=CaptureEvent(uuid4().hex,'tiktok',event.native_live_id,event.native_comment_id,
                event.raw_text,utcnow().isoformat(),event.platform_created_at,provider.version,
                'platform_created_at' if event.platform_created_at is not None else 'received_at',event.platform_timestamp_raw)
            if d is not None: d.try_enqueue(captured)
            else:
                before_connection += 1
                ledger.append({'schema_version':1,'phase':'terminal','capture':asdict(captured),
                    'outcome':'not_sent','reason_code':'not_connected','timestamp':utcnow().isoformat()})

    async def dispatch():
        await connected.wait()
        await d.run()

    async def listen():
        nonlocal provider
        for attempt in range(connect_attempts):
            if provider is None:
                provider = TikTokProvider(handle)
            try:
                await provider.listen(emit)
                return
            except (TimeoutError, ConnectionError):
                # A new socket is safe only before any room or comment exists.
                if d is not None or before_connection or attempt + 1 >= connect_attempts:
                    raise
                await asyncio.wait_for(provider.close(), timeout=2)
                provider = None
                await asyncio.sleep(CONNECT_DELAY)

    try:
        async with asyncio.timeout(duration) as timer:
            if show_progress: progress()
            tasks=[asyncio.create_task(listen()),asyncio.create_task(dispatch())]
            # Heartbeat failure cannot terminate a live comment stream.
            if hasattr(transport, 'send_status'):
                status_task = asyncio.create_task(publish_status())
            while True:
                done, _ = await asyncio.wait(tasks, timeout=PROGRESS_INTERVAL if show_progress else None,
                                             return_when=asyncio.FIRST_COMPLETED)
                if done: break
                progress()
            # Surface only fixed failure codes. Never print SDK/HTTP exceptions.
            if tasks[0].done(): await tasks[0]
    except TimeoutError:
        # A timeout raised by the provider can precede the operator's deadline.
        condition='duration' if timer.expired() else 'provider_error'
    except asyncio.CancelledError:
        condition='cancelled'
        raise
    except EvidenceFailure: condition='evidence_failure'
    except ProviderUnavailable as exc:
        condition = str(exc) if str(exc) in {'not_live', 'target_not_found', 'version_mismatch'} else 'provider_error'
    except Exception: condition='provider_error'
    finally:
        elapsed = int(loop.time() - connected_at) if connected_at is not None else 0
        accepting=False
        if d is not None: d.stop(condition)
        if status_task is not None: tasks.append(status_task)
        for task in tasks: task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        if provider is not None:
            try: await asyncio.wait_for(asyncio.create_task(provider.close()),timeout=2)
            except (Exception,asyncio.CancelledError): cleanup_status='failed'
        summary=(d.status() if d is not None else {'stopped':True,'stop_reason':condition,'buffered':0,
            'in_flight':None,'counters':{},'recent':[],'evidence_failed':ledger.failed,'acceptance':'not_verified'})
        include_early_comments(summary)
        summary.update({'cleanup_status':cleanup_status,'duration_limit_seconds':duration,
            'freshness_policy':{'max_age_seconds':max_age,'future_tolerance_seconds':future_tolerance}})
        try:
            ledger.append({'schema_version':1,'phase':'summary','timestamp':utcnow().isoformat(),**summary})
        except EvidenceFailure:
            # Reserved run_stopped remains the durable cap boundary if healthy.
            if ledger.failed: summary['evidence_failed']=True
        ledger.close()
        if status_task is not None and d is not None:
            await send_status(summary, None if duration is None else 0, elapsed)
    return summary


class SafeParser(argparse.ArgumentParser):
    def error(self,message): self.exit(2,'Invalid arguments. Use --help for usage.\n')


def main(argv=None):
    parser=SafeParser(description=__doc__)
    parser.add_argument('--target',required=True)
    parser.add_argument('--base-url',required=True,help='chosen loopback/RFC1918/ULA origin')
    parser.add_argument('--session-id',required=True,help='existing authenticated avatar SID')
    parser.add_argument('--output-dir',required=True,type=Path,help='fresh private directory')
    parser.add_argument('--token-env',required=True,help='name of environment variable, never the bearer value')
    parser.add_argument('--duration', type=lambda value: None if value == 'unlimited' else float(value),
                        default=600, help='unlimited or seconds including connection time (default 600, max 3600)')
    parser.add_argument('--max-age',type=float,default=30,help='provider age limit at submission, seconds (policy)')
    parser.add_argument('--future-tolerance',type=float,default=5,help='provider time ahead of receipt, seconds (policy)')
    parser.add_argument('--connect-attempts', type=int, choices=(1, 2), default=1)
    args=parser.parse_args(argv)
    try:
        report=asyncio.run(run_collector(args.target,args.base_url,args.session_id,args.output_dir,args.token_env,
            duration=args.duration,max_age=args.max_age,future_tolerance=args.future_tolerance,show_progress=True,
            connect_attempts=args.connect_attempts))
    except KeyboardInterrupt:
        print('{"status":"cancelled","acceptance":"not_verified"}'); return 130
    except (ValueError,OSError,EvidenceFailure):
        print('{"status":"invalid_configuration_or_evidence_failure","acceptance":"not_verified"}'); return 2
    print(json.dumps(report,ensure_ascii=False,allow_nan=False), flush=True)
    _stop_notice(report)
    if report['evidence_failed']:
        print('{"status":"evidence_failure","action":"stopped_preserve_partial_tail"}',file=sys.stderr)
        return 2
    return 0 if report['stop_reason'] in {'duration','provider_ended'} and report['cleanup_status']=='ok' else 1


if __name__ == '__main__': raise SystemExit(main())
