"""Compact talking-head clips with per-frame Wav2Lip crops in output pixels."""
import json
from pathlib import Path

import cv2

SAMPLES = Path(__file__).resolve().parents[1] / 'data' / 'studio_hosts'
SAMPLE_IDS = frozenset(('studio_ha', 'studio_nam'))


def load_sample(key):
    if key not in SAMPLE_IDS:
        raise ValueError('Unknown Studio sample')
    coords = json.loads((SAMPLES / f'{key}.json').read_text(encoding='utf8'))
    cap = cv2.VideoCapture(str(SAMPLES / f'{key}.mp4'))
    frames, faces = [], []
    try:
        if not 1 <= len(coords) <= 250 or cap.get(cv2.CAP_PROP_FPS) != 25:
            raise ValueError('Invalid presenter clip')
        for top, bottom, left, right in coords:
            ok, source = cap.read()
            if not ok or not (0 <= top < bottom <= 768 and 0 <= left < right <= 576):
                raise ValueError('Missing frame or invalid presenter crop')
            frame = cv2.resize(source, (576, 768), interpolation=cv2.INTER_CUBIC)
            frames.append(frame)
            faces.append(cv2.resize(frame[top:bottom, left:right], (256, 256)))
        if cap.read()[0]:
            raise ValueError('Missing presenter crops')
    finally:
        cap.release()
    return frames, faces, coords
