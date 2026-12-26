"""A session-local repertoire. Choose on audio playback, never on chat arrival."""
from functools import lru_cache
import json
import re

import numpy as np

from agent.conversation import introduction, words
from avatars.gestures import GesturePlayer, select_gesture
from avatars.studio_hands import HandPlayer
from avatars.studio_portrait import GRID, LIMITS, Portrait
from utils.logger import logger

# Names point to measured rotations, never to generated video frames.
GROUPS = {
    "greet": ("greeting", "incline", "invite"),
    "identity": ("present", "invite", "greeting"),
    "catalog": ("explain", "present", "scan"),
    "consult": ("listen", "invite", "incline"),
    "compare": ("compare", "scan", "explain"),
    "product": ("present", "explain", "invite"),
    "price": ("chin_lift", "check", "present"),
    "stock": ("acknowledge", "chin_lift", "greeting"),
    "unconfirmed": ("check", "listen", "incline"),
    "order": ("invite", "check", "present"),
    "shipping": ("scan", "explain", "check"),
    "warranty": ("check", "listen", "explain"),
    "thanks": ("bow", "acknowledge", "greeting"),
    "apology": ("bow", "listen", "incline"),
    "clarify": ("incline", "listen", "invite"),
}
ACTIONS = tuple(sorted({pose for group in GROUPS.values() for pose in group}))


def studio_label(question, answer, status="ok"):
    primary = select_gesture(question, answer, status)
    if status == "error" or primary in ("apology", "thanks"):
        return primary
    intro = introduction(question)
    if intro:
        return intro
    q = words(question)
    if re.search(r"\b(?:so sanh|khac nhau|khac gi|so voi|vs)\b", q):
        return "compare"
    if re.search(r"\b(?:ship|freeship|van chuyen|giao hang|phi giao|hoa toc)\b", q):
        return "shipping"
    if re.search(r"\b(?:bao hanh|doi tra|doi hang)\b", q):
        return "warranty"
    if re.search(r"\b(?:dat hang|dat mua|muon mua|chot|gio hang|cach mua|thanh toan)\b", q):
        return "order"
    if re.search(r"\b(?:tu van|goi y|nen mua|nen chon|phu hop|dung cho|de xuat|chon giup|can tim)\b", q):
        return "consult"
    return primary


def validate_pack(data):
    depth = np.asarray(data["depth"], np.float32)
    if depth.shape != GRID or not np.isfinite(depth).all() or np.abs(depth).max() > 80:
        raise ValueError("Invalid portrait depth")
    clips = {}
    for name in ACTIONS:
        angles = np.asarray(data["rotations"][name], np.float32)
        if (angles.shape != (65, 3) or not np.isfinite(angles).all()
                or np.any(angles[[0, -1]]) or (np.abs(angles) > LIMITS).any()
                or np.linalg.norm(np.diff(angles, axis=0), axis=1).max() > 1.2):
            raise ValueError(f"Invalid head movement {name}")
        angles.setflags(write=False)
        clips[name] = angles
    return clips, Portrait(depth)


@lru_cache(maxsize=1)
def load_studio_pack(folder):
    try:
        pack = validate_pack(json.loads((folder / "head.json").read_text(encoding="utf8")))
    except (KeyError, OSError, TypeError, ValueError, OverflowError) as exc:
        logger.warning("No valid V6 motion data, using live portrait (%s)", exc)
        return {}, None
    logger.info("Studio V6 loaded %d head movements", len(pack[0]))
    return pack


class StudioPlayer:
    select = staticmethod(studio_label)

    def __init__(self, clips, portrait=None, *, hands=None, folio=None):
        self.hands = HandPlayer(hands or {}, folio)
        self.portrait = portrait
        self.clips = clips
        self.closed = True
        self.pose = None
        self._segment = None
        self._offset = -1
        self._history = []
        self._last_lead = {}

    def _choose(self, label, lead):
        choices = GROUPS.get(label, GROUPS["clarify"])
        available = [key for key in choices if key in self.clips]
        if not available or self.portrait is None:
            return None
        # Least recently seen wins. Preserve the order of preference for ties.
        # The opening must vary even when a long answer has several beats.
        if lead and len(available) > 1 and self._last_lead.get(label) in available:
            available.remove(self._last_lead[label])
        pose = min(available, key=lambda key: self._history.index(key) if key in self._history else -1)
        if lead:
            self._last_lead[label] = pose
        if pose in self._history:
            self._history.remove(pose)
        self._history.append(pose)
        return pose

    def render(self, source, audio_frames):
        frame, name, speech = self._render_head(source, audio_frames)
        return self.hands.render(frame, name, speech), name, speech

    def _render_head(self, source, audio_frames):
        speech = None
        for chunk in audio_frames:
            if chunk.type != 0:
                continue
            speech = chunk.userdata
            cancel = speech.get("_cancel_event")
            if cancel is None or not cancel.is_set():
                break
        else:
            self._segment = self.pose = None
            return source, "idle" if speech is None else None, speech
        name = speech.get("_gesture")
        if not name or name == "idle":
            self.pose = self._segment = None
            return source, name, speech
        offset, length = speech.get("_gesture_timing", (0, 1))
        segment = 0
        # Align additional beats to pauses in extended answers. For short
        # interjections leave the live portrait alone instead of rushing a turn.
        if length > 450:
            segment, offset, length = GesturePlayer._segment(speech)
        if length < 84:
            self._segment = self.pose = None
            return source, name, speech
        label = "unconfirmed" if name == "stock" and not speech.get("_stock_confirmed") else name
        current = (label, segment, speech.get("_comment_request_id") or speech.get("_comment_id"))
        if self._segment != current or offset < self._offset:
            self.pose = self._choose(label, lead=segment == 0)
            self._segment = current
            logger.debug("Studio gesture label=%s segment=%d pose=%s", label, segment, self.pose)
        self._offset = offset
        if self.pose is None:
            return source, name, speech
        angles = self.clips[self.pose]
        # 50 audio blocks/s, 25 frames/s. The curve begins and ends at rest.
        span = min(length - 2, (len(angles) - 1) * 2)
        if not 0 < offset < span:
            return source, name, speech
        pos = (len(angles) - 1) * offset / span
        i = int(pos)
        pose = angles[i] + (angles[i+1] - angles[i]) * (pos - i)
        return self.portrait.render(source, pose), name, speech
