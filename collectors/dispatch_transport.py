"""One bounded, authenticated POST. Queue acknowledgment never proves speech."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
import ipaddress
import json
import math
from urllib.parse import urlsplit

import httpx

MAX_RESPONSE = 65536
LIFECYCLES = {'waiting', 'processing', 'enqueued', 'completed', 'failed', 'stopping', 'cancelled', 'filtered', 'grouped'}
FIELDS = {'sessionid', 'source', 'live_id', 'comment_id', 'text', 'created_at'}


@dataclass(frozen=True)
class SubmissionResult:
    delivery: str
    reason_code: str
    http_status: int | None = None
    request_id: str | None = None
    record_status: str | None = None
    stop_dispatch: bool = False
    grouped_into: str | None = None


def validate_base_url(base_url: str) -> str:
    """Origin-only numeric loopback/RFC1918/ULA; localhost pinned to 127.0.0.1."""
    if not isinstance(base_url, str) or any(ord(c) <= 32 or ord(c) >= 127 for c in base_url) or any(c in base_url for c in '\\?#%'):
        raise ValueError('invalid_base_url')
    try:
        parts = urlsplit(base_url)
        if parts.scheme not in {'http', 'https'} or parts.username is not None or parts.password is not None or parts.path not in ('', '/'):
            raise ValueError
        host, port = parts.hostname, parts.port
        if not host or (port is not None and not 1 <= port <= 65535):
            raise ValueError
        if host == 'localhost': host = '127.0.0.1'
        address = ipaddress.ip_address(host)
        allowed = address.is_loopback or any(address.version == network.version and address in network for network in (
            ipaddress.ip_network('10.0.0.0/8'), ipaddress.ip_network('172.16.0.0/12'),
            ipaddress.ip_network('192.168.0.0/16'), ipaddress.ip_network('fc00::/7')))
        if not allowed: raise ValueError
    except (ValueError, TypeError):
        raise ValueError('invalid_base_url') from None
    authority = f'[{address}]' if address.version == 6 else str(address)
    return f'{parts.scheme}://{authority}' + (f':{port}' if port is not None else '') + '/api/comments'


def validate_token(token: str) -> str:
    if not isinstance(token, str) or not token or len(token) > 4096 or any(not 33 <= ord(c) <= 126 for c in token):
        raise ValueError('invalid_token')
    return token


def encode_payload(payload: dict) -> bytes:
    if not isinstance(payload, dict) or set(payload) != FIELDS or any(not isinstance(v, str) for v in payload.values()):
        raise ValueError('invalid_payload')
    if any(not 1 <= len(payload[k]) <= 128 or payload[k] != payload[k].strip() for k in ('sessionid', 'live_id', 'comment_id')):
        raise ValueError('invalid_payload')
    if payload['source'] != 'tiktok' or not 1 <= len(payload['text']) <= 500 or not payload['text'].strip():
        raise ValueError('invalid_payload')
    try:
        stamp = datetime.fromisoformat(payload['created_at'].replace('Z', '+00:00'))
        if len(payload['created_at']) > 64 or stamp.tzinfo is None or stamp.utcoffset() is None: raise ValueError
        encoded = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
        if len(encoded) > 8192: raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError('invalid_payload') from None
    return encoded


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError('duplicate_key')
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError('invalid_constant')


def classify_response(status: int, media: str, raw: bytes, comment_id: str) -> SubmissionResult:
    unknown = SubmissionResult('unknown_delivery', 'invalid_response', status, stop_dispatch=True)
    if len(raw) > MAX_RESPONSE or media.split(';', 1)[0].strip().lower() != 'application/json': return unknown
    try:
        body = json.loads(raw.decode('utf-8'), object_pairs_hook=_object, parse_constant=_reject_constant)
        # Enforce bounded depth even when the interpreter recursion limit changes.
        pending = [(body, 0)]
        while pending:
            value, depth = pending.pop()
            if depth > 20: return unknown
            if isinstance(value, dict): pending.extend((v, depth+1) for v in value.values())
            elif isinstance(value, list): pending.extend((v, depth+1) for v in value)
            elif isinstance(value, float) and not math.isfinite(value): return unknown
        if not isinstance(body, dict) or type(body.get('code')) is not int or not isinstance(body.get('msg'), str): return unknown
        data = body.get('data')
        if status in (200, 202):
            if body['code'] != 0 or body['msg'] != 'ok' or not isinstance(data, dict): return unknown
            desired = data.get('status')
            if desired not in (('accepted',) if status == 202 else ('duplicate', 'grouped', 'filtered')): return unknown
            rid, record = data.get('request_id'), data.get('record_status')
            if not isinstance(rid, str) or not 1 <= len(rid) <= 128 or rid != rid.strip() or any(ord(c) < 32 for c in rid): return unknown
            if data.get('comment_id') != comment_id or not isinstance(record, str) or record not in LIFECYCLES or (status == 202 and record != 'waiting'): return unknown
            if desired in ('grouped', 'filtered') and record != desired: return unknown
            if record == 'grouped':
                leader = data.get('grouped_into')
                if (not isinstance(leader, str) or not 1 <= len(leader) <= 128 or leader == rid
                        or leader != leader.strip() or any(ord(c) < 32 for c in leader)):
                    return unknown
                return SubmissionResult(desired, 'ack', status, rid, record, grouped_into=leader)
            if record == 'filtered':
                if data.get('skip_reason') not in ('spam', 'off_topic'): return unknown
                return SubmissionResult(desired, data['skip_reason'], status, rid, record)
            return SubmissionResult(desired, 'ack', status, rid, record)
        if body['code'] != status or status not in {400,401,403,404,409,413,429,503}: return unknown
        if 'error' in body and not isinstance(body['error'], str): return unknown
        states = {400: {'invalid'}, 409: {'paused','busy','unsupported'}, 429: {'full'}, 503: {'unavailable'}}
        if data is not None:
            if not isinstance(data, dict) or data.get('status') not in states.get(status, set()): return unknown
            if 'error' in data and not isinstance(data['error'], str): return unknown
            if status == 429 and (body.keys() - {'code', 'msg', 'data', 'error'} or data.keys() - {'status', 'error'}):
                return unknown
        elif status in {409,429} or 'data' in body: return unknown
        return SubmissionResult('rejected', 'http_rejection', status, stop_dispatch=True)
    except (ValueError, UnicodeError, RecursionError, TypeError):
        return unknown


class PostTransport:
    """No redirect, proxy discovery, decompression, retry or response/body logging."""
    def __init__(self, base_url: str, token: str, *, deadline: float = 10):
        self._endpoint = validate_base_url(base_url)
        self._token = validate_token(token)
        if not isinstance(deadline, (int,float)) or not math.isfinite(deadline) or not 0 < deadline <= 10:
            raise ValueError('invalid_deadline')
        self.deadline = deadline

    @property
    def endpoint(self): return self._endpoint

    async def send_status(self, payload: dict) -> bool:
        """Best-effort heartbeat. Never deliver chat content through this route."""
        endpoint = self._endpoint.removesuffix('/comments') + '/collector-status'
        try:
            async with asyncio.timeout(1):
                async with httpx.AsyncClient(follow_redirects=False, trust_env=False) as client:
                    async with client.stream('POST', endpoint, json=payload,
                                             headers={'Authorization': 'Bearer ' + self._token}) as response:
                        return response.status_code == 204
        except (TimeoutError, httpx.HTTPError, OSError):
            return False

    async def submit_once(self, payload: dict) -> SubmissionResult:
        try: encoded = encode_payload(payload)
        except ValueError: return SubmissionResult('not_sent','invalid_payload',stop_dispatch=True)
        status = None
        try:
            # Covers connect, headers, every read, client close: trickles cannot
            # renew this absolute attempt budget. HTTPX default retries=0.
            async with asyncio.timeout(self.deadline):
                async with httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=self.deadline) as client:
                    async with client.stream('POST', self._endpoint, content=encoded, headers={
                        'Authorization': 'Bearer '+self._token, 'Content-Type': 'application/json', 'Accept-Encoding': 'identity',
                    }) as response:
                        status = response.status_code
                        raw = bytearray()
                        if response.headers.get('content-encoding', 'identity').lower() != 'identity':
                            return SubmissionResult('unknown_delivery','invalid_encoding',status,stop_dispatch=True)
                        if 'content-length' in response.headers and 'transfer-encoding' in response.headers:
                            return SubmissionResult('unknown_delivery','invalid_framing',status,stop_dispatch=True)
                        async for chunk in response.aiter_raw(chunk_size=4096):
                            raw.extend(chunk[:MAX_RESPONSE+1-len(raw)])
                            if len(raw) > MAX_RESPONSE:
                                return SubmissionResult('unknown_delivery','response_too_large',status,stop_dispatch=True)
                        result=classify_response(status,response.headers.get('content-type',''),bytes(raw),payload['comment_id'])
                        if any(value and self._token in value for value in (result.request_id, result.grouped_into)):
                            return SubmissionResult('unknown_delivery','invalid_response',status,stop_dispatch=True)
                        return result
        except (TimeoutError, httpx.HTTPError, OSError):
            return SubmissionResult('unknown_delivery','transport_incomplete',status,stop_dispatch=True)
        except asyncio.CancelledError:
            # Caller stop still writes the terminal uncertainty record.
            return SubmissionResult('unknown_delivery','attempt_cancelled',status,stop_dispatch=True)
