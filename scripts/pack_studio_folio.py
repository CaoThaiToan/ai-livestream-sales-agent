"""Build the V10 presenter videos offline from the restored LTX takes."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from avatars.gestures import CLIPS
from avatars.studio_folio import WRISTS, LIFT
from avatars.studio_hands import fabric_detail, load_hands, neckline
from scripts.pack_studio_hands import backdrop
from scripts.restore_ltx_hands import BUILD, SOURCE, load_model, restore, write_video


WORK = BUILD / "v8"
GRIP = 16
SLOW_MOTION = 4


# Rotoscoped outlines in source coordinates at exposure 26. The red wall
# shows through the left fingertips, so colour keying alone loses the tips.
OUTLINES = {
    'hello': [(126,364),(129,338),(122,309),(111,279),(99,248),(99,242),
              (102,239),(106,240),(111,250),(122,267),(111,216),(113,209),
              (117,208),(121,212),(132,258),(128,201),(129,195),(133,193),
              (137,194),(139,199),(145,251),(149,251),(148,205),(151,199),
              (155,198),(158,202),(162,270),(169,279),(175,286),(180,284),
              (185,280),(188,265),(191,259),(195,257),(199,258),(199,264),(196,272),
              (187,305),(172,338),(164,364)],
    'wave': [(448,312),(436,286),(409,263),(400,249),(391,215),(386,201),
             (387,196),(391,195),(398,200),(406,218),(411,222),(417,221),(425,214),
             (429,202),(430,124),(432,116),(435,115),(440,116),(443,121),
             (445,188),(448,189),(448,122),(450,116),(454,114),(458,115),(461,120),
             (463,194),(467,195),(471,131),(473,127),(477,125),(481,126),(483,131),
             (481,203),(484,205),(499,166),(502,163),(506,163),(508,166),(508,170),
             (490,229),(485,259),(485,275),(493,312)],
}


def palm_layers(texture, name):
    y, x = (s.start for s in WRISTS[name])
    points = np.int32(OUTLINES[name]) - [x, y]
    matte = np.zeros(texture.shape[:2], np.uint8)
    cv2.fillPoly(matte, [points.astype(np.int32)], 1)
    distance = cv2.distanceTransform(matte, cv2.DIST_L2, 5)
    alpha = cv2.GaussianBlur(matte.astype(np.float32), (7, 7), 1.05)
    # Reconstruct contaminated chroma from inside each finger before motion.
    # Retain palm contrast and the original bracelet at the wrist.
    b, g, r = cv2.split(texture.astype(np.float32))
    valid = ((distance > 2) & (r - g < 54) & (r - g > 7) & (g > 112))
    base = np.median(texture[valid], axis=0).astype(np.float32)
    clean = texture.astype(np.float32)
    weight = valid.astype(np.float32)
    for sigma in (2, 5):
        norm = cv2.GaussianBlur(weight, (0, 0), sigma)
        value = cv2.GaussianBlur(clean * weight[..., None], (0, 0), sigma)
        fill = value / np.maximum(norm[..., None], 1e-5)
        use = (weight == 0) & (norm > .02)
        clean[use] = fill[use]
        weight[use] = 1
    clean[weight == 0] = base
    if name == 'hello':
        # The upper red rail obscures the middle fingertip entirely.
        # Continue the finger colour over that rail with a soft transition.
        row = np.arange(len(texture))[:, None] + y
        trust = ((row - 214) / 16).clip(0, 1)
        clean = (base + (clean - base) * trust[..., None]).astype(np.float32)
    # Suppress the rectangular dark seams at the base of the fingers.
    smooth = cv2.GaussianBlur(clean, (0, 0), 3)
    clean = smooth + np.clip(clean - smooth, -10, 10)
    # Equalize the see-through rail and deep LTX creases using the palm's
    # own colour, leaving fine joint shading intact.
    row = np.arange(len(texture))[:, None] + y
    tips = ((row - (287 if name == 'hello' else 236)) / -30).clip(0, 1)
    guide = cv2.GaussianBlur(clean, (0, 0), 5)
    clean += (base - guide) * (.77 * tips[..., None])
    clean = base + np.clip(clean - base, -25, 25)
    if name == 'hello':
        # Only the central palm is well exposed in the welcome take.
        trust = ((row - 263) / 21).clip(.26, 1)
        clean = base + (clean - base) * trust[..., None]
    clean -= np.array([8, 3, 0], np.float32)
    clean -= (19 * np.exp(-distance / 3.6))[..., None]
    blend = ((row - (312 if name == 'hello' else 263)) / 18).clip(0, 1)
    return np.rint(clean + blend[..., None] * (texture - clean)).astype(np.uint8), alpha


def finger_motion(x, y, joints, phase, envelope, left):
    """Forward kinematics of each digit relative to its measured palm."""
    motion = np.zeros((*x.shape, 2), np.float32)
    weights = np.zeros_like(x)
    for digit in range(5):
        chain = joints[1 + 4*digit:5 + 4*digit]
        lag = phase - .18 * digit
        # Flex the small fingers further than the index, with the distal
        # phalanx following the proximal joint on each change of direction.
        curl = envelope * (1 + .52 * np.sin(lag - .8)) * (9, 19, 12, 18, 24)[digit]
        spread = (1 if left else -1) * envelope * (-2, 2.3, .4, 1.4, 4.1)[digit]
        angle = np.deg2rad(spread + 2.2 * np.sin(lag) * envelope)
        shift = np.zeros(2)
        closest = np.full_like(x, 1e6)
        delta = np.zeros_like(motion)
        for i, (a, b) in enumerate(zip(chain, chain[1:])):
            dx, dy, dz = b - a
            u = ((x - a[0])*dx + (y - a[1])*dy) / (dx*dx + dy*dy)
            u = u.clip(0, 1.45 if i == 2 else 1)
            d = (x - a[0] - dx*u)**2 + (y - a[1] - dy*u)**2
            bend = np.deg2rad(curl * (.55, 1.15, 1.55)[i])
            length = np.hypot(dx, dy)
            scale = np.cos(bend) + .22 * dz / length * np.sin(bend)
            turn = angle * (1 + .18 * i)
            step = scale * np.array([dx*np.cos(turn) - dy*np.sin(turn),
                                     dx*np.sin(turn) + dy*np.cos(turn)]) - [dx, dy]
            near = d < closest
            delta[near] = shift + step * u[near, None]
            closest = np.minimum(closest, d)
            shift += step
        weight = np.exp(-closest / 56)
        weights += weight
        motion += delta * weight[..., None]
    return motion / np.maximum(weights[..., None], .00001)


def projection(shape, joints, t, left):
    """Wrist flexion and deviation in camera space. The forearm stays planted."""
    y, x = np.indices(shape, np.float32)
    u, v = x - joints[0, 0], y - joints[0, 1]
    height = -v
    # Interpolate depth on the tracked palm and all five finger chains.
    depth = np.zeros_like(u)
    weights = np.zeros_like(u)
    for px, py, z in joints:
        weight = 1 / (32 + (x - px)**2 + (y - py)**2)
        depth += z * weight
        weights += weight
    depth /= weights
    flex = np.clip((height - (58 if left else 72)) / 76, 0, 1)
    wrist = np.clip((height + 18) / 40, 0, 1)
    wrist = wrist**2 * (3 - 2 * wrist)
    swing = 4 * np.pi * t + .17 * np.sin(2 * np.pi * t)
    taper = min(1, 9 * t, 9 * (1 - t))
    fingers = finger_motion(x, y, joints, swing, taper, left)
    u = u + fingers[..., 0]
    v = v + fingers[..., 1]
    wave = np.sin(swing) * taper * (1.06 - .16 * t)
    angle = (-14 * wave - 8 * taper) if left else 12 * wave + 2 * taper
    tilt = np.deg2rad(10 * wave)
    # The fingertips trail the palm slightly during direction changes.
    roll = np.deg2rad(8 * np.cos(swing) * taper)
    bend = np.deg2rad(angle - flex * (-1 if left else 1) * 1.8 * taper * np.cos(swing))
    xx = u * np.cos(tilt) + depth * np.sin(tilt)
    zz = depth * np.cos(tilt) - u * np.sin(tilt)
    yy = v * np.cos(roll) - zz * np.sin(roll)
    dx = (xx * np.cos(bend) - yy * np.sin(bend) - u) * wrist
    dy = (yy * np.cos(bend) + xx * np.sin(bend) - v) * wrist
    dx += fingers[..., 0] + wrist * 2.4 * np.sin(swing - .3) * taper
    dy += fingers[..., 1] + wrist * 2.8 * np.cos(swing - .3) * taper
    # Inverse solve before rasterizing once. Repeated resampling softens nails.
    mapping = np.dstack((x, y))
    uv = mapping
    delta = np.dstack((dx, dy)).astype(np.float32)
    for _ in range(7):
        uv = mapping - cv2.remap(delta, uv, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return uv


def wave_frames(reference, name, clip):
    left = name == 'hello'
    box = WRISTS[name]
    y, x = (s.start for s in box)
    track = 'hello' if left else 'raiseA'
    points = json.loads((WORK / (track + '-hands.json')).read_text())
    # Both original takes have a near-stationary wrist on exposure 26.
    points = next(row[6] for row in points if row[0] == LIFT and (row[2] < 288) == left)
    joints = np.array(points, np.float32) - np.float32([x, y, 0])
    raised = clip.exposure(reference, LIFT)
    texture = raised[box]
    clean, alpha = palm_layers(texture, name)
    # Keep the cuff and arm continuous where the motion dies out.
    row, col = np.indices(alpha.shape, np.float32)
    # Ease into the raised take at all four sides. A hard rectangular patch
    # would cut into the hair and the bright studio wall during the wave.
    edge = np.minimum.reduce((row / 22, (len(texture) - 1 - row) / 6,
                              col / 13, (alpha.shape[1] - 1 - col) / 8)).clip(0, 1)
    edge *= neckline()[box]
    for t in np.linspace(0, 1, 33):
        uv = projection(alpha.shape, joints, t, left)
        moving = cv2.remap(clean, uv, None, cv2.INTER_LANCZOS4)
        mask = cv2.remap(alpha, uv, None, cv2.INTER_LINEAR)
        wrist = cv2.blendLinear(reference[box], moving, 1 - mask, mask)
        result = np.zeros_like(raised)
        cv2.blendLinear(texture, wrist, 1 - edge, edge, dst=result[box])
        yield result


def align_shoulders(frame, index):
    """Register the fetch take to the live shoulder line before retiming."""
    # Measured vertical offsets at the sleeve and bare shoulder. The outside
    # arm silhouettes narrow with the grip, so do not track the elbows.
    times = [0, 1, 2, 4, 10, 16, 22, 30]
    sleeve = np.interp(index, times, [0, 6, 10, 12, 11, 13, 15, 16])
    bare = np.interp(index, times, [0, 2, 5, 7, 7, 9, 9, 9])
    y, x = np.indices((158, 576), np.float32)
    lift = np.interp(x, [65, 130, 185, 221, 335, 395, 475, 505],
                     [0, sleeve, sleeve * .85, sleeve * .36, bare * .7, bare, bare, 0])
    # Fade to identity before the book or fingers enter the frame.
    t = ((y - 40) / 117).clip(0, 1)
    rows = y + 342 + lift * (1 - t*t*(3 - 2*t))
    frame[342:500] = cv2.remap(frame, x, rows.astype(np.float32), cv2.INTER_LANCZOS4)


def body_frames(reference, cuts):
    model = load_model(BUILD / 'v7/motion_deblurring.pth')
    delta = None
    for name, selected in cuts:
        take = cv2.VideoCapture(str(WORK / (name + '.mp4')))
        try:
            for i in range(max(selected) + 1):
                ok, pixels = take.read()
                if not ok or pixels.shape != (448, 576, 3):
                    raise ValueError(f'Incomplete LTX take {name} at frame {i}')
                if i not in selected:
                    continue
                if delta is None:
                    diff = cv2.mean(reference[320:])
                    delta = tuple(np.subtract(diff, cv2.mean(pixels)).round().clip(-7, 7))
                pixels = cv2.add(pixels, delta)
                pixels = restore(model, pixels, (0, 0, 576, 448))
                frame = np.zeros_like(reference)
                frame[320:] = fabric_detail(pixels)
                frame = backdrop(frame, reference, 'gather')
                align_shoulders(frame, i)
                frame[:342] = 0
                yield frame
        finally:
            take.release()


def retime_hold(frames):
    """Retain the fast pickup and slow only the stable, two-handed grip.

    Estimate bidirectional motion on adjacent restored video exposures.
    Align the cloth and the book edges before sampling in between. Never
    interpolate the pickup, where fingers emerge from behind the cover.
    """
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    grid = np.dstack(np.indices((426, 576), np.float32)[::-1])
    previous = None
    for index, frame in enumerate(frames):
        if index > GRIP:
            first, last = previous[342:], frame[342:]
            a = cv2.cvtColor(first, cv2.COLOR_BGR2GRAY)
            b = cv2.cvtColor(last, cv2.COLOR_BGR2GRAY)
            forward = flow.calc(a, b, None)
            backward = flow.calc(b, a, None)
            for j in range(1, SLOW_MOTION):
                t = j / SLOW_MOTION
                earlier = cv2.remap(first, grid - forward * t, None, cv2.INTER_LANCZOS4,
                                    borderMode=cv2.BORDER_REPLICATE)
                later = cv2.remap(last, grid - backward * (1 - t), None, cv2.INTER_LANCZOS4,
                                  borderMode=cv2.BORDER_REPLICATE)
                out = np.zeros_like(frame)
                cv2.addWeighted(earlier, 1 - t, later, t, 0, dst=out[342:])
                yield out
        yield frame
        previous = frame


def publish(output):
    output.mkdir(parents=True, exist_ok=True)
    reference = cv2.imread(str(SOURCE / '00000000.png'))
    hands = load_hands(CLIPS / 'v7')
    for name in ('wave', 'hello'):
        write_video(output / (name + '.mp4'), wave_frames(reference, name, hands[name]))
    cuts = [('fetch', range(31))]
    write_video(output / 'folder.mp4', retime_hold(body_frames(reference, cuts)))
    manifest = dict(grip=GRIP, ready=GRIP + (22 - GRIP) * SLOW_MOTION)
    for name in ('folder', 'wave', 'hello'):
        with (output / (name + '.mp4')).open('rb') as file:
            manifest[name] = hashlib.file_digest(file, 'sha256').hexdigest()
    tmp = output / '.folio.json'
    tmp.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    tmp.replace(output / 'folio.json')


if __name__ == '__main__':
    cv2.setNumThreads(2)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=CLIPS / 'v10')
    publish(parser.parse_args().output)
