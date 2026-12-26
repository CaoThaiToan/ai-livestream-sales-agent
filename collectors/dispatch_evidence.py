"""Private append-only evidence with bounded segments and terminal reservations.

Padding each JSON line to a fixed slot intentionally trades capacity for a
simple auditable reservation invariant across segment boundaries. Never rotate,
truncate, repair partial tails, or reuse an old directory.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
from uuid import uuid4


class EvidenceFailure(Exception):
    pass


class EvidenceLedger:
    def __init__(self, directory: Path, *, max_files=5, max_bytes=10*1024*1024, row_limit=16384, compact=False):
        if (type(max_files) is not int or type(max_bytes) is not int or type(row_limit) is not int
                or not 1 <= max_files <= 5 or not 1 <= row_limit <= max_bytes <= 10*1024*1024):
            raise ValueError('invalid_evidence_limits')
        self.run_id=uuid4().hex
        self._sequence=0
        self.directory=Path(directory)
        self.directory.mkdir(mode=0o700)
        os.chmod(self.directory,0o700)
        self.max_files, self.max_bytes, self.row_limit=max_files,max_bytes,row_limit
        self.compact = compact
        # Reserve bytes at the maximum row size. Compact mode may leave
        # up to one row unused per completed segment. Budget that upfront.
        if compact:
            self._capacity = max_files * max_bytes - (max_files - 1) * (row_limit - 1)
        else:
            self._capacity = max_files * (max_bytes // row_limit) * row_limit
        self._used=0; self._reserved={}; self._next_reservation=0
        self._fd=None; self._index=0; self._file_bytes=0; self.failed=False

    def reserve(self, size: int) -> int:
        if self.failed: raise EvidenceFailure('storage_error')
        reserved_bytes = math.ceil(size/self.row_limit) * self.row_limit
        if reserved_bytes < 1 or self._used+sum(self._reserved.values())+reserved_bytes > self._capacity:
            raise EvidenceFailure('evidence_cap')
        self._next_reservation+=1
        self._reserved[self._next_reservation]=reserved_bytes
        return self._next_reservation

    def release(self, reservation: int):
        self._reserved.pop(reservation,None)

    def append(self, record: dict, *, reservation: int | None = None):
        if self.failed: raise EvidenceFailure('storage_error')
        self._sequence+=1
        record={'capture_id':None,'canonical':None,'attempt_id':None,
                'timestamp':datetime.now(timezone.utc).isoformat(),'phase':None,
                'outcome':None,'reason_code':None,'http_status':None,'request_id':None,
                **record,'schema_version':1,'run_id':self.run_id,'sequence':self._sequence}
        try:
            encoded=json.dumps(record,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
        except (ValueError, UnicodeError, TypeError): raise EvidenceFailure('invalid_evidence') from None
        if len(encoded)+1 > self.row_limit: raise EvidenceFailure('evidence_row_too_large')
        if not self.compact:
            encoded = encoded.ljust(self.row_limit-1)
        encoded += b'\n'
        if reservation is not None:
            if self._reserved.get(reservation,0) < self.row_limit: raise EvidenceFailure('invalid_reservation')
        elif self._used + sum(self._reserved.values()) + len(encoded) > self._capacity:
            raise EvidenceFailure('evidence_cap')
        try:
            if self._fd is None or self._file_bytes + len(encoded) > self.max_bytes:
                if self._fd is not None: os.close(self._fd); self._fd=None
                if self._index >= self.max_files: raise EvidenceFailure('evidence_cap')
                self._index+=1
                self._fd=os.open(self.directory/f'evidence-{self._index:03d}.jsonl',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_APPEND,0o600)
                self._file_bytes=0
                # Persist exclusive segment creation before relying on intents.
                directory_fd=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
                try: os.fsync(directory_fd)
                finally: os.close(directory_fd)
            if os.write(self._fd,encoded) != len(encoded): raise OSError('short_write')
            os.fsync(self._fd)
        except OSError:
            self.failed=True
            raise EvidenceFailure('storage_error') from None
        self._used += len(encoded)
        self._file_bytes += len(encoded)
        if reservation is not None:
            self._reserved[reservation] -= self.row_limit
            if not self._reserved[reservation]: del self._reserved[reservation]

    def close(self):
        if self._fd is not None:
            os.close(self._fd); self._fd=None
