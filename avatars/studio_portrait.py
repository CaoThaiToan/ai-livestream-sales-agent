"""Reproject the *current* talking head using the portrait's measured 3D surface."""

import cv2
import numpy as np

# The first row of the necklace is below this crop on all 550 source frames.
# The crop also prevents hand, sleeve or torso pixels ever entering a gesture.
TOP, LEFT, HEIGHT, WIDTH = 78, 156, 264, 240
STEP = 6
GRID = (HEIGHT // STEP, WIDTH // STEP)
ROI = np.s_[TOP:TOP + HEIGHT, LEFT:LEFT + WIDTH]
PIVOT = (274, 252, 54)  # upper neck in Face Mesh coordinates, pixels
LIMITS = (6., 5., 3.8)  # pitch, yaw and roll in degrees


def mesh_grid():
    y, x = np.indices(GRID, dtype=np.float32)
    return LEFT + (x + .5) * STEP - .5, TOP + (y + .5) * STEP - .5


def _ramp(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Portrait:
    """Weak-perspective camera matching the units of the measured face mesh."""

    def __init__(self, depth):
        x, y = mesh_grid()
        self.vertices = np.dstack((x, y, depth)) - np.array(PIVOT, np.float32)
        # Let the neck take up the turn below the jaw. Anchor the outer hair
        # near the straight edges of the set. Never dissolve between frames.
        # The set has a sharp horizontal line behind the temples. Anchor
        # those sides inside the hair before the mesh reaches the line.
        temples = _ramp((y - 111) / 85)
        distance = np.abs(x - 274)
        outer = ((1 - temples) * _ramp((110 - distance) / 44)
                 + temples * _ramp((72 - distance) / 27))
        # Distribute the rotation from the lower jaw down to the anchored
        # necklace. A short falloff makes a nod crease at the chin.
        ends = _ramp((y - 89) / 26) * _ramp((340 - y) / 46)
        self.weight = (outer * ends)[:, :, None]
        self.grid = np.dstack(np.indices(GRID, np.float32)[::-1])
        self.pixels = np.dstack(np.indices((HEIGHT, WIDTH), np.float32)[::-1])

    def project(self, angles):
        rotation = cv2.Rodrigues(np.deg2rad(np.asarray(angles, np.float32)))[0]
        delta = rotation[:2] - np.eye(2, 3, dtype=np.float32)
        forward = cv2.transform(self.vertices, delta) * self.weight
        # Invert the projected mesh at the output coordinates. Only the field
        # is refined here. The live texture (including the lips) is sampled once.
        inverse = -forward
        for _ in range(2):
            inverse = -cv2.remap(forward, self.grid + inverse / STEP, None, cv2.INTER_LINEAR)
        return self.pixels + cv2.resize(inverse, (WIDTH, HEIGHT), interpolation=cv2.INTER_CUBIC)

    def render(self, source, angles):
        if not np.any(angles):
            return source
        frame = source.copy()
        cv2.remap(source[ROI], self.project(angles), None, cv2.INTER_LANCZOS4,
                  dst=frame[ROI], borderMode=cv2.BORDER_REPLICATE)
        return frame
