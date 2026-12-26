"""Prepare complete, colour-matched LTX movements for the Studio portrait."""

import argparse
from pathlib import Path

import av
import cv2
import numpy as np

from avatars.gestures import CLIPS, lock_face
from scripts.pack_ltx_gestures import ROOT, SOURCE, WEIGHT, X, Y

WORK = ROOT / ".week9-build/v2"
# Keyframes must start and finish with the same hands-at-waist reference.
TAKES = {
    "idle": "calmer", "greet": "wave", "price": "quote", "stock": "assure",
    "product": "point", "clarify": "question", "explain": "explain", "invite": "unfold",
}


def neck_offset(frame):
    """Find the center of the bare neck between the two hair edges."""
    gray = cv2.cvtColor(frame[325:334], cv2.COLOR_BGR2GRAY).mean(axis=0)
    edges = np.flatnonzero(gray < 95)
    gaps = np.diff(edges)
    centers = edges[:-1] + gaps / 2
    candidates = centers[(gaps >= 55) & (gaps <= 100) & (abs(centers - 280) < 65)]
    if len(candidates) == 1:
        return candidates[0] - 280
    return np.nan


def smooth(values, radius):
    # Interpolate brief occlusions, then smooth across time, not across the body.
    values = np.asarray(values, dtype=np.float32)
    times = np.arange(len(values))
    valid = np.isfinite(values)
    if valid.mean() < .65:
        raise ValueError("Review neck alignment for this take")
    line = np.interp(times, times[valid], values[valid])
    kernel = cv2.getGaussianKernel(2*radius + 1, 0).ravel()
    return np.convolve(np.pad(line, radius, mode="edge"), kernel, mode="valid")


def swatch(lab, region):
    patch = lab[region].reshape(-1, 3)
    return np.median(patch, axis=0)


SHOULDER = np.s_[388:411, 327:369]
GOWN = np.s_[527:572, 227:292]


def color_track(frames, reference):
    """Match skin and fabric independently, avoiding a grade change on each frame."""
    target = cv2.cvtColor(reference, cv2.COLOR_BGR2LAB)
    samples = []
    for frame in frames:
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        samples.append([swatch(lab, region) for region in (SHOULDER, GOWN)])
    changes = []
    for i, region in enumerate((SHOULDER, GOWN)):
        series = np.asarray(samples)[:, i]
        # Hands occasionally cover the colour references. Ignore those outliers.
        center = np.median(series, axis=0)
        bad = np.any(abs(series-center) > [14, 5, 5], axis=1)
        series[bad] = center
        delta = swatch(target, region) - np.stack([smooth(x, 8) for x in series.T], axis=1)
        changes.append(np.clip(delta, [-10, -6, -7], [10, 6, 7]))
    return zip(*changes)


def balance(body, skin, gown):
    # Soft chroma keys for the warm foreground. Leave the cool panels, the
    # red set, jewelry and dark hair alone. Preserve local shading and texture.
    lab = cv2.cvtColor(body, cv2.COLOR_BGR2LAB).astype(np.float32)
    light, a, b = cv2.split(lab)
    warm = (np.clip((a-128)/8, 0, 1) * np.clip((163-a)/12, 0, 1)
            * np.clip((light-45)/55, 0, 1) * np.clip((245-light)/38, 0, 1))
    fabric = np.clip((b-a+2)/6, 0, 1) * np.clip((Y-405)/52, 0, 1)
    weight = cv2.GaussianBlur(warm, (9, 9), 2)
    fabric = cv2.GaussianBlur(fabric, (15, 15), 3)
    for k in range(3):
        lab[:,:,k] += weight * (skin[k] + (gown[k]-skin[k])*fabric)
    # LTX can render the palms much cooler and lighter than the forearm.
    # Keep their detail while rolling those highlights back toward the wrist.
    palm = weight * np.clip((139-b)/5, 0, 1) * np.clip((light-143)/34, 0, 1)
    palm *= np.clip((155-a)/9, 0, 1)
    lab[:,:,0] -= palm * np.clip(lab[:,:,0]-168, 0, 32) * .72
    lab[:,:,1] += palm * np.clip(140-lab[:,:,1], 0, 7)
    lab[:,:,2] += palm * np.clip(136-lab[:,:,2], 0, 9)
    return cv2.cvtColor(np.rint(lab).clip(0,255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def aligned(take):
    path = WORK / (take + ".mp4")
    with av.open(str(path)) as video:
        frames = [cv2.resize(f.to_ndarray(format="bgr24"), (576,768), interpolation=cv2.INTER_CUBIC)
                  for f in video.decode(video=0)]
    shifts = smooth([neck_offset(frame) for frame in frames], 3)
    for i, shift in enumerate(shifts):
        frames[i] = cv2.remap(frames[i], X + np.float32(shift) * WEIGHT, Y, cv2.INTER_CUBIC)
    return frames


def publish(dest, action, take, poses, neutral):
    frames = aligned(take)
    if not 48 <= len(frames) <= 100:
        raise ValueError(f"Unexpected length for {take}")
    grade = color_track(frames, poses[0])
    mask = np.clip((357 - Y) / 25, 0, 1)
    if action == "greet":
        mask = np.minimum(mask, np.clip((X-156)/31, 0, 1))
    if action == "product":
        # The presenter's outer hand briefly passes above the shoulder.
        mask = np.minimum(mask, np.clip((427 - X) / 35, 0, 1))
        mask = np.maximum(mask, np.clip((222 - Y) / 48, 0, 1))
    mask = np.maximum(mask, np.clip((60-Y)/30, 0, 1))
    temp = dest / f".{action}.mp4"
    with av.open(str(temp), "w") as out:
        stream = out.add_stream("libx264", rate=25)
        stream.width, stream.height, stream.pix_fmt = 576, 768, "yuv420p"
        stream.options = {"crf":"12", "preset":"fast"}
        for i, (body, (skin,gown)) in enumerate(zip(frames, grade)):
            body = balance(body, skin, gown)
            # Eliminate colour and subpixel position jumps at adjacent cycles.
            alpha = min(i, len(frames)-1-i, 4) / 4
            if alpha < 1:
                body = cv2.addWeighted(body, alpha, neutral, 1-alpha, 0)
            locked = lock_face(poses[i], body, mask)
            out.mux(stream.encode(av.VideoFrame.from_ndarray(locked, format="bgr24")))
        out.mux(stream.encode())
    temp.replace(dest / f"{action}.mp4")
    print(action, take, len(frames), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CLIPS / "v2")
    parser.add_argument("actions", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(3)
    poses = [cv2.imread(str(SOURCE / f"{i:08d}.png")) for i in range(100)]
    rest = aligned(TAKES["idle"])[0]
    neutral = balance(rest, *next(color_track([rest], poses[0])))
    for action in args.actions or TAKES:
        publish(args.output, action, TAKES[action], poses, neutral)


if __name__ == "__main__":
    main()
