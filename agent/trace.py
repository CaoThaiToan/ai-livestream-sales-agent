"""Private bounded retrieval JSONL; failure is observable without breaking speech.

This sink is local evidence storage, never a public event/API payload. Two log
files at most are retained (10 MiB each by default), plus a private lock file.
"""
import fcntl
import json
import logging
import os
from pathlib import Path
import stat
import threading

logger = logging.getLogger(__name__)
_LOCK = threading.Lock()
MAX_BYTES = 10 * 1024 * 1024


def _private_fd(path, flags):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError('Unsafe trace file')
        os.fchmod(fd, 0o600)
        return fd
    except Exception:
        os.close(fd)
        raise


def write_trace(trace, directory=None, *, max_bytes=MAX_BYTES):
    """Return durable write success. Never log private payloads or exceptions."""
    acquired = False
    try:
        payload = (json.dumps(trace, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode('utf-8')
        if max_bytes <= 0 or len(payload) > max_bytes:
            raise ValueError('Trace exceeds local storage bound')
        directory = Path(directory or os.getenv('AGENT_TRACE_DIR') or
                         Path(__file__).resolve().parents[1] / '.week9-build/private-traces')
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) & 0o077):
            raise ValueError('Trace directory must be private and owned')
        acquired = _LOCK.acquire(timeout=0.25)
        if not acquired:
            raise BlockingIOError('Trace sink busy')
        lock_fd = _private_fd(directory / '.lock', os.O_WRONLY | os.O_CREAT)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            path = directory / 'retrieval.jsonl'
            fd = _private_fd(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
            try:
                if os.fstat(fd).st_size + len(payload) > max_bytes:
                    os.close(fd)
                    fd = None
                    os.replace(path, directory / 'retrieval.jsonl.1')
                    fd = _private_fd(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
                # Local regular file, serialized across threads and processes.
                with os.fdopen(fd, 'ab', closefd=False) as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
            finally:
                if fd is not None:
                    os.close(fd)
        finally:
            os.close(lock_fd)
        return True
    except Exception:
        logger.warning('Private retrieval trace persistence failed; evidence unavailable')
        return False
    finally:
        if acquired:
            _LOCK.release()


def retain_acceptance_receipt(trace):
    """Opt-in exclusive private receipt of an already finished ordinary write.

    AGENT_ACCEPTANCE_RECEIPT_DIR is local operator configuration, never a request
    field. These files do not rotate: a full directory refuses new receipts with
    an honest failure. Each payload attests the *prior* trace write only; it makes
    no assertion about the future persistence of its own bytes. A false return
    means acceptance evidence retention failed, even if bytes survived an fsync
    failure. Speech callbacks and lifecycle must continue independently.
    """
    directory = os.getenv('AGENT_ACCEPTANCE_RECEIPT_DIR')
    if not directory:
        return False
    acquired = False
    try:
        import hashlib
        request_id = trace['request_id']
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 128:
            raise ValueError('Invalid receipt identity')
        payload = (json.dumps({'receipt_kind': 'prior_trace_write_receipt', 'trace': trace},
                              ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode()
        if len(payload) > MAX_BYTES:
            raise ValueError('Receipt exceeds bound')
        directory = Path(directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError('Unsafe receipt directory')
        acquired = _LOCK.acquire(timeout=0.25)
        if not acquired:
            raise BlockingIOError('Receipt sink busy')
        lock = _private_fd(directory / '.receipt-lock', os.O_WRONLY | os.O_CREAT)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Explicit capacity failure preserves all earlier evidence, never FIFO eviction.
            if sum(1 for _ in directory.iterdir()) >= 10002:
                raise ValueError('Receipt capacity exhausted')
            name = hashlib.sha256(request_id.encode()).hexdigest() + '.json'
            fd = _private_fd(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
            with os.fdopen(fd, 'wb') as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        finally:
            os.close(lock)
        return True
    except Exception:
        logger.warning('Private acceptance receipt retention failed; acceptance evidence unavailable')
        return False
    finally:
        if acquired:
            _LOCK.release()
