"""Viettel WAV synthesis with the same request lifecycle as other TTS plugins."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import time
from io import BytesIO
from pathlib import Path

import aiohttp
import numpy as np
import resampy
import soundfile as sf

from registry import register
from utils.logger import logger
from utils.request_timing import log_timing
from .base_tts import BaseTTS, State


ENDPOINT = 'https://viettelai.vn/tts/speech_synthesis'
MAX_WAV_BYTES = 8 * 1024 * 1024
DOWNLOAD_SECONDS = 45


class ViettelTTSError(Exception):
    """A safe message that never includes the token or raw service response."""


class VoiceFailure(ViettelTTSError):
    def __init__(self, code):
        self.code = code
        super().__init__(f'Viettel TTS {code}')


class ViettelTTSCancelled(ViettelTTSError):
    """The owning speech request has been cancelled."""


def _validate(text, token, voice):
    if not isinstance(text, str) or not text.strip() or len(text) > 5000:
        raise ViettelTTSError('Viettel TTS requires 1 to 5000 characters of text')
    if not isinstance(token, str) or not token or any(ord(c) < 33 or ord(c) > 126 for c in token):
        raise ViettelTTSError('Set a valid VIETTEL_TTS_TOKEN before starting Viettel TTS')
    if not isinstance(voice, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)+', voice) or len(voice) > 64:
        raise ViettelTTSError('Invalid Viettel voice code; use hn-leyen for Le Yen')


def decode_wav(data: bytes) -> tuple[np.ndarray, int]:
    """Validate a complete, non-silent WAV and return mono samples at its own rate."""
    if not isinstance(data, bytes) or len(data) < 44 or len(data) > MAX_WAV_BYTES:
        raise ViettelTTSError('Viettel TTS returned empty or oversized audio')
    if data[:4] != b'RIFF' or data[8:12] != b'WAVE':
        raise ViettelTTSError('Viettel TTS returned a non-WAV response')
    riff_end = int.from_bytes(data[4:8], 'little') + 8
    if riff_end > len(data) or riff_end < 44:
        raise ViettelTTSError('Viettel TTS returned incomplete WAV audio')
    offset = 12
    has_audio = False
    while offset + 8 <= riff_end:
        size = int.from_bytes(data[offset+4:offset+8], 'little')
        if offset + 8 + size > riff_end:
            raise ViettelTTSError('Viettel TTS returned incomplete WAV audio')
        if data[offset:offset+4] == b'data' and size > 0:
            has_audio = True
        offset += 8 + size + size % 2
    if not has_audio:
        raise ViettelTTSError('Viettel TTS returned empty audio')
    try:
        with sf.SoundFile(BytesIO(data)) as audio:
            rate = audio.samplerate
            if not 8000 <= rate <= 96000 or audio.channels not in (1, 2) or not 0 < audio.frames <= rate * 120:
                raise ViettelTTSError('Viettel TTS returned unsupported audio dimensions')
            samples = audio.read(dtype='float32', always_2d=True)
            if len(samples) != audio.frames:
                raise ViettelTTSError('Viettel TTS returned incomplete WAV audio')
    except (RuntimeError, ValueError):
        raise ViettelTTSError('Viettel TTS audio could not be decoded') from None
    mono = samples.mean(axis=1)
    if not np.isfinite(samples).all() or not np.any(np.abs(mono) > 1e-6):
        raise ViettelTTSError('Viettel TTS returned silent or invalid audio')
    return np.clip(mono, -1.0, 1.0).astype(np.float32), rate


async def _download(payload: bytes, check_cancelled, seconds) -> bytes:
    timeout = aiohttp.ClientTimeout(total=DOWNLOAD_SECONDS if seconds is None else seconds, connect=10, sock_read=10)
    async with aiohttp.ClientSession(timeout=timeout, trust_env=False, auto_decompress=False) as session:
        # allow_redirects=False also protects credentials from a 307/308 replay.
        async with session.post(ENDPOINT, data=payload, headers={
            'Content-Type': 'application/json', 'Accept': 'audio/wav, application/octet-stream',
            'Accept-Encoding': 'identity',
        }, allow_redirects=False) as response:
            if response.status != 200:
                # Only emit fixed categories, never the response body or token.
                code = f'HTTP {response.status}'
                try:
                    detail = (await response.content.read(2048)).decode('utf8', 'ignore').lower()
                    if any(term in detail for term in ('insufficient balance', 'hết hạn mức',
                                                       'không đủ số dư', 'quota exceeded', 'hết số dư')):
                        code += ' quota'
                    elif any(term in detail for term in ('invalid token', 'token không hợp lệ',
                                                         'token hết hạn', 'expired token')):
                        code += ' token'
                except (OSError, aiohttp.ClientError, TimeoutError):
                    pass
                raise VoiceFailure(code)
            declared = response.headers.get('Content-Length')
            try:
                length = int(declared) if declared is not None else None
            except (TypeError, ValueError):
                raise ViettelTTSError('Viettel TTS returned invalid audio length') from None
            if length is not None and not 0 < length <= MAX_WAV_BYTES:
                raise ViettelTTSError('Viettel TTS returned empty or oversized audio')
            output = bytearray()
            while True:
                check_cancelled()
                block = await response.content.read(min(65536, MAX_WAV_BYTES + 1 - len(output)))
                check_cancelled()
                if not block:
                    break
                output.extend(block)
                if len(output) > MAX_WAV_BYTES:
                    raise ViettelTTSError('Viettel TTS returned oversized audio')
            if length is not None and len(output) != length:
                raise ViettelTTSError('Viettel TTS returned incomplete audio')
            return bytes(output)


def synthesize_wav(text: str, token: str, voice: str = 'hn-leyen', *, speed=1.0,
                   is_cancelled=None, timeout=None) -> bytes:
    """Make exactly one bounded HTTPS request. No redirect or automatic retry."""
    _validate(text, token, voice)
    if type(speed) not in (float, int) or speed not in (.8, .9, 1., 1.1, 1.2):
        raise ViettelTTSError('Invalid Viettel speed')

    def check_cancelled():
        if is_cancelled is not None and is_cancelled():
            raise ViettelTTSCancelled('Viettel TTS request cancelled')

    check_cancelled()
    payload = json.dumps({
        'text': text, 'token': token, 'voice': voice, 'speed': speed,
        'tts_return_option': 2, 'without_filter': False,
    }, ensure_ascii=False).encode('utf-8')
    try:
        data = asyncio.run(_download(payload, check_cancelled, timeout))
    except (TimeoutError, aiohttp.ClientError, OSError):
        raise ViettelTTSError('Viettel TTS connection failed or timed out') from None
    check_cancelled()
    decode_wav(data)
    return data


EDGE_MALE = {'hn-namkhanh', 'hue-baoquoc', 'hcm-minhquan'}


async def _edge_audio(text, male, speed, cancelled):
    import edge_tts
    name = 'vi-VN-NamMinhNeural' if male else 'vi-VN-HoaiMyNeural'
    rate = f'{round((speed - 1) * 100):+d}%'
    output = bytearray()
    async for part in edge_tts.Communicate(text, name, rate=rate).stream():
        if cancelled():
            raise ViettelTTSCancelled()
        if part['type'] == 'audio':
            output.extend(part['data'])
            if len(output) > MAX_WAV_BYTES:
                raise ValueError
    return bytes(output)


def edge_wav(text, male, speed, cancelled):
    async def download():
        return await asyncio.wait_for(_edge_audio(text, male, speed, cancelled), 7)
    return _pcm_wav(asyncio.run(download()))


def local_wav(text, voice, speed):
    executable = shutil.which('espeak-ng') or str(Path.home() / '.local/share/kol-studio/bin/espeak-ng')
    region = {'hcm': 'vi-VN-x-south', 'hue': 'vi-VN-x-central'}.get(voice.split('-')[0], 'vi')
    variant = '+m3' if voice in EDGE_MALE else '+f3'
    result = subprocess.run([executable, '--stdin', '--stdout', '-v', region + variant,
                             '-s', str(round(160 * speed))], input=text.encode('utf8'),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5, check=True)
    return _pcm_wav(result.stdout)


def _pcm_wav(data):
    samples, rate = sf.read(BytesIO(data), dtype='float32')
    buf = BytesIO()
    sf.write(buf, samples, rate, format='WAV', subtype='PCM_16')
    wav = buf.getvalue()
    decode_wav(wav)
    return wav


def studio_voice(text, token, voice, *, speed, fallback, cancelled=None, notify=None):
    """Choose once per utterance, before any frames reach the avatar."""
    options = {'speed': speed}
    if cancelled is not None:
        options['is_cancelled'] = cancelled
    else:
        def cancelled():
            return False
    if cancelled():
        raise ViettelTTSCancelled()
    if fallback:
        options['timeout'] = 8
    try:
        return synthesize_wav(text, token, voice, **options)
    except ViettelTTSCancelled:
        raise
    except ViettelTTSError as error:
        if cancelled():
            raise ViettelTTSCancelled() from None
        code = error.code if isinstance(error, VoiceFailure) else 'unavailable'
        logger.warning('Studio Viettel TTS %s, Edge fallback=%s', code, fallback)
        if notify:
            notify(code, 'edge' if fallback else '')
        if not fallback or not isinstance(text, str) or not 1 <= len(text.strip()) <= 5000:
            raise
    try:
        return edge_wav(text, voice in EDGE_MALE, speed, cancelled)
    except ViettelTTSCancelled:
        raise
    except Exception as error:
        if cancelled():
            raise ViettelTTSCancelled() from None
        logger.warning('Edge TTS failed (%s), using local speech', type(error).__name__)
    if notify:
        notify(code, 'local')
    try:
        return local_wav(text, voice, speed)
    except Exception:
        raise ViettelTTSError('Local speech unavailable') from None


@register('tts', 'vietteltts')
class ViettelTTS(BaseTTS):
    def __init__(self, opt, parent):
        super().__init__(opt, parent)
        self.voice = getattr(opt, 'REF_FILE', '') or 'hn-leyen'
        self.token = os.environ.get('VIETTEL_TTS_TOKEN', '').strip()
        _validate('Initialization', self.token, self.voice)

    def txt_to_audio(self, msg: tuple[str, dict]):
        text, metadata = msg
        cancel_event = metadata.get('_cancel_event')

        def is_cancelled():
            return self.state != State.RUNNING or (cancel_event is not None and cancel_event.is_set())

        try:
            if is_cancelled():
                return
            voice = metadata.get('tts', {}).get('ref_file', self.voice)
            log_timing(metadata, 'tts_start')
            started = time.perf_counter()
            speed = getattr(self.opt, 'voice_speed', 1.0)
            if hasattr(self.opt, 'edge_fallback'):
                data = studio_voice(text, self.token, voice, speed=speed, fallback=self.opt.edge_fallback,
                                    cancelled=is_cancelled, notify=metadata.get('_on_voice_issue'))
            else:
                data = synthesize_wav(text, self.token, voice, speed=speed, is_cancelled=is_cancelled)
            if is_cancelled():
                return
            log_timing(metadata, 'tts_done', time.perf_counter() - started)
            samples, rate = decode_wav(data)
            if rate != self.sample_rate:
                samples = resampy.resample(samples, rate, self.sample_rate).astype(np.float32)
            if is_cancelled():
                return
            log_timing(metadata, 'audio_ready')
            metadata = self.gesture_metadata(metadata, samples)
            for offset in range(0, len(samples), self.chunk):
                if is_cancelled():
                    return
                event = self.chunk_metadata(metadata, offset, len(samples))
                last = offset + self.chunk >= len(samples)
                if last:
                    event.update(status='end', text=text)
                    if offset == 0:
                        event['audio_start'] = True
                elif offset == 0:
                    event.update(status='start', text=text)
                frame = samples[offset:offset+self.chunk]
                if len(frame) < self.chunk:
                    frame = np.pad(frame, (0, self.chunk-len(frame)))
                self.parent.put_audio_frame(frame, event)
                if offset == 0:
                    log_timing(metadata, 'first_audio_enqueued')
        except ViettelTTSCancelled:
            return
        except Exception as error:
            if is_cancelled():
                return
            # Never log raw exceptions, HTTP responses or request bodies.
            reason = str(error) if isinstance(error, ViettelTTSError) else 'Viettel TTS audio processing failed'
            logger.error('%s', reason)
            log_timing(metadata, 'tts_error')
            callback = metadata.get('_on_speech_error')
            if not callable(callback):
                callback = metadata.get('_on_manual_speech_error')
            if callable(callback):
                try:
                    callback(reason)
                except Exception:
                    logger.error('Viettel TTS speech error callback failed')
