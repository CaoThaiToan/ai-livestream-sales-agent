"""Exercise each V7 exposure on both legs of playback against an independent V6 player."""
from types import SimpleNamespace
import cv2
import numpy as np

from avatars.gestures import CLIPS
from avatars.studio_hands import ACTIONS, HANDS, load_hands
from avatars.studio_motion import StudioPlayer, load_studio_pack
from scripts.audit_studio_motion import SOURCE


def audit():
    hands = load_hands(CLIPS / 'v7')
    head, portrait = load_studio_pack(CLIPS / 'v6')
    if set(hands) != set(ACTIONS) or len(head) != 12:
        raise ValueError("Incomplete Studio pack")
    count = 0
    for key in ACTIONS:
        clip = hands[key]
        label = next(k for k, choices in HANDS.items() if key in choices)
        original = StudioPlayer(head, portrait)
        player = StudioPlayer(head, portrait, hands={key: clip})
        mask = np.zeros((768, 576), np.float32)
        mask[clip.box] = clip.alpha
        solid = (clip.alpha == 1).astype(np.uint8)
        if mask[:379, 216:342].any():
            raise ValueError(f"{key} overlaps the face or necklace")
        previous = None
        changes = []
        last = len(clip.frames) - 1
        total = 2 * last + 7
        for index in range(total):
            # 25 fps. Include both neutral endpoints and the six-frame hold.
            live = cv2.imread(str(SOURCE / f"{count % 550:08d}.png"))
            msg = [SimpleNamespace(type=0, userdata={
                "_gesture": label, "_stock_confirmed": True,
                "_gesture_timing": (index * 2, total * 2)})]
            frame = player.render(live, msg)[0]
            baseline = original.render(live, msg)[0]
            if player.hands.pose != key or player.pose != original.pose:
                raise ValueError(f"Wrong playback selection at {key}/{index}")
            if np.any((cv2.absdiff(baseline, frame).max(axis=2) != 0) & (mask == 0)):
                raise ValueError(f"Changed protected region at {key}/{index}")
            position = min(index, last, total - index - 1)
            if not position:
                if frame is not live:
                    raise ValueError(f"Incorrect neutral frame at {key}/{index}")
            else:
                diff = cv2.absdiff(clip.frames[position], frame[clip.box])
                opaque = (clip.opacity(position) == 1).astype(np.uint8)
                if cv2.norm(diff, cv2.NORM_INF, opaque):
                    raise ValueError(f"Unexpected mixture or clipped pixels at {key}/{index}")
            gray = cv2.cvtColor(frame[clip.box], cv2.COLOR_BGR2GRAY)
            if previous is not None:
                changes.append(cv2.mean(cv2.absdiff(gray, previous), solid)[0])
            previous = gray
            count += 1
        print(f"{key:9} frames={total:2} max_luma_step={max(changes):.2f} at={1+np.argmax(changes)}")
    print(f"Verified {count} frames across {len(hands)} gestures before compression.")


if __name__ == "__main__":
    cv2.setNumThreads(2)
    audit()
