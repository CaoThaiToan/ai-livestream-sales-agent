"""Play one restored LTX arm movement alongside the independent V6 head track."""
from functools import lru_cache
import hashlib
import json

import cv2
import numpy as np

from avatars.gestures import _read_clip
from utils.logger import logger


HANDS = {
    "greet": ("wave", "hello"),
    "identity": ("heart", "gather", "sweep"),
    "catalog": ("offer", "waist", "rest"),
    "consult": ("gather", "waist", "sweep"),
    "compare": ("count", "offer", "gather"),
    "product": ("offer", "point", "sweep"),
    "price": ("point", "offer", "sweep"),
    "stock": ("thumb", "sweep", "rest"),
    "unconfirmed": ("release", "gather", "ease"),
    "order": ("point", "gather", "offer"),
    "shipping": ("rest", "ease", "sweep"),
    "warranty": ("ease", "gather", "release"),
    "thanks": ("heart", "gather", "sweep"),
    "apology": ("gather", "heart", "rest"),
    "clarify": ("release", "rest", "ease", "gather"),
}
ACTIONS = sorted({key for choices in HANDS.values() for key in choices})


def fabric_detail(frame):
    """Recover fine dress contrast without sharpening skin or the blue folder."""
    b, g, r = cv2.split(frame.astype(np.float32))
    gold = np.minimum((g - b - 9) / 10, (r - g - 8) / 12).clip(0, 1)
    gold[(r - g > 80) | (b < 52)] = 0
    gold = cv2.GaussianBlur(gold, (9, 9), 2)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    fine = gray - cv2.GaussianBlur(gray, (7, 7), 1.2)
    medium = gray - cv2.GaussianBlur(gray, (13, 13), 2.6)
    boost = (.75 * fine + .38 * medium).clip(-12, 12) * gold
    return np.rint(frame + boost[..., None]).clip(0, 255).astype(np.uint8)


@lru_cache(maxsize=1)
def neckline():
    """Maximum overlay opacity around the live hair, collarbones and necklace."""
    y, x = np.ogrid[:768, :576]
    # Leave room above the shoulder for the thumb passing in front of the hair.
    # Below it, follow the dress seam down from the gathered sleeve.
    bottom = np.interp(x, [0, 185, 198, 216, 342, 369, 387, 575],
                       [320, 320, 366, 379, 379, 370, 320, 320])
    # Allow the full shoulder lift below the live necklace. Protect a
    # further five rows before beginning the skin-to-bodice blend.
    bottom += np.interp(x, [198, 206, 369, 381], [0, 5, 5, 0])
    lower = (y - bottom) / 15
    upper = (339 - y) / 10
    mask = np.maximum(lower, upper)
    # Keep hands outside the hair fully opaque at every height.
    outside = np.maximum((198 - x) / 13, (x - 369) / 18)
    # The raised right palm clears the hair below the ear. Follow its
    # inner contour so the wrist tile cannot leave a cut across the hair.
    edge = np.interp(y, [245, 265, 285, 330, 352], [350, 383, 401, 401, 369])
    hair = np.maximum((x - edge) / 14, (369 - x) / 10)
    hair = np.maximum(hair, np.maximum((261 - y) / 16, (y - 330) / 22))
    return np.minimum(np.maximum(mask, outside), hair).clip(0, 1).astype(np.float32)


def arm_mask(name):
    """Feather at the inner edge of the arm, never across a palm or necklace."""
    y, x = np.ogrid[:768, :576]
    # The right side of the frame includes the *original* hand on the hip.
    # Keep the whole outline covered as the wrist moves off the dress.
    # Follow the diagonal neckline to the armpit. Keep the dress live
    # down to the first row the departing hand actually exposes.
    right = np.interp(y, [0, 330, 375, 448, 492, 558, 586, 637, 733, 768],
                      [380, 380, 365, 352, 366, 375, 354, 288, 288, 312])
    right = (x - right) / np.interp(y, [0, 550, 628], [12, 12, 27])
    left = np.interp(y, [0, 348, 435, 566, 678, 768], [190, 190, 173, 183, 194, 188])
    if name in ("wave", "release"):
        mask = right
    elif name in ("gather", "rest", "waist", "offer"):
        if name == "rest":
            left = np.interp(y, [0, 585, 680, 768], [187, 187, 218, 291])
        join = 0
        if name in ("gather", "offer"):
            # The shoulders turn slightly on these takes. Use one connected
            # bodice so the diagonal dress edge cannot appear twice.
            join = (y - 379) / 18
        elif name == "waist":
            join = (y - 565) / 56
        mask = np.maximum(np.maximum((left - x) / 14, right), join)
    elif name in ("sweep", "ease", "heart"):
        if name == "heart":
            left = np.interp(y, [0, 377, 455, 589, 644, 768], [181, 181, 426, 426, 310, 299])
        elif name == "sweep":
            left = np.interp(y, [0, 546, 613, 768], [183, 183, 320, 320])
        else:
            left = np.interp(y, [0, 585, 680, 768], [187, 187, 218, 306])
        mask = (left - x) / 13
    else:
        edge = {"thumb": 216, "hello": 210, "point": 173, "count": 209}[name]
        left = np.interp(y, [0, 348, 433, 565, 680, 768], [edge, edge, 215, 203, 190, 188])
        mask = (left - x) / np.interp(y, [0, 348, 426], [4, 4, 14])
    if name in ("ease", "heart", "sweep", "release", "gather", "rest", "waist", "offer"):
        mask = np.minimum(mask, (y - 346) / 22)
    else:
        mask = np.minimum(mask, (y - 85) / 14)
    limit = neckline()
    if name == "count":
        # The knuckles reach column 198 in this take. Keep the original
        # four-pixel falloff along their edge as they cross the sleeve.
        limit = np.maximum(limit, ((206 - x) / 6).clip(0, 1))
    return np.minimum(mask, limit).clip(0, 1).astype(np.float32)


class HandClip:
    def __init__(self, name, frames):
        mask = arm_mask(name)
        x, y, width, height = cv2.boundingRect((mask > 0).astype(np.uint8))
        self.box = np.s_[y:y+height, x:x+width]
        self.alpha = mask[self.box].copy()
        first_row = max(0, 361 - y)
        interior = cv2.erode((self.alpha[first_row:] > 0).astype(np.uint8),
                             np.ones((13, 13), np.uint8))

        def prepare(frame):
            # Work once on load. Limit the filter to the native garment pixels,
            # before applying the seam mask, never the face, wrist or video edges.
            pixels = frame[self.box].copy()
            enhanced = fabric_detail(pixels[first_row:])
            cv2.copyTo(enhanced, interior, pixels[first_row:])
            return pixels

        self.frames = tuple(prepare(frame) for frame in frames)

        # Ease in stationary fabric/background over the first 160 ms. Keep
        # moving edges fully opaque, with a margin around fingers and wrists.
        self.entry = {}
        start = self.frames[0]
        moving = np.zeros_like(self.alpha)
        for index, frame in enumerate(self.frames[1:5], start=1):
            residual = cv2.cvtColor(cv2.absdiff(frame, start), cv2.COLOR_BGR2GRAY)
            boundary = cv2.dilate(cv2.blur(residual, (9, 9)), np.ones((37, 37), np.uint8))
            motion = (cv2.blur(boundary, (15, 15)).astype(np.float32) - 8) / 10
            moving = np.maximum(moving, motion.clip(0, 1))
            self.entry[index] = self.alpha * np.maximum(moving, index / 5)

    def opacity(self, index):
        return self.entry.get(index, self.alpha)

    def render(self, source, offset, length):
        # 50 audio blocks/s. Follow the very same individual exposures back to
        # neutral. Do not interpolate fingers between two positions. Long replies
        # keep their subsequent head beats without repeating a hand signal.
        last = len(self.frames) - 1
        span = min(length - 2, last * 4 + 12)
        if not 0 < offset < span:
            return source
        index = min(last, round(min(offset, span - offset) * last / min(2 * last, span / 2)))
        return self.exposure(source, index)

    def exposure(self, source, index):
        if not index:
            return source
        result = source.copy()
        alpha = self.opacity(index)
        cv2.blendLinear(source[self.box], self.frames[index], 1 - alpha, alpha, dst=result[self.box])
        return result


@lru_cache(maxsize=1)
def load_hands(folder):
    clips = {}
    try:
        manifest = json.loads((folder / 'hands.json').read_text(encoding='utf8'))
        if not isinstance(manifest, dict):
            raise ValueError("Invalid V7 manifest")
    except (OSError, ValueError) as error:
        logger.warning("V7 arm movements unavailable (%s)", error)
        return clips
    for name in ACTIONS:
        path = folder / (name + ".mp4")
        try:
            with path.open("rb") as file:
                if hashlib.file_digest(file, "sha256").hexdigest() != manifest.get(name):
                    raise ValueError("Unexpected video digest")
            clips[name] = HandClip(name, _read_clip(path))
        except (ValueError, OSError, cv2.error) as error:
            logger.warning("Skipping invalid arm movement %s (%s)", name, error)
    logger.info("Studio V7 loaded %d restored arm movements", len(clips))
    return clips


class HandPlayer:
    def __init__(self, clips, folio=None):
        self.clips = clips
        self.folio = folio
        self.idle_tick = 0
        self.pose = self.turn = None
        self.offset = -1
        self.history = []

    def render(self, source, name, speech):
        offset, length = (speech or {}).get("_gesture_timing", (0, 1))
        threshold = 64 if self.folio and name == "greet" else 84
        if name not in HANDS or length < threshold or not self.clips:
            self.pose = self.turn = None
            if self.folio:
                self.idle_tick += 1
                return self.folio.idle(source, self.idle_tick)
            return source
        if name == "stock" and not speech.get("_stock_confirmed"):
            name = "unconfirmed"
        turn = (name, speech.get("_comment_request_id") or speech.get("_comment_id"))
        if turn != self.turn or offset < self.offset:
            choices = [key for key in HANDS[name] if key in self.clips]
            self.pose = min(choices, default=None, key=lambda k: self.history.index(k) if k in self.history else -1)
            if self.pose:
                if self.pose in self.history:
                    self.history.remove(self.pose)
                self.history.append(self.pose)
            self.turn = turn
        self.offset = offset
        if self.folio:
            return self.folio.render(source, name, self.pose, self.clips.get(self.pose),
                                     offset, length, self.idle_tick)
        if not self.pose:
            return source
        return self.clips[self.pose].render(source, offset, length)
