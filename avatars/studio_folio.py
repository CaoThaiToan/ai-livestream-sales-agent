"""Synchronized presenter stance, book pickup and two one-handed greetings."""
from functools import lru_cache
import hashlib
import json
import math

import cv2
import numpy as np

from avatars.gestures import _read_clip
from avatars.studio_hands import neckline
from utils.logger import logger


# The V7 arm is fully raised at exposure 26. V8 adds two wrist swings there.
LIFT = 26
WRISTS = {"wave": np.s_[90:312, 361:560], "hello": np.s_[155:364, 32:214]}
TORSO = np.s_[342:, :]


@lru_cache(maxsize=1)
def _collar_light():
    # The original light falls off abruptly along both clavicles. Follow the
    # measured ridge, with a wider fill over the upper chest below the pearls.
    y, x = np.ogrid[342:421, 189:405]
    ridge = np.interp(x, [189, 218, 255, 300, 336, 372, 405],
                      [366, 370, 374, 376, 373, 369, 365])
    shadow = np.exp(-.5 * ((y - ridge) / 4.2)**2)
    sides = np.interp(x, [189, 207, 235, 258, 300, 323, 362, 405],
                      [0, 1, .9, 0, 0, .85, 1, 0])
    chest = np.exp(-.5 * ((x - 281) / 47)**2 - .5 * ((y - 385) / 14)**2)
    neck = np.exp(-.5 * ((x - 280) / 38)**2) * np.interp(y, [342, 357, 370], [0, 1, 0])
    # Preserve a broad, shallow clavicle shadow and the contact shadow of
    # the necklace. The previous flat fill erased both in the frontal pose.
    relief = np.exp(-.5 * ((y - ridge - 2) / 6.3)**2) * sides
    pendant = np.exp(-.5 * ((x - 278) / 37)**2 - .5 * ((y - 378) / 5)**2)
    return tuple(a.astype(np.float32) for a in (sides * shadow, chest, neck, relief, pendant))


def balance_collar(frame):
    """Match the light on exposed skin, retaining the live necklace and fabric."""
    area = np.s_[342:421, 189:405]
    b, g, r = cv2.split(frame[area].astype(np.float32))
    skin = np.minimum.reduce(((r - g - 10) / 12, (g - 47) / 30,
                              (17 - (g - b)) / 7, (210 - r) / 15, (175 - b) / 16)).clip(0, 1)
    shadow, chest, neck, relief, pendant = _collar_light()
    fill = shadow * ((154 - g) * .8).clip(0, 52) + chest * 7 - neck * 5
    fill -= relief * 5 + pendant * 6
    # Keep the correction pointwise so the sleeve never bleeds into the live neck.
    light = fill * skin
    out = frame.copy()
    out[area] = cv2.add(frame[area], cv2.merge([light] * 3), dtype=cv2.CV_8U)
    return out


@lru_cache(maxsize=1)
def _shoulder_projection():
    # Lift the shoulder girdle and necklace together. Anchor the base of
    # the jaw, the tall set rails, the hands outside the neckline and bust.
    y, x = np.indices((148, 576), np.float32)
    def ramp(t):
        t = t.clip(0, 1)
        return t*t*(3-2*t)
    lift = 5 * ramp(y/18) * ramp((147-y)/99)
    lift *= ramp((x-46)/94) * ramp((517-x)/88)
    return cv2.convertMaps(x, y+lift, cv2.CV_16SC2)


class Folio:
    """Read-only frames shared across sessions. Timing lives in HandPlayer."""

    def __init__(self, frames, wrists, grip, ready, *, aligned=False):
        self.aligned = aligned
        self.frames = frames
        self.wrists = wrists
        self.grip = grip
        self.ready = ready
        # Above the aligned shoulders, fade the cropped take in below the
        # diagonal studio rails. The original sleeve starts at row 355.
        y, x = np.ogrid[342:768, :576]
        top = np.interp(x, [0, 88, 137, 365, 435, 575], [367, 358, 342, 342, 352, 367])
        fade = ((y - top) / 12).clip(0, 1).astype(np.float32)
        self.alpha = np.minimum(neckline()[TORSO], fade)
        self.inverse = 1 - self.alpha

    def _frame(self, source, index):
        if index == 0:
            return source
        out = source.copy()
        cv2.blendLinear(source[TORSO], self.frames[index], self.inverse, self.alpha,
                        dst=out[TORSO])
        return out

    def _rest(self, tick):
        # Use the quiet end of the same recording to keep breathing at rest.
        extent = len(self.frames) - 1 - self.ready
        return self.ready + round(extent * .5 * (1 - math.cos(tick * math.pi / 31)))

    def finish(self, frame):
        out = balance_collar(frame)
        if self.aligned:
            # Only the fully composited frame is resampled. This keeps the
            # sleeve and the hand crossing it in the same coordinate system.
            band = out[342:490]
            band[:] = cv2.remap(band, *_shoulder_projection(), cv2.INTER_CUBIC,
                                borderMode=cv2.BORDER_REPLICATE)
        return out

    def idle(self, source, tick):
        return self.finish(self._frame(source, self._rest(tick)))

    def render(self, source, name, pose, clip, offset, length, tick):
        frame = self._compose(source, name, pose, clip, offset, length, tick)
        return self.finish(frame)

    def _compose(self, source, name, pose, clip, offset, length, tick):
        start = self._rest(tick)
        if clip is None or offset <= 0 or offset >= length - 2:
            return self._frame(source, start)

        # A consultation keeps the folder in both hands. Vary the height and
        # cadence with the hand choice. Use the same grip when asking for details.
        if name in ("consult", "clarify", "unconfirmed"):
            span = min(length - 2, 152)
            depth, pace = {"gather": (1., 1.), "waist": (.75, .78),
                           "sweep": (.9, .63), "ease": (.66, .86),
                           "rest": (.8, 1.)}.get(pose, (1., .8))
            phase = min(1., offset / (span * pace))
            position = start - round((start - self.grip) * depth * math.sin(phase * math.pi)**2)
            return self._frame(source, position)

        # Use audio time, not wall clock. Keep the centre of the wave long
        # enough for two swings even on a short answer.
        wave = self.wrists.get(pose)
        reach = LIFT if wave else len(clip.frames) - 1
        hold = len(wave) - 1 if wave else 5
        pickup = 16
        span = min((length - 2) / 2, (pickup + reach) * 2 + hold)
        distance = min(offset / 2, span - offset / 2)
        if distance <= 0:
            return self._frame(source, start)
        centre = min(hold, span * .46)
        leg = (span - centre) / 2
        travel = distance / leg * (pickup + reach)
        if travel < pickup:
            # Keep more exposures where the book crosses the bottom edge.
            # It barely moves in the last part of the recording.
            progress = 1 - travel / pickup
            index = np.interp(progress, (0, .75, 1), (0, self.grip - 3, start))
            return self._frame(source, round(index))
        if travel < pickup + reach or not wave:
            return clip.exposure(source, min(reach, round(travel - pickup)))
        out = clip.exposure(source, LIFT)
        i = round((offset / 2 - leg) * hold / centre)
        # The left wrist tile extends into the hair. Retain the current
        # live neck even while the wrist animation holds the arm at LIFT.
        box = WRISTS[pose]
        alpha = neckline()[box]
        cv2.blendLinear(out[box], wave[i], 1 - alpha, alpha, dst=out[box])
        return out


@lru_cache(maxsize=1)
def load_folio(folder):
    try:
        manifest = json.loads((folder / 'folio.json').read_text(encoding='utf8'))

        def read(name, box):
            path = folder / (name + '.mp4')
            with path.open('rb') as file:
                if hashlib.file_digest(file, 'sha256').hexdigest() != manifest[name]:
                    raise ValueError(f"Unexpected video digest for {name}")
            return tuple(frame[box].copy() for frame in _read_clip(path))

        frames = read('folder', TORSO)
        wrists = {key: read(key, box) for key, box in WRISTS.items()}
        grip, ready = manifest['grip'], manifest['ready']
        if not (type(grip) is int and type(ready) is int and 3 < grip < ready < len(frames)):
            raise ValueError('Bad folder timing')
        if any(len(clip) != 33 for clip in wrists.values()):
            raise ValueError('Incomplete wrist motion')
        return Folio(frames, wrists, grip, ready)
    except (ValueError, KeyError, TypeError, OSError, cv2.error) as error:
        logger.warning("V10 presenter videos unavailable (%s), keeping V7", error)
        return None
