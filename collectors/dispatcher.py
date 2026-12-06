"""Bounded, no-replay TikTok capture-to-queue dispatcher; no backend imports."""
from __future__ import annotations

import asyncio
from collections import Counter, deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
from uuid import uuid4

from collectors.contracts import CaptureEvent
from collectors.normalize import canonicalize, IdentityRegistry, IdentityRegistryFull
from collectors.dispatch_evidence import EvidenceFailure, EvidenceLedger
from collectors.dispatch_transport import SubmissionResult, encode_payload


def utcnow(): return datetime.now(timezone.utc)


def _time(value):
    if not isinstance(value,str): raise ValueError('invalid_time')
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError('invalid_time')
    return parsed


@dataclass(frozen=True)
class EnqueueResult:
    capture_id: str
    outcome: str
    reason_code: str


@dataclass(frozen=True)
class RunConfig:
    sessionid: str
    room: str
    armed_at: datetime
    max_age: float = 30
    future_tolerance: float = 5
    target: str | None = None
    endpoint: str | None = None
    collector_version: str | None = None


class Dispatcher:
    """Single event-loop owner, <=50 outstanding including active submission.

    Every admission reserves capture, durable intent and terminal slots. A
    separate stop slot survives cap exhaustion; physical disk errors fail closed.
    Registry is bounded 2000 without eviction. Run/SID/room cannot be rebound.
    """
    def __init__(self, sessionid, room, armed_at, transport, ledger: EvidenceLedger, *, now=utcnow, max_age=30, future_tolerance=5, target=None, endpoint=None, collector_version=None):
        if (not isinstance(armed_at,datetime) or armed_at.tzinfo is None or armed_at.utcoffset() is None
                or any(not isinstance(v,(int,float)) or not math.isfinite(v) or v < 0 for v in (max_age,future_tolerance))):
            raise ValueError('invalid_policy')
        # Task2 validation is the authority for identity/SID normalization.
        probe=CaptureEvent('config','tiktok',room,'config','config',armed_at.isoformat(),None,'config')
        normalized=canonicalize(probe,sessionid)
        self._config=RunConfig(normalized['sessionid'],room,armed_at,max_age,future_tolerance,target,endpoint,collector_version)
        self.transport,self.ledger,self.now=transport,ledger,now
        self.run_id=ledger.run_id; self._queue=deque(); self._active=None
        self._registry=IdentityRegistry(); self._counts=Counter(); self._recent=deque(maxlen=20)
        self.stopped=False; self.stop_reason=None; self.evidence_failed=False
        self._wake=asyncio.Event()
        self._stop_reservation=ledger.reserve(ledger.row_limit)
        self._write('run_started', policy={'max_age_seconds':max_age,'future_tolerance_seconds':future_tolerance,
            'armed_at':armed_at.isoformat(),'normalization_version':'tiktok/v1','sessionid':self.config.sessionid,'room':room,
            'target':target,'endpoint':endpoint,'collector_version':collector_version})

    @property
    def config(self): return self._config

    def _write(self, phase, *, event=None, canonical=None, attempt_id=None, reservation=None, **fields):
        row={'schema_version':1,'run_id':self.run_id,'timestamp':self.now().isoformat(),
            'phase':phase,'capture_id':event.capture_id if event else None,'canonical':canonical,
            'attempt_id':attempt_id,'outcome':None,'reason_code':None,'http_status':None,'request_id':None,**fields}
        self.ledger.append(row,reservation=reservation)

    def _fatal(self):
        self.evidence_failed=True; self.stopped=True; self.stop_reason='evidence_failure'
        # Explicit status indicates evidence loss; never claim unsaved outcomes.
        self._counts['unpersisted_abandoned']+=len(self._queue)
        self._queue.clear(); self._wake.set()

    def _freshness(self,event):
        if event.platform_created_at is None: return 'missing_platform_time'
        try: stamp=_time(event.platform_created_at); received=_time(event.received_at)
        except (ValueError,TypeError,OverflowError): return 'invalid_platform_time'
        if stamp < self.config.armed_at: return 'historical'
        if (stamp-received).total_seconds() > self.config.future_tolerance: return 'future_platform_time'
        if (self.now()-stamp).total_seconds() > self.config.max_age: return 'stale'
        return None

    def _record_result(self,event,canonical,result,reservation,attempt_id=None):
        self._write('terminal',event=event,canonical=canonical,reservation=reservation,attempt_id=attempt_id,
            outcome=result.delivery,reason_code=result.reason_code,http_status=result.http_status,
            request_id=result.request_id,record_status=result.record_status)
        self.ledger.release(reservation)
        self._counts[result.delivery]+=1
        self._recent.append({'capture_id':event.capture_id,'outcome':result.delivery,'reason_code':result.reason_code,'request_id':result.request_id})

    def try_enqueue(self,event: CaptureEvent) -> EnqueueResult:
        if self.stopped: return EnqueueResult(event.capture_id,'stopped',self.stop_reason)
        reservation=None; canonical=None
        try:
            # Reserve before recording/admitting any event, including rejects.
            reservation=self.ledger.reserve(3*self.ledger.row_limit)
            reason=self._freshness(event)
            try:
                canonical=canonicalize(event,self.config.sessionid)
                encode_payload(canonical)
            except ValueError:
                reason=reason or 'invalid_capture'
            self._write('capture',event=event,canonical=canonical,reservation=reservation,capture=asdict(event))
            if event.native_live_id != self.config.room:
                reason='room_changed'
            observation=None
            if canonical is not None:
                observation=self._registry.observe(event)
                if observation in {'duplicate','conflict'}: reason=observation
                if observation == 'conflict':
                    # A pending original is now ambiguous too. Never post that
                    # identity after learning of conflicting captured content.
                    retained=deque()
                    while self._queue:
                        pending,payload,pending_reservation=self._queue.popleft()
                        if all(payload[k] == canonical[k] for k in ('source','live_id','comment_id')):
                            self._record_result(pending,payload,SubmissionResult('not_sent','conflict'),pending_reservation)
                        else: retained.append((pending,payload,pending_reservation))
                    self._queue=retained
            if reason is None and len(self._queue)+(self._active is not None) >= 50: reason='buffer_full'
            if reason:
                self._record_result(event,canonical,SubmissionResult('not_sent',reason),reservation)
                if reason=='room_changed': self.stop(reason)
                return EnqueueResult(event.capture_id,reason if reason in {'buffer_full','duplicate','conflict'} else 'invalid',reason)
            self._queue.append((event,canonical,reservation)); self._counts['admitted']+=1
            self._wake.set()
            return EnqueueResult(event.capture_id,'admitted','buffered')
        except IdentityRegistryFull:
            if reservation is not None:
                try: self._record_result(event,canonical,SubmissionResult('not_sent','identity_registry_full'),reservation)
                except EvidenceFailure: self._fatal()
            self.stop('identity_registry_full')
            return EnqueueResult(event.capture_id,'stopped','identity_registry_full')
        except EvidenceFailure as exc:
            if reservation is not None and not self.ledger.failed:
                # A bounded metadata-only terminal explains why a raw capture
                # could not be stored; never truncate it into a valid payload.
                try:
                    self._record_result(event,None,SubmissionResult('not_sent','evidence_row_too_large'),reservation)
                except EvidenceFailure: self._fatal()
            if reservation is not None: self.ledger.release(reservation)
            if self.ledger.failed or self.evidence_failed: self._fatal()
            else: self.stop('evidence_cap' if str(exc)=='evidence_cap' else 'evidence_row_too_large')
            return EnqueueResult(event.capture_id,'stopped',self.stop_reason)

    async def dispatch_one(self):
        if self.stopped or self._active is not None or not self._queue: return
        event,canonical,reservation=self._queue.popleft()
        self._active=event; attempt_id=None
        try:
            reason=self._freshness(event)
            if reason:
                result=SubmissionResult('not_sent',reason)
            else:
                attempt_id=uuid4().hex
                self._write('submission_started',event=event,canonical=canonical,attempt_id=attempt_id,reservation=reservation,
                    outcome='intent',reason_code='single_post')  # fsync completes before invoke
                # Intent persistence can itself outlast the freshness window.
                # Keep its durable record, but do not invoke POST after expiry.
                reason=self._freshness(event)
                if reason:
                    result=SubmissionResult('not_sent',reason)
                else:
                    try:
                        result=await self.transport.submit_once(canonical)
                    except asyncio.CancelledError:
                        result=SubmissionResult('unknown_delivery','attempt_cancelled',stop_dispatch=True)
                    except Exception:
                        # Invocation already started; even an unexpected client
                        # failure cannot safely be classified as not_sent.
                        result=SubmissionResult('unknown_delivery','transport_incomplete',stop_dispatch=True)
            self._record_result(event,canonical,result,reservation,attempt_id)
            if result.stop_dispatch: self.stop(result.reason_code)
        except EvidenceFailure:
            self._fatal()
        finally:
            self._active=None

    async def run(self):
        while not self.stopped:
            self._wake.clear()
            if self._queue: await self.dispatch_one()
            else: await self._wake.wait()

    def stop(self,reason='operator_stop'):
        if self.stopped: return
        # Only caller-owned bounded codes are exposed, never exception strings.
        allowed={'operator_stop','duration','disconnected','reconnected','room_changed','provider_ended','provider_error',
                 'cancelled','evidence_cap','evidence_row_too_large','identity_registry_full','http_rejection',
                 'invalid_response','transport_incomplete','attempt_cancelled','response_too_large','invalid_encoding','invalid_framing','invalid_payload','test'}
        reason=reason if reason in allowed else 'operator_stop'
        self.stopped=True; self.stop_reason=reason; self._wake.set()
        try:
            while self._queue:
                event,canonical,reservation=self._queue.popleft()
                self._record_result(event,canonical,SubmissionResult('not_sent',reason),reservation)
            self._write('run_stopped',reservation=self._stop_reservation,outcome='stopped',reason_code=reason)
        except EvidenceFailure: self._fatal()

    def status(self):
        return {'run_id':self.run_id,'stopped':self.stopped,'stop_reason':self.stop_reason,
            'buffered':len(self._queue),'in_flight':self._active.capture_id if self._active else None,
            'counters':dict(self._counts),'recent':list(self._recent),'evidence_failed':self.evidence_failed,
            'acceptance':'not_verified'}
