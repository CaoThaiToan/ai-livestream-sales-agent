"""Publish reviewed single-arm takes. Keep the untouched side of the portrait live."""

import argparse
from pathlib import Path

import av
import cv2
import numpy as np

from avatars.gestures import CLIPS, lock_arm
from scripts.pack_ltx_gestures import ROOT, SOURCE

WORK = ROOT / ".week9-build/v3"
# Clip name, last reviewed frame and active image area. The return follows
# the same reviewed frames. Never ask LTX to re-invent the lowering hand.
TAKES = {
    "greet": ("hiCleanB", 31, "wave"),
    "stock": ("okClean", 34, "side"),
    "price": ("pinch", 35, "side"),
    "product": ("single", 36, "side"),
    "clarify": ("below", 34, "collar"),
}


def load_take(name, last, reference, folder=WORK, *, max_lift=9):
    with av.open(str(folder / (name + ".mp4"))) as video:
        if video.streams.video[0].average_rate != 25:
            raise ValueError(f"Unexpected frame rate for {name}")
        frames = []
        for frame in video.decode(video=0):
            pixels = frame.to_ndarray(format="bgr24")
            frames.append(cv2.resize(pixels, (576, 768), interpolation=cv2.INTER_CUBIC))
            if len(frames) == last + 1:
                break
    if len(frames) != last + 1 or not 1 < last < 50:
        raise ValueError(f"Incomplete or invalid range for {name}")
    # A constant colour offset across the take preserves finger shadows.
    # Compare the shoulder across time to avoid sampling a single transient.
    patch = np.s_[387:411, 329:366]
    actual = np.median([frame[patch] for frame in frames], axis=(0, 1, 2))
    target = np.median(reference[patch], axis=(0, 1))
    # Compensate for the BGR -> YUV420 -> BGR round trip of this pack.
    delta = tuple(float(v) for v in (target - actual + [2, 1, 2]).clip(-7, max_lift))
    return [cv2.add(frame, delta) for frame in frames]


def publish(dest, action, source):
    if action == "idle":
        # Short preview only. At runtime the original, full-length source plays.
        frames = source[:17] + source[15::-1]
    else:
        name, last, region = TAKES[action]
        takes = load_take(name, last, source[0])
        frames = [source[0]]
        for i in range(1, last * 2):
            pos = min(i, last * 2 - i)
            frames.append(lock_arm(source[i], takes[pos], region))
        frames.append(source[0])
    temp = dest / f".{action}.mp4"
    with av.open(str(temp), "w") as out:
        stream = out.add_stream("libx264", rate=25)
        stream.width, stream.height, stream.pix_fmt = 576, 768, "yuv420p"
        stream.options = {"crf": "12", "preset": "fast"}
        for frame in frames:
            out.mux(stream.encode(av.VideoFrame.from_ndarray(frame, format="bgr24")))
        out.mux(stream.encode())
    temp.replace(dest / f"{action}.mp4")
    print(action, len(frames), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CLIPS / "v3")
    parser.add_argument("actions", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(3)
    poses = [cv2.imread(str(SOURCE / f"{i:08d}.png")) for i in range(100)]
    for action in args.actions or ("idle", *TAKES):
        publish(args.output, action, poses)


if __name__ == "__main__":
    main()
