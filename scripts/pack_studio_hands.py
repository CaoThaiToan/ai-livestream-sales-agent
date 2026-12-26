"""Publish the reviewed, restored V7 arm tracks without baking in the live mask."""
from pathlib import Path
import argparse
import hashlib
import json

import cv2
import numpy as np

from avatars.gestures import CLIPS, _read_clip
from avatars.studio_hands import ACTIONS, arm_mask
from scripts.restore_ltx_hands import SOURCE, WORK, write_video


def exposures(folder, name):
    if name == "rest":
        # The original V5 lap1 sleeve separates from the forearm. Reconstruct
        # the same low pose using the intact bent elbow and the hip release.
        left = _read_clip(folder / "ease.mp4")
        right = _read_clip(folder / "release.mp4")
        for i, frame in enumerate(right):
            side = left[min(i, len(left)-1)]
            yield np.concatenate((side[:, :291], frame[:, 291:]), axis=1)
    else:
        yield from _read_clip(folder / (name + ".mp4"))


def backdrop(frame, reference, name):
    # On wide movements LTX also moves the red rails of the set. Stabilize
    # only the background strips above the elbows. Keep foreground opaque.
    if name not in ("gather", "offer"):
        return frame
    y, x = np.ogrid[:768, :576]
    left = (np.interp(y, [0, 565, 735, 768], [58, 58, 37, 34]) - x) / 10
    right = np.minimum((x - 500) / 10, (463 - y) / 24)
    outside = np.maximum(left, right).clip(0, 1).astype(np.float32)
    b, g, r = cv2.split(frame)
    skin = ((r.astype(np.int16) - b > 14) & (g > 67) & (b > 48) &
            (r.astype(np.int16) - g < 85)).astype(np.uint8)
    skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((19, 19), np.uint8))
    foreground = cv2.GaussianBlur(cv2.dilate(skin.astype(np.float32), np.ones((3, 3), np.uint8)), (7, 7), 1)
    keep = outside * (1 - foreground)
    return cv2.blendLinear(reference, frame, keep, 1 - keep)


def publish(folder, output):
    output.mkdir(exist_ok=True, parents=True)
    manifest = {}
    reference = cv2.imread(str(SOURCE / "00000000.png"))
    for name in ACTIONS:
        path = output / (name + ".mp4")
        # Store no alternate head or unused body behind the matte. Only the
        # live renderer applies fractional opacity at the boundary, once.
        mask = arm_mask(name)
        unused = mask == 0
        core = (mask == 1).astype(np.uint8)

        def frames():
            delta = None
            for frame in exposures(folder, name):
                if delta is None:
                    # One correction for the entire take avoids brightness pumping.
                    difference = np.subtract(cv2.mean(reference, core), cv2.mean(frame, core))
                    delta = tuple(difference.round().clip(-9, 9).tolist())
                cv2.add(frame, delta, dst=frame)
                frame = backdrop(frame, reference, name)
                frame[unused] = 0
                yield frame
        write_video(path, frames())
        with path.open('rb') as file:
            manifest[name] = hashlib.file_digest(file, 'sha256').hexdigest()
        print(name, path.stat().st_size, flush=True)
    tmp = output / '.hands.json'
    tmp.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    tmp.replace(output / 'hands.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=WORK / 'restored')
    parser.add_argument('--output', type=Path, default=CLIPS / 'v7')
    args = parser.parse_args()
    cv2.setNumThreads(2)
    publish(args.input, args.output)
