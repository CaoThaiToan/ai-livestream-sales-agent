"""Offline LTX body clips for the gold-dress Week 9 Wav2Lip avatar."""

from bisect import bisect_right
from functools import lru_cache
import os
from pathlib import Path
import re

import cv2
import numpy as np

from utils.logger import logger
from agent.conversation import greeting_only, words as _normalize

AVATAR = "wav2lip256_avatar1"
CLIPS = Path(__file__).resolve().parents[1] / "data/gestures" / AVATAR
ACTIONS = ("idle", "greet", "product", "price", "stock", "clarify")


def confirms_stock(answer):
    """Reserve a positive hand signal for explicit in-stock replies."""
    words = _normalize(answer).replace("khong day", "wireless")
    if "?" in answer or re.search(
        r"\b(?:het|chua|khong|tam ngung|kiem tra|con 0|0 (?:cai|chiec|san pham))\b", words
    ):
        return False
    return bool(re.search(
        r"\b(?:co san|san hang|con (?:hang|san|lai|\d+|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi))\b",
        words,
    ))


def _intent(text):
    words = _normalize(text)
    if re.search(
        r"\b(?:ton kho|het hang|co san|san hang|con (?:hang|san|bao nhieu (?:cai|chiec)|"
        r"\d+ (?:cai|chiec|san pham)|(?:\w+ ){0,6}(?:khong|ko|k|hk|khum)))\b",
        words,
    ):
        return "stock"
    if re.search(r"\b(?:bao nhieu|bn) (?:dpi|hz|khz|mah|gb|cm|mm|thang|nam|gio|ngay)\b", words):
        return "product"
    if re.search(
        r"\b(?:(?<!danh )gia(?! do\b)|bao nhieu(?! (?:thang|nam|gio|ngay|cai|chiec)\b)|"
        r"bao tien|may tien|bn|\d+ *(?:k|d|dong|ngan|nghin|trieu|vnd))\b",
        words,
    ):
        return "price"
    if re.search(r"\b(?:gioi thieu|tu van|tinh nang|thong so|danh gia|so sanh|gia do)\b", words):
        return "product"
    if re.search(r"\b(?:chao|hello|hi)\b", words):
        return "greet"


def select_gesture(question, answer, status="ok"):
    # A greeting without a SKU also invites a follow-up from the retriever.
    if status == "need_clarification" and greeting_only(question):
        return "greet"
    # An order acknowledgement and an apology can both end with a follow-up.
    # Use the words actually spoken, keeping explicit sales answers on topic.
    intent = _intent(question)
    opening = _normalize(answer[:125])
    opening = re.sub(r"^(?:da |vang )?(?:(?:ben )?(?:shop|em|minh) )?", "", opening)
    if status in ("ok", "need_clarification"):
        if opening.startswith("cam on ") and (
            not intent or re.search(r"\b(?:ung ho|da mua|dat hang|tin tuong)\b", opening)
        ):
            return "thanks"
        if opening.startswith(("rat tiec ", "xin loi ", "thanh that xin loi ")):
            if status == "need_clarification" or intent != "stock":
                return "apology"
    if status in ("need_clarification", "no_data", "error"):
        return "clarify"
    return intent or _intent(answer) or "product"


@lru_cache(maxsize=64)
def _mouth_weights(h, w):
    # Normalised coordinates are specific to the Week 9 portrait crops.
    y, x = np.ogrid[:h, :w]
    radius = ((x / w - .493) / .35) ** 2 + ((y / h - .727) / .175) ** 2
    return np.clip((1 - radius) / .46, 0, 1).astype(np.float32)


def blend_mouth(source, prediction):
    """Match the cheek tones, keeping the original eyes and jaw outline."""
    h, w = source.shape[:2]
    diff = source.astype(np.int16) - prediction
    cheeks = diff[round(.49*h):round(.60*h)]
    samples = np.concatenate([cheeks[:, round(x*w):round((x+.13)*w)] for x in (.17, .70)])
    bias = np.median(samples, axis=(0,1)).clip(-12,12)
    corrected = cv2.add(prediction, tuple(bias))
    weight = _mouth_weights(h, w)
    return cv2.blendLinear(corrected, source, weight, 1 - weight)


def face_mask():
    # All source face boxes are within x=216..330, y=154..319. Preserve
    # hair, neck and blinking as well. Leave room for the waving hand.
    y, x = np.ogrid[:768, :576]
    sides = np.minimum((x - 155) / 32, (411 - x) / 32)
    head = np.minimum(sides, (355 - y) / 34)
    return np.clip(head, 0, 1).astype(np.float32)


def lock_face(source, body, mask):
    frame = cv2.blendLinear(source, body, mask, 1 - mask)
    # Avoid even rounding differences inside the Wav2Lip crop.
    frame[:321, 187:380] = source[:321, 187:380]
    return frame


@lru_cache(maxsize=3)
def _arm_mask(region):
    """Feather only the seam with the live portrait. Never mix moments in time."""
    y, x = np.ogrid[:768, :576]
    if region == "wave":
        # The waving arm starts at the hip on the viewer's right.
        edge = np.interp(y, [0, 327, 375, 475, 610], [380, 380, 323, 282, 225])
        width = np.interp(y, [0, 330, 420], [7, 7, 52])
        weight = (x - edge) / width
    else:
        # The other arm stays clear of the hand on the hip. A reflective
        # gesture can reach the collarbone, just below the locked chin.
        if region == "collar":
            edge = np.interp(y, [0, 320, 325, 373, 542, 615],
                             [182, 182, 371, 397, 397, 276])
        else:
            edge = np.interp(y, [0, 330, 414, 615], [182, 182, 258, 262])
        width = np.interp(y, [0, 340, 404], [7, 7, 42])
        weight = (edge - x) / width
        if region == "collar":
            weight = np.minimum(weight, np.maximum((182 - x) / 7, (y - 320) / 9))
    weight = np.minimum(weight, (y - 32) / 28)
    return np.clip(weight, 0, 1).astype(np.float32)


def lock_arm(source, body, region="side"):
    mask = _arm_mask(region)
    return lock_face(source, body, 1 - mask)


def _read_clip(path):
    video = cv2.VideoCapture(str(path))
    frames = []
    try:
        count = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        if not 2 <= count <= 100 or video.get(cv2.CAP_PROP_FPS) != 25:
            raise ValueError("expected 2..100 frames at 25 fps")
        for _ in range(count):
            ok, frame = video.read()
            if not ok or frame.shape != (768, 576, 3):
                raise ValueError("incomplete or wrong resolution")
            frames.append(frame)
    finally:
        video.release()
    return tuple(frames)


@lru_cache(maxsize=1)
def _load_clips(folder):
    clips = {}
    for name in (*ACTIONS, "explain", "invite"):
        path = folder / (name + ".mp4")
        if not path.is_file():
            continue
        try:
            clips[name] = _read_clip(path)
        except (ValueError, cv2.error) as error:
            logger.warning("Skipping gesture %s: %s", name, error)
    logger.info("Wav2Lip gesture clips: %s", sorted(clips))
    return clips


def load_gestures(avatar_id, source, coords):
    if avatar_id != AVATAR or source.shape != (768, 576, 3):
        return None
    if any(y2 > 321 or x1 < 187 or x2 > 380 for y1, y2, x1, x2 in coords):
        logger.warning("Gesture pack does not match avatar face coordinates")
        return None
    if os.getenv("KOL_STUDIO") == "1" or any((CLIPS / v).is_dir() for v in ("v10", "v9", "v8", "v7", "v6", "v5", "v4")):
        # Never let an absent/damaged pack put the old hand videos back on air.
        from avatars.studio_motion import StudioPlayer, load_studio_pack
        from avatars.studio_hands import load_hands
        from avatars.studio_folio import load_folio
        clips, portrait = load_studio_pack(CLIPS / "v6")
        hands = load_hands(CLIPS / "v7") if portrait else {}
        folio = load_folio(CLIPS / 'v10') if hands else None
        if folio and (CLIPS / 'v11').is_dir():
            from avatars.studio_detail import upgrade
            hands, folio = upgrade(CLIPS / 'v11', hands, folio)
        return StudioPlayer(clips, portrait, hands=hands, folio=folio)
    if not CLIPS.is_dir():
        return None
    # Never mix an older two-arm pose into a single-arm sequence. A missing
    # action stays on the live source portrait, including its real hands.
    solo = CLIPS / "v3"
    if solo.is_dir():
        clips = _load_clips(solo)
        if not clips:
            logger.warning("Single-arm pack unavailable, keeping the source portrait")
            return None
        return GesturePlayer(clips, closed=True, single_arm=True)
    # The original pack contains outward movements only. V2 has complete
    # LTX gestures with a generated return to the same neutral pose.
    cycles = CLIPS / "v2"
    if cycles.is_dir():
        clips = _load_clips(cycles)
        if all(action in clips for action in ACTIONS):
            return GesturePlayer(clips, closed=True)
        logger.warning("Incomplete gesture cycles, using original pack")
    clips = _load_clips(CLIPS)
    return GesturePlayer(clips) if clips else None


def _bounce(last, step):
    return last - abs(last - step % (2 * last))


class GesturePlayer:
    """State is per session. Audio owns the action, never the incoming chat."""

    def __init__(self, clips, *, closed=False, single_arm=False):
        self.clips = {key: frames for key, frames in clips.items() if key in ACTIONS}
        self.single_arm = single_arm
        if single_arm:
            # Use the two reviewed emphasis movements on later phrases.
            accents = ("price", "product")
            self.social = {"thanks": clips.get("clarify"), "apology": clips.get("clarify")}
        else:
            accents = ("explain", "invite")
            self.social = {
                "thanks": clips.get("explain", clips.get("stock")),
                "apology": clips.get("stock"),
            }
        self.accents = tuple(clips[key] for key in accents if key in clips)
        self.closed = closed
        self.mask = face_mask()
        self.rest = None
        self.idle_step = 0

    @staticmethod
    def _segment(speech):
        # Timing units are 20 ms audio blocks. The final video frame can
        # start either one or two blocks before the end of the utterance.
        offset, total = speech.get("_gesture_timing", (0, 1))
        breaks = speech.get("_gesture_breaks")
        if breaks is None:
            parts = max(1, round(total / 170))
            breaks = tuple(round(i * total / parts) for i in range(parts + 1))
        i = bisect_right(breaks, offset) - 1
        return i, offset - breaks[i], breaks[i+1] - breaks[i]

    def _motion(self, clip, speech, source):
        segment, offset, length = self._segment(speech)
        # A single lead gesture, then conversational beats. Leave the
        # semantic label and cancellation token with the original answer.
        if segment and self.accents:
            # A thank-you may already start with the first conversational clip.
            start = int(clip is self.accents[0])
            clip = self.accents[(start + segment - 1) % len(self.accents)]
        last = len(clip) - 1
        if not self.closed:
            distance = min(offset, length - 1 - offset) // 2
            speed = min(2, max(1, last / max(1, (length - 1) // 4)))
            return clip[_bounce(last, round(distance * speed))]
        if length < 24:
            # A sub-half-second interjection cannot fit a full arm raise.
            return source if self.single_arm else clip[0]
        position = min(1, offset / (length - 2)) * last
        if self.single_arm:
            # Adjacent frames may be many finger widths apart. Preserve the
            # shutter of one actual frame instead of overlaying swept fingers.
            index = round(position)
            if index in (0, last):
                return source
            if clip is self.clips.get("greet"):
                region = "wave"
            elif clip is self.clips.get("clarify"):
                region = "collar"
            else:
                region = "side"
            return lock_arm(source, clip[index], region)
        index = int(position)
        alpha = position - index
        if alpha < .02 or index == last:
            return clip[index]
        return cv2.addWeighted(clip[index], 1 - alpha, clip[index + 1], alpha, 0)

    def render(self, source, audio_frames):
        speech = None
        for chunk in audio_frames:
            if chunk.type != 0:
                continue
            speech = chunk.userdata
            cancel = speech.get("_cancel_event")
            if cancel is None or not cancel.is_set():
                break
        else:
            if speech is not None:
                # Let the paced WebRTC consumer drop the matching video as well.
                return source, None, speech
        name = speech.get("_gesture") if speech is not None else "idle"
        if self.single_arm and name == "idle":
            return source, name, speech
        clip = self.clips.get(name, self.social.get(name))
        if self.single_arm and name == "stock" and not speech.get("_stock_confirmed"):
            clip = self.clips.get("clarify")
        if clip is None:
            return source, None, speech
        last = len(clip) - 1
        if speech is None:
            index = self.idle_step % last if self.closed else _bounce(last, self.idle_step)
            self.idle_step += 1
            self.rest = body = clip[index]
        else:
            self.idle_step = 0
            body = self._motion(clip, speech, source)
            if self.single_arm:
                return body, name, speech
            offset, _ = speech.get("_gesture_timing", (0, 1))
            if self.rest is not None and offset < 8:
                alpha = (offset + 2) / 10
                body = cv2.addWeighted(self.rest, 1 - alpha, body, alpha, 0)
            else:
                self.rest = None
        return lock_face(source, body, self.mask), name, speech
