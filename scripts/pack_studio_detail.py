"""Conform the V11 LTX close-up takes to the original timed Studio videos."""
import hashlib
import json

import cv2
import numpy as np

from avatars.gestures import CLIPS, _read_clip
from scripts.restore_ltx_hands import BUILD, SOURCE, write_video

WORK = BUILD / 'v11'
OUTPUT = CLIPS / 'v11'


def take(name, size):
    cap = cv2.VideoCapture(str(WORK / (name + '.mp4')))
    try:
        if cap.get(cv2.CAP_PROP_FPS) != 25 or cap.get(cv2.CAP_PROP_FRAME_COUNT) != 17:
            raise ValueError(name)
        frames = []
        for _ in range(17):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(name)
            frames.append(cv2.resize(frame, size, interpolation=cv2.INTER_AREA))
        return frames
    finally:
        cap.release()


def matte(size, outline, blur):
    mask = np.zeros(size[::-1], np.float32)
    cv2.fillPoly(mask, [np.asarray(outline, np.int32)], 1)
    return cv2.GaussianBlur(mask, (0, 0), blur)


def composite(base, shot, mask, bias):
    # Use a fixed white balance per take. Auto-exposure flickers on the nails.
    corrected = cv2.add(shot, bias)
    cv2.blendLinear(base, corrected, 1 - mask, mask, dst=base)


def folder():
    # Frames 20..68 were sampled every third exposure. Match the new grip to
    # each intervening recording using the original folder's optical flow.
    right = take('grip-42-0.22', (160, 160))
    left = take('support-51-0.16', (224, 160))
    rm = matte((160, 160), [(43,39),(91,38),(129,51),(129,100),(106,116),
                           (72,108),(51,97),(39,80)], 3)
    lm = matte((224, 160), [(38,91),(107,73),(162,48),(211,65),(211,118),
                            (120,141),(37,128)], 4)
    frames = _read_clip(CLIPS / 'v10/folder.mp4')
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    roi = np.s_[506:686, 174:550]
    grid = np.dstack(np.indices((180, 376), np.float32)[::-1])

    def tracked(i, j):
        ref = frames[20 + j * 3][roi]
        plate = ref.copy()
        # Limit the new contact shadow to the narrow strip at the fingers.
        fingers = (right[j][:,:,2] > 96).astype(np.float32)
        edge = cv2.GaussianBlur(cv2.dilate(fingers, np.ones((5,5),np.uint8)), (7,7), 1.5)
        composite(plate[2:162, 216:], right[j], rm*edge, (-4., -6., -5.))
        composite(plate[20:, :224], left[j], lm, (-8., -4., -6.))
        # Transport the detail residual only, keeping the moving cover intact.
        delta = plate.astype(np.float32) - ref
        if i == 20 + 3*j:
            return delta
        a = cv2.cvtColor(frames[i][roi], cv2.COLOR_BGR2GRAY)
        b = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)
        field = flow.calc(a, b, None)
        return cv2.remap(delta, grid + field, None, cv2.INTER_CUBIC)

    for i, frame in enumerate(frames):
        if i > 14:
            j = np.clip((i - 20) / 3, 0, 16)
            lo, hi = int(j), int(np.ceil(j))
            delta = tracked(i, lo)
            if hi != lo:
                delta = cv2.addWeighted(delta, hi-j, tracked(i, hi), j-lo, 0)
            frame = frame.copy()
            frame[roi] = cv2.add(frame[roi], delta * min(1., (i-14)/5), dtype=cv2.CV_8U)
        yield frame


def thumb():
    shots = take('thumb-42-0.15', (144, 176))
    # Hold out the live cheek, hair, and red wall. Follow the thumb tip up
    # and back down, without compositing the generated face or sleeve.
    roi = np.s_[176:352, 88:232]
    y, x = np.ogrid[:176, :144]
    wrist = np.minimum((169-y)/25, (126-x)/5)
    # The red set can match warm skin. Limit the upper matte to the path
    # of the moving tip, keeping the horizontal screen edge stationary.
    guide = np.interp(y, [26,55,93,142,170], [57,54,38,9,0])
    wrist = np.minimum(wrist, (x-guide)/10)
    wrist = np.minimum(wrist, (y-7)/8).clip(0,1).astype(np.float32)
    frames = _read_clip(CLIPS / 'v7/thumb.mp4')
    clean = frames[0][roi]
    for i, frame in enumerate(frames):
        if i >= 16:
            plate = shots[i-16]
            def skin(pixels):
                b, g, r = cv2.split(pixels.astype(np.int16))
                return ((r-b > 12) & (g > 89) & (r-g < 66)).astype(np.uint8)
            matte_hand = skin(frame[roi]) | skin(plate)
            # Key the wall back to the clean exposure, including the gap
            # above the moving thumb. Avoid a rectangular colour change.
            matte_hand[:45, 70:100] = 1
            red = plate[:,:,2].astype(np.float32) - plate[:,:,1]
            wall = ((red - 76) / 20).clip(0, 1) * (plate[:,:,2] > 227) * (y < 42) * (x < 102)
            back = cv2.add(clean, (3., 2., 4.))
            cv2.blendLinear(plate, back, 1-wall, wall, dst=plate)
            matte_hand[:, 127:] = 0
            matte_hand = cv2.dilate(matte_hand, np.ones((5,5), np.uint8))
            weight = cv2.GaussianBlur(matte_hand.astype(np.float32), (7,7), 1.4)
            # Exclude the small reflection on the generated earring.
            ear = np.minimum((x-106)/6, (86-y)/4).clip(0,1).astype(np.float32)
            weight *= 1 - ear
            composite(frame[roi], plate, wrist*weight*min(1.,(i-15)/4), (-3.,-2.,-4.))
        yield frame


def body():
    # Extract diffuse shading, not skin pixels, from the neck take. Leave
    # the actual talking jaw, hair edges and every stone of the necklace live.
    ref = cv2.imread(str(SOURCE / '00000000.png'))
    neck = np.median(take('neck-31-0.14', (320, 192)), axis=0).astype(np.float32)
    gray = cv2.cvtColor(neck, cv2.COLOR_BGR2GRAY)
    region = np.s_[54:106, 114:204]
    signal = cv2.GaussianBlur(gray, (0,0), 1.6)[region]
    light = signal - cv2.GaussianBlur(signal,(0,0),9)
    area = matte((90,52), [(13,5),(78,5),(84,37),(55,48),(32,47),(7,38)], 3)
    light = (light * 1.2).clip(-14, 10) * area
    hip = np.median(take('hip-31-0.275', (224,192)), axis=0).astype(np.uint8)
    mask = matte((224,192), [(29,98),(94,77),(135,87),(148,124),(125,146),
                              (41,146),(19,118)], 3)
    origin = ref[576:, 280:504]
    patch = origin.copy()
    composite(patch, hip, mask, (-2.,-6.,-8.))
    np.savez_compressed(OUTPUT / 'body.npz', light=np.rint(light).astype(np.int8),
                        hip=patch, alpha=mask.clip(0,1).astype(np.float16))


def publish():
    OUTPUT.mkdir(exist_ok=True)
    body()
    write_video(OUTPUT / 'folder.mp4', folder())
    write_video(OUTPUT / 'thumb.mp4', thumb())
    hashes = {name: hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest()
              for name in ('body.npz', 'folder.mp4', 'thumb.mp4')}
    (OUTPUT / 'detail.json').write_text(json.dumps(hashes, indent=2)+'\n')


if __name__ == '__main__':
    cv2.setNumThreads(2)
    publish()
