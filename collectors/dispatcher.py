"""Bounded TikTok dispatcher. Only an explicit queue-full refusal can be retried."""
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
from collectors.sales_policy import classify

FULL_DELAY = 1.0
BUFFER_SIZE = 50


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


@dataclass
class _Pending:
    event: CaptureEvent
    payload: dict[str, str]
    reservation: int
    priority: int
    retry: bool = False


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
    Registry is bounded without eviction. Run/SID/room cannot be rebound.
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
        self._registry=IdentityRegistry(max_entries=20000 if ledger.compact else 2000); self._counts=Counter(); self._recent=deque(maxlen=20)
        self.stopped=False; self.stop_reason=None; self.evidence_failed=False
        self.rejection_http_status=None
        self._retry_after = None
        self._refusals = 0
        self._conflicted = False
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
            request_id=result.request_id,record_status=result.record_status,grouped_into=result.grouped_into)
        self.ledger.release(reservation)
        self._counts[result.delivery]+=1
        self._recent.append({'capture_id':event.capture_id,'outcome':result.delivery,'reason_code':result.reason_code,'request_id':result.request_id})

    def _buffer(self, event, canonical, reservation):
        decision = classify(canonical['text'])
        pending = _Pending(event, canonical, reservation, -1 if decision.skip_reason else decision.priority)
        full = len(self._queue) + (self._active is not None) >= BUFFER_SIZE
        if not full and self._retry_after is None:
            self._queue.append(pending)
            return True

        # Keep the refused POST first. Stable sort preserves arrival order for
        # equal priorities. The active POST never participates in eviction.
        ordered = sorted((*self._queue, pending), key=lambda row: (row.retry, row.priority), reverse=True)
        if full:
            skipped = ordered.pop()
            if skipped is pending:
                return False
            self._record_result(skipped.event, skipped.payload,
                                SubmissionResult('not_sent', 'displaced_by_priority'), skipped.reservation)
        self._queue = deque(ordered)
        return True

    def try_enqueue(self,event: CaptureEvent) -> EnqueueResult:
        if self.stopped: return EnqueueResult(event.capture_id,'stopped',self.stop_reason)
        self._counts['received'] += 1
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
                    if (self._active is not None and self._active.native_comment_id == event.native_comment_id
                            and self._active.native_live_id == event.native_live_id):
                        self._conflicted = True
                    # A pending original is now ambiguous too. Never post that
                    # identity after learning of conflicting captured content.
                    retained=deque()
                    while self._queue:
                        pending = self._queue.popleft()
                        if all(pending.payload[k] == canonical[k] for k in ('source','live_id','comment_id')):
                            self._record_result(pending.event, pending.payload, SubmissionResult('not_sent','conflict'), pending.reservation)
                        else: retained.append(pending)
                    self._queue=retained
            if reason is None and not self._buffer(event, canonical, reservation):
                reason = 'buffer_full'
            if reason:
                self._record_result(event,canonical,SubmissionResult('not_sent',reason),reservation)
                if reason=='room_changed': self.stop(reason)
                return EnqueueResult(event.capture_id,reason if reason in {'buffer_full','duplicate','conflict'} else 'invalid',reason)
            self._counts['admitted']+=1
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
        if self._retry_after is not None:
            await asyncio.sleep(max(0, self._retry_after - asyncio.get_running_loop().time()))
            if self.stopped or self._active is not None or not self._queue: return
        pending = self._queue.popleft()
        event,canonical,reservation = pending.event, pending.payload, pending.reservation
        self._conflicted = False
        self._active=event; attempt_id=None
        result = None
        try:
            reason=self._freshness(event)
            if reason:
                result=SubmissionResult('not_sent',reason)
            else:
                attempt_id=uuid4().hex
                # Keep the reserved final row even through repeated queue refusals.
                retry = pending.retry
                self._write('submission_started',event=event,canonical=canonical,attempt_id=attempt_id,
                    reservation=None if retry else reservation, outcome='intent',
                    reason_code='retry_queue_full' if retry else 'single_post')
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
            if (result.delivery, result.reason_code, result.http_status) == ('rejected', 'http_rejection', 429):
                self._counts['queue_full'] += 1
                if not self.stopped and not self._conflicted:
                    self._write('attempt_rejected', event=event, canonical=canonical, attempt_id=attempt_id,
                                outcome='rejected', reason_code='queue_full', http_status=429)
                    if not pending.retry:
                        self._queue = deque(sorted(self._queue, key=lambda row: row.priority, reverse=True))
                    pending.retry = True
                    self._queue.appendleft(pending)
                    delay = FULL_DELAY * 2 ** min(self._refusals, 2)
                    self._refusals += 1
                    self._retry_after = asyncio.get_running_loop().time() + delay
                    return
                result = SubmissionResult('rejected', 'conflict' if self._conflicted else 'queue_full', 429)
            self._retry_after = None
            self._refusals = 0
            self._record_result(event,canonical,result,reservation,attempt_id)
            # Backlog entries recorded on stop can displace the rejection from recent.
            if result.delivery == 'rejected': self.rejection_http_status=result.http_status
            if result.stop_dispatch: self.stop(result.reason_code)
        except EvidenceFailure as exc:
            if not self.ledger.failed and str(exc) == 'evidence_cap':
                try:
                    if result is None:
                        self._record_result(event, canonical, SubmissionResult('not_sent', 'evidence_cap'), reservation)
                    else:
                        # The server already refused this attempt. Use the reserved
                        # terminal slot if there is no space for an extra retry row.
                        self._record_result(event, canonical, result, reservation, attempt_id)
                        self.rejection_http_status = result.http_status
                    self.stop('evidence_cap')
                except EvidenceFailure:
                    self._fatal()
            else:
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
                pending = self._queue.popleft()
                self._record_result(pending.event, pending.payload, SubmissionResult('not_sent',reason), pending.reservation)
            self._write('run_stopped',reservation=self._stop_reservation,outcome='stopped',reason_code=reason)
        except EvidenceFailure: self._fatal()

    def status(self):
        return {'run_id':self.run_id,'stopped':self.stopped,'stop_reason':self.stop_reason,
            'backpressure':not self.stopped and self._retry_after is not None and bool(self._queue or self._active),
            'rejection_http_status':self.rejection_http_status,
            'buffered':len(self._queue),'in_flight':self._active.capture_id if self._active else None,
            'counters':dict(self._counts),'recent':list(self._recent),'evidence_failed':self.evidence_failed,
            'acceptance':'not_verified'}
