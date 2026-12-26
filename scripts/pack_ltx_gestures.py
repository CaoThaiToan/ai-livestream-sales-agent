"""Publish the selected motion ranges as face-locked Wav2Lip gesture clips."""

from pathlib import Path

import av
import cv2
import numpy as np

from avatars.gestures import AVATAR, CLIPS, lock_face

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / ".week9-build/studio-poses"
SOURCE = ROOT / "data/avatars" / AVATAR / "full_imgs"
# Candidate, first frame and last frame (inclusive). Keep only the outward
# movement. The player times the return using the actual audio duration.
TAKES = {
    "idle": ("product-7-54-wait-42-70-listen-42", 0, 65),
    "price": ("pair-price-42", 0, 40),
    "stock": ("pair-stock-42", 0, 40),
    "product": ("pair-describe-42", 0, 40),
    "greet": ("pair-greet-42", 0, 40),
    "clarify": ("pair-listen-42", 0, 40),
}


# Align the pearl necklace to the source neck. In these shots the dark
# hair on both sides gives two reliable edges just below the chin.
Y, X = np.indices((768, 576), dtype=np.float32)
WEIGHT = np.clip((222 - np.abs(X - 280)) / 130, 0, 1) * np.clip((635 - Y) / 245, 0, 1)
WEIGHT = WEIGHT**2 * (3 - 2 * WEIGHT) * np.clip((Y - 205) / 105, 0, 1)


def align_neck(body):
    line = cv2.cvtColor(body[325:334], cv2.COLOR_BGR2GRAY).mean(axis=0)
    left = np.flatnonzero(line[160:310] < 95)
    right = np.flatnonzero(line[310:445] < 95)
    if not len(left) or not len(right):
        raise ValueError("Missing neck landmarks")
    x1, x2 = 160 + left[-1], 310 + right[0]
    if not 55 <= x2 - x1 <= 95:
        raise ValueError(f"Review neck landmarks {x1}, {x2}")
    shift = float((x1 + x2) / 2 - 280)
    return cv2.remap(body, X + shift * WEIGHT, Y, cv2.INTER_CUBIC)


def publish(action, candidate, first, last):
    temp = CLIPS / f".{action}.mp4"
    mask = np.clip((357 - Y) / 25, 0, 1)
    if action == "greet":
        mask = np.minimum(mask, np.clip((X - 162) / 26, 0, 1))
        mask = np.maximum(mask, np.clip((72 - Y) / 35, 0, 1))

    with av.open(str(CANDIDATES / f"{candidate}.mp4")) as video, av.open(str(temp), "w") as output:
        stream = output.add_stream("libx264", rate=25)
        stream.width, stream.height, stream.pix_fmt = 576, 768, "yuv420p"
        stream.options = {"crf": "12", "preset": "fast"}
        count = 0
        for i, frame in enumerate(video.decode(video=0)):
            if i < first:
                continue
            if i > last:
                break
            source = cv2.imread(str(SOURCE / f"{count:08d}.png"))
            body = cv2.resize(frame.to_ndarray(format="bgr24"), (576, 768), interpolation=cv2.INTER_CUBIC)
            locked = lock_face(source, align_neck(body), mask)
            output.mux(stream.encode(av.VideoFrame.from_ndarray(locked, format="bgr24")))
            count += 1
        output.mux(stream.encode())
        if count != last - first + 1:
            raise ValueError(f"Incomplete motion for {action}")
    temp.replace(CLIPS / f"{action}.mp4")
    print(action, count)


if __name__ == "__main__":
    CLIPS.mkdir(parents=True, exist_ok=True)
    for action, take in TAKES.items():
        publish(action, *take)
