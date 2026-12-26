"""Verify the complete local portrait cycle against every installed head movement."""
from pathlib import Path

import cv2
import numpy as np

from avatars.gestures import AVATAR, CLIPS, load_gestures
from avatars.studio_motion import ACTIONS, StudioPlayer
from avatars.studio_portrait import ROI

SOURCE = CLIPS.parents[1] / "avatars" / AVATAR / "full_imgs"


def detail(frame):
    # Eye and brow edges are present even when the presenter is silent.
    tile = cv2.cvtColor(frame[181:250, 221:333], cv2.COLOR_BGR2GRAY)
    return np.mean(cv2.magnitude(cv2.Sobel(tile, cv2.CV_32F, 1, 0),
                                 cv2.Sobel(tile, cv2.CV_32F, 0, 1)))


def audit(folder: Path = SOURCE):
    files = sorted(folder.glob("*.png"))
    if len(files) != 550:
        raise ValueError(f"Expected 550 source frames, found {len(files)}")
    player = load_gestures(AVATAR, cv2.imread(str(files[0])), [])
    if not isinstance(player, StudioPlayer) or set(player.clips) != set(ACTIONS):
        raise ValueError("Install a complete V6 pack before running this check")
    scores = {name: [] for name in ACTIONS}
    for index, filename in enumerate(files):
        source = cv2.imread(str(filename))
        if source is None or source.shape != (768, 576, 3):
            raise ValueError(f"Invalid source frame {filename}")
        original = source.copy()
        baseline = detail(original)
        for name, track in player.clips.items():
            step = index % len(track)
            frame = player.portrait.render(source, track[step])
            diff = cv2.absdiff(original, frame)
            if diff[ROI].any() and step in (0, len(track)-1):
                raise ValueError(f"{name}: unexpected cut at frame {index}")
            diff[ROI] = 0
            if diff.any() or not np.array_equal(original, source):
                raise ValueError(f"{name}: changed outside head or altered source at frame {index}")
            scores[name].append(detail(frame) / baseline)
    for name, ratios in scores.items():
        print(f"{name:14s} frames={len(ratios)} changed_body_pixels=0 "
              f"min_eye_detail={min(ratios):.3f} mean={np.mean(ratios):.3f} "
              f"lowest_frame={np.argmin(ratios)}")
    print("Verified", sum(map(len, scores.values())), "renders against source before video encoding.")


if __name__ == "__main__":
    cv2.setNumThreads(2)
    audit()
