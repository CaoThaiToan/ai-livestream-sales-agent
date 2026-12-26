"""Extract head motion from local LTX takes. Never publish generated RGB frames."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import griddata
from scipy.ndimage import gaussian_filter, gaussian_filter1d

from avatars.gestures import CLIPS
from avatars.studio_motion import ACTIONS, validate_pack
from avatars.studio_portrait import LIMITS, mesh_grid
from scripts.pack_ltx_gestures import ROOT, SOURCE

# Actual motion in the inspected frames can differ from the prompt. Use only
# the marked portion, avoiding missed landmarks at the end of the deep bow.
# Values are (take, first, last, pitch/yaw/roll attenuation).
TAKES = {
    "bow": ("inquire", 8, 54, (.34, .5, .5)),
    "acknowledge": ("double_nod", 6, 56, (.48, .35, .36)),
    "greeting": ("welcome_nod", 0, 61, (.84, .6, .55)),
    "incline": ("nod", 0, 50, (.36, .34, .38)),
    "listen": ("listen", 0, 56, (.4, .4, .38)),
    "scan": ("read", 0, 63, (.25, .16, .13)),
    "check": ("check", 0, 56, (.42, .12, .2)),
    "explain": ("explain", 0, 62, (.5, .19, .22)),
    "compare": ("compare", 0, 58, (.34, .38, .31)),
    "chin_lift": ("bow", 0, 45, (.4, .48, .36)),
    "present": ("present", 0, 58, (.35, .45, .28)),
    "invite": ("invite", 0, 64, (.65, .65, .62)),
}
# Exclude lips, eyelids and jaw. Their motion is independent of head rotation.
RIGID = [1, 4, 5, 6, 10, 33, 133, 263, 362, 168, 127, 356, 195, 197, 234, 454,
         93, 323, 151, 9, 8, 122, 351]


def landmarks(model, frame):
    faces = model.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).multi_face_landmarks
    if not faces:
        raise ValueError("No reliable face in selected range")
    return np.array([(lm.x * 576, lm.y * 768, lm.z * 576) for lm in faces[0].landmark])


def surface(points):
    # Anchor the hair around the crown and the neck behind the jaw.
    anchors = [(x, y, 54) for x in (150, 185, 365, 400) for y in (70, 160, 240, 345)]
    anchors += [(274, 70, 54), (274, 129, 12), (274, 338, 50)]
    pts = np.vstack([points, anchors])
    depth = griddata(pts[:, :2], pts[:, 2], mesh_grid(), fill_value=54)
    return gaussian_filter(depth, 1.25).round(1).tolist()


def motion(model, folder, name, first, last, gain):
    cap = cv2.VideoCapture(str(folder / (name + ".mp4")))
    rotations = []
    try:
        if cap.get(cv2.CAP_PROP_FPS) != 25:
            raise ValueError(f"Missing or incompatible take {name}")
        for i in range(last + 1):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Truncated take {name}")
            if i < first:
                continue
            vertices = landmarks(model, frame)[RIGID]
            vertices -= vertices.mean(axis=0)
            if i == first:
                reference = vertices
            # Least squares rigid alignment relative to this take's first pose.
            u, _, vt = np.linalg.svd(reference.T @ vertices)
            rotation = vt.T @ u.T
            if np.linalg.det(rotation) < 0:
                raise ValueError(f"Mirrored face in {name} at {i}")
            rotations.append(np.rad2deg(cv2.Rodrigues(rotation)[0][:, 0]))
    finally:
        cap.release()
    # Suppress tracker jitter. Ease in and out in rotation space, never by
    # averaging two exposures of the face or garment.
    angles = gaussian_filter1d(rotations, 2.4, axis=0, mode="nearest")
    angles = (angles - angles[0]) * gain
    t = np.linspace(0, 1, 65)
    curve = np.column_stack([np.interp(t, np.linspace(0, 1, len(a)), a) for a in angles.T])
    ease = np.minimum(1, np.minimum(t / .17, (1 - t) / .29))
    curve *= (ease ** 2 * (3 - 2 * ease))[:, None]
    curve /= np.maximum(1, np.abs(curve).max(axis=0) / LIMITS)
    return curve.round(3).tolist()


def main():
    import mediapipe as mp
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CLIPS / "v6")
    parser.add_argument("--takes", type=Path, default=ROOT / ".week9-build/v6/takes")
    args = parser.parse_args()
    if set(ACTIONS) != set(TAKES):
        raise ValueError("Playback and reference names disagree")
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1) as model:
        depth = surface(landmarks(model, cv2.imread(str(SOURCE / "00000000.png"))))
        rotations = {key: motion(model, args.takes, *spec) for key, spec in TAKES.items()}
    data = dict(depth=depth, rotations=rotations)
    validate_pack(data)
    args.output.mkdir(exist_ok=True, parents=True)
    temp = args.output / ".head.tmp"
    temp.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf8")
    temp.replace(args.output / "head.json")
    print("Packed", len(rotations), "head motions in", args.output)


if __name__ == "__main__":
    main()
