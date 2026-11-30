"""Server-owned timing context carried through one speech request."""

import time
import uuid

from utils.logger import logger


def new_timing() -> dict:
    return {'request_id': uuid.uuid4().hex, 'started_at': time.perf_counter()}


def log_timing(metadata: dict, stage: str, duration: float | None = None):
    timing = metadata.get('_timing')
    if not timing:
        return
    elapsed = time.perf_counter() - timing['started_at']
    if duration is None:
        logger.info('latency request_id=%s stage=%s elapsed=%.3fs',
                    timing['request_id'], stage, elapsed)
    else:
        logger.info('latency request_id=%s stage=%s elapsed=%.3fs duration=%.3fs',
                    timing['request_id'], stage, elapsed, duration)
