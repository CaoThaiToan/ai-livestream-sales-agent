"""Optional V11 video layers for the original gold-dress presenter."""
from functools import lru_cache
import hashlib
import json

import cv2
import numpy as np

from avatars.gestures import _read_clip
from avatars.studio_folio import Folio, TORSO
from avatars.studio_hands import HandClip
from utils.logger import logger


@lru_cache(maxsize=1)
def load_detail(folder):
    try:
        hashes = json.loads((folder / 'detail.json').read_text())
        for name in ('folder.mp4', 'thumb.mp4', 'body.npz'):
            with (folder / name).open('rb') as file:
                if hashlib.file_digest(file, 'sha256').hexdigest() != hashes[name]:
                    raise ValueError(name)
        with np.load(folder / 'body.npz', allow_pickle=False) as data:
            light, hip, alpha = data['light'], data['hip'], data['alpha'].astype(np.float32)
        if (light.shape != (52, 90) or hip.shape != (192, 224, 3) or alpha.shape != hip.shape[:2]
                or light.dtype != np.int8 or hip.dtype != np.uint8 or not ((alpha >= 0) & (alpha <= 1)).all()):
            raise ValueError('invalid body layers')
        torso = tuple(frame[TORSO].copy() for frame in _read_clip(folder / 'folder.mp4'))
        thumb = _read_clip(folder / 'thumb.mp4')
        if len(torso) != 73 or len(thumb) != 33:
            raise ValueError('invalid exposure count')
        return torso, HandClip('thumb', thumb), cv2.merge([light.astype(np.float32)]*3), hip, alpha
    except (OSError, ValueError, TypeError, KeyError, cv2.error) as error:
        logger.warning('V11 detail unavailable, retaining V10 (%s)', error)
        return None


def prepare_source(frame, detail):
    """Calibrate a freshly decoded frame once, before head tracking or lip sync."""
    _, _, light, hip, alpha = detail
    neck = frame[314:366, 234:324]
    skin = (neck.min(axis=2) < 166) & (neck[:, :, 1] > 85)
    cv2.add(neck, light, dst=neck, mask=skin.astype(np.uint8), dtype=cv2.CV_8U)
    hand = frame[576:, 280:504]
    cv2.blendLinear(hand, hip, 1-alpha, alpha, dst=hand)
    return frame


def upgrade(folder, hands, folio):
    detail = load_detail(folder)
    if not detail or not folio or 'thumb' not in hands:
        return hands, folio
    torso, thumb = detail[:2]
    return dict(hands, thumb=thumb), Folio(torso, folio.wrists, folio.grip, folio.ready, aligned=True)
