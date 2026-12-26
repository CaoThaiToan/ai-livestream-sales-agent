"""Own one TikTok collector per avatar. Connectivity comes from collector_status."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import signal
import sys
from uuid import uuid4

from collectors.dispatch_transport import validate_token
from collectors.tiktok import parse_target
from server.collector_status import _STOP_REASONS

_ROOT = Path(__file__).resolve().parents[1]
_PRIVATE = _ROOT / '.week9-private'
_PYTHON = _ROOT / '.venv-collector/bin/python'
_SCRIPT = _ROOT / 'scripts/run_tiktok_collector.py'
_TOKEN_ENV = 'WEEK9_COMMENT_TOKEN'
_CHECK_INTERVAL = 1
_GRACE = 5
_HISTORY = 32


def _normalize(target: str) -> str:
    if not isinstance(target, str) or len(target) > 4096 or not target.isprintable():
        raise ValueError('invalid_target')
    if target.startswith('https://www.tiktok.com/@'):
        target = target.partition('?')[0].partition('#')[0]
    try:
        return '@' + parse_target(target)
    except ValueError:
        raise ValueError('invalid_target') from None


@dataclass
class _Run:
    target: str
    minutes: int | None
    state: str = 'starting'
    reason: str | None = None
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    stopping: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task = field(init=False)

    def snapshot(self) -> dict:
        return dict(state=self.state, target=self.target, minutes=self.minutes, reason=self.reason)

    def request_stop(self, reason='operator_stop'):
        if not self.stopping.is_set():
            self.state, self.reason = 'stopping', reason
            self.stopping.set()


async def _read_exit(child: asyncio.subprocess.Process) -> tuple[int, str]:
    # Keep only a bounded tail of the CLI's final JSON. Never forward free text.
    tail = b''
    while chunk := await child.stdout.read(16384):
        tail = (tail + chunk)[-32768:]
    code = await child.wait()
    if tail.strip():
        with suppress(ValueError, RecursionError):
            report = json.loads(tail.strip().splitlines()[-1])
            reason = report.get('stop_reason') if isinstance(report, dict) else None
            if isinstance(reason, str) and reason in _STOP_REASONS:
                return code, reason
    return code, 'collector_error'


class StudioCollector:
    """All lifecycle transitions happen on the aiohttp event loop."""

    def __init__(self, port: int, token: str, alive: Callable[[str], bool]):
        self._port = port
        self._token = token
        self._alive = alive
        self._closed = False
        self._active: dict[str, _Run] = {}
        self._history: dict[str, dict] = {}

    def snapshot(self, sid: str) -> dict | None:
        if sid in self._active:
            return self._active[sid].snapshot()
        saved = self._history.get(sid)
        return saved.copy() if saved else None

    async def start(self, sid: str, target: str, minutes: int | None = None) -> dict:
        if not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}', sid):
            raise ValueError('invalid_sessionid')
        if minutes is not None and (type(minutes) is not int or not 1 <= minutes <= 60):
            raise ValueError('invalid_minutes')
        target = _normalize(target)
        try:
            validate_token(self._token)
        except ValueError:
            raise RuntimeError('collector_unavailable') from None
        if self._closed:
            raise RuntimeError('collector_unavailable')
        if not self._alive(sid):
            raise RuntimeError('session_not_found')
        if sid in self._active:
            raise RuntimeError('collector_busy')

        # Reserve the SID before yielding. The HTTP request can disappear while
        # the child is spawning, so a separate task owns it through wait().
        run = _Run(target, minutes)
        self._history.pop(sid, None)
        self._active[sid] = run
        run.task = asyncio.create_task(self._supervise(sid, run))
        try:
            await run.ready.wait()
        except asyncio.CancelledError:
            run.request_stop()
            raise
        if run.reason == 'collector_unavailable':
            raise RuntimeError('collector_unavailable')
        return run.snapshot()

    async def stop(self, sid: str) -> dict | None:
        run = self._active.get(sid)
        if run is None:
            return self.snapshot(sid)
        run.request_stop()
        await asyncio.shield(run.task)
        return run.snapshot()

    async def close(self) -> None:
        self._closed = True
        pending = list(self._active.values())
        for run in pending:
            run.request_stop()
        await asyncio.gather(*(asyncio.shield(run.task) for run in pending))

    async def _spawn(self, sid: str, run: _Run) -> asyncio.subprocess.Process:
        _PRIVATE.mkdir(mode=0o700, exist_ok=True)
        output = _PRIVATE / f'dispatch-studio-{uuid4().hex}'
        return await asyncio.create_subprocess_exec(
            str(_PYTHON), '-m', 'server.studio_collector', str(os.getpid()), str(_SCRIPT),
            '--target', run.target, '--base-url', f'http://127.0.0.1:{self._port}',
            '--session-id', sid, '--output-dir', str(output), '--token-env', _TOKEN_ENV,
            '--duration', 'unlimited' if run.minutes is None else str(run.minutes * 60), '--max-age', '30', '--future-tolerance', '5',
            '--connect-attempts', '2',
            cwd=_ROOT, env={_TOKEN_ENV: self._token, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
        )

    async def _supervise(self, sid: str, run: _Run):
        try:
            async with asyncio.timeout(10):
                child = await self._spawn(sid, run)
            if not run.stopping.is_set():
                run.state = 'running'
            run.ready.set()
            code, reason = await self._watch(sid, run, child)
            if run.stopping.is_set():
                run.state = 'stopped'
            else:
                run.state = 'stopped' if code == 0 else 'error'
                run.reason = reason
        except Exception:
            run.state = 'error'
            run.reason = 'collector_error' if run.ready.is_set() else 'collector_unavailable'
        finally:
            run.ready.set()
            del self._active[sid]
            self._history[sid] = run.snapshot()
            if len(self._history) > _HISTORY:
                del self._history[next(iter(self._history))]

    async def _watch(self, sid: str, run: _Run, child: asyncio.subprocess.Process) -> tuple[int, str]:
        exited = asyncio.create_task(_read_exit(child))
        stopping = asyncio.create_task(run.stopping.wait())
        loop = asyncio.get_running_loop()
        deadline = None if run.minutes is None else loop.time() + run.minutes * 60 + 10
        try:
            while not exited.done() and not run.stopping.is_set():
                if not self._alive(sid):
                    run.request_stop('session_not_found')
                elif deadline is not None and loop.time() >= deadline:
                    run.request_stop('duration')
                else:
                    await asyncio.wait((exited, stopping), timeout=_CHECK_INTERVAL,
                                       return_when=asyncio.FIRST_COMPLETED)
            if run.stopping.is_set():
                if child.returncode is None:
                    with suppress(ProcessLookupError):
                        child.send_signal(signal.SIGINT)
                    await asyncio.wait((exited,), timeout=_GRACE)
        finally:
            stopping.cancel()
            if child.returncode is None:
                with suppress(ProcessLookupError):
                    child.kill()
            await asyncio.gather(exited, stopping, child.wait(), return_exceptions=True)
        return exited.result()


if __name__ == '__main__':
    # Register parent death in a fresh interpreter, avoiding preexec_fn in a
    # threaded media server. exec preserves the PID and the Linux parent guard.
    if sys.platform == 'linux':
        import ctypes
        if ctypes.CDLL(None).prctl(1, signal.SIGTERM, 0, 0, 0) != 0 or os.getppid() != int(sys.argv[1]):
            raise SystemExit(2)
    os.execv(sys.executable, [sys.executable, *sys.argv[2:]])
