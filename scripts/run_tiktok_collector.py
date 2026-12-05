#!/usr/bin/env python3
"""Bounded TikTok-to-existing-SID sidecar. Private evidence; no auto retry.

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
from collectors.tiktok import TikTokProvider, parse_target


async def run_collector(target, base_url, sessionid, output_dir, token_env, *, duration=600,
                        max_age=30, future_tolerance=5, provider=None, transport=None, environ=None):
    """One connection epoch; immutable room/SID and independent 2s cleanup."""
    handle=parse_target(target)
    if not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 0 < duration <= 3600:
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
    ledger=EvidenceLedger(output_dir)
    d=None; connected=asyncio.Event(); tasks=[]; condition='provider_ended'; accepting=True
    cleanup_status='ok'

    def emit(event):
        nonlocal d
        if not accepting or (d is not None and d.stopped): return
        if event.kind == 'connected':
            if d is not None:
                d.stop('reconnected'); return
            d=Dispatcher(sessionid,event.native_live_id,utcnow(),transport,ledger,
                         max_age=max_age,future_tolerance=future_tolerance,
                         target=handle,endpoint=configured.endpoint,collector_version=provider.version)
            connected.set()
        elif event.kind == 'disconnected':
            if d is not None: d.stop('disconnected')
        elif event.kind == 'comment':
            captured=CaptureEvent(uuid4().hex,'tiktok',event.native_live_id,event.native_comment_id,
                event.raw_text,utcnow().isoformat(),event.platform_created_at,provider.version,
                'platform_created_at' if event.platform_created_at is not None else 'received_at',event.platform_timestamp_raw)
            if d is not None: d.try_enqueue(captured)
            else:
                ledger.append({'schema_version':1,'phase':'terminal','capture':asdict(captured),
                    'outcome':'not_sent','reason_code':'not_connected','timestamp':utcnow().isoformat()})

    async def dispatch():
        await connected.wait()
        await d.run()

    try:
        async with asyncio.timeout(duration):
            if provider is None: provider=TikTokProvider(handle)
            tasks=[asyncio.create_task(provider.listen(emit)),asyncio.create_task(dispatch())]
            await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            # Surface only fixed failure codes. Never print SDK/HTTP exceptions.
            if tasks[0].done(): await tasks[0]
    except TimeoutError: condition='duration'
    except asyncio.CancelledError:
        condition='cancelled'
        raise
    except EvidenceFailure: condition='evidence_failure'
    except Exception: condition='provider_error'
    finally:
        accepting=False
        if d is not None: d.stop(condition)
        for task in tasks: task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        if provider is not None:
            try: await asyncio.wait_for(asyncio.create_task(provider.close()),timeout=2)
            except (Exception,asyncio.CancelledError): cleanup_status='failed'
        summary=(d.status() if d is not None else {'stopped':True,'stop_reason':condition,'buffered':0,
            'in_flight':None,'counters':{},'recent':[],'evidence_failed':ledger.failed,'acceptance':'not_verified'})
        summary.update({'cleanup_status':cleanup_status,'duration_limit_seconds':duration,
            'freshness_policy':{'max_age_seconds':max_age,'future_tolerance_seconds':future_tolerance}})
        try:
            ledger.append({'schema_version':1,'phase':'summary','timestamp':utcnow().isoformat(),**summary})
        except EvidenceFailure:
            # Reserved run_stopped remains the durable cap boundary if healthy.
            if ledger.failed: summary['evidence_failed']=True
        ledger.close()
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
    parser.add_argument('--duration',type=float,default=600,help='seconds, >0 and <=3600')
    parser.add_argument('--max-age',type=float,default=30,help='provider age limit at submission, seconds (policy)')
    parser.add_argument('--future-tolerance',type=float,default=5,help='provider time ahead of receipt, seconds (policy)')
    args=parser.parse_args(argv)
    try:
        report=asyncio.run(run_collector(args.target,args.base_url,args.session_id,args.output_dir,args.token_env,
            duration=args.duration,max_age=args.max_age,future_tolerance=args.future_tolerance))
    except KeyboardInterrupt:
        print('{"status":"cancelled","acceptance":"not_verified"}'); return 130
    except (ValueError,OSError,EvidenceFailure):
        print('{"status":"invalid_configuration_or_evidence_failure","acceptance":"not_verified"}'); return 2
    print(json.dumps(report,ensure_ascii=False,allow_nan=False))
    if report['evidence_failed']:
        print('{"status":"evidence_failure","action":"stopped_preserve_partial_tail"}',file=sys.stderr)
        return 2
    return 0 if report['stop_reason'] in {'duration','provider_ended'} and report['cleanup_status']=='ok' else 1


if __name__ == '__main__': raise SystemExit(main())
