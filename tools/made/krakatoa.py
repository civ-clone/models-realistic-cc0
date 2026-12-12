"""Krakatoa, a natural wonder: Anak Krakatau, the child of Krakatoa, a cone of black ash rising out of the sea in the
Sunda Strait, its crater red with lava, inside the ring of what the 1883 eruption left of the old volcano: Rakata's
forested island with its sheer cliff facing the caldera, and the low arcs of Sertung and Panjang. Its outline after
the real islands', its heights made up to read at map scale. Its origin is at the waterline, the islands' feet going
down below it to the sea floor. Its crater is the model's middle, its rim its highest point, CRATER metres across and
DEPTH deep, its floor red with lava: the map lays fire in it and smoke rising from it, so neither is modelled.
Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
DEEP = 3.0  # how far the islands go down below the waterline
H = 20.0  # Anak Krakatau's rim
mats = [texture('ash', (0.17, 0.16, 0.16), 0.12, 1), texture('ash_light', (0.30, 0.28, 0.27), 0.10, 2),
        texture('jungle', (0.14, 0.32, 0.13), 0.15, 3), texture('cliff', (0.38, 0.33, 0.28), 0.12, 4),
        texture('beach', (0.72, 0.66, 0.52), 0.06, 5), texture('black_sand', (0.22, 0.21, 0.20), 0.08, 6),
        texture('shallows', (0.35, 0.42, 0.38), 0.08, 7), texture('lava', (0.86, 0.32, 0.10), 0.10, 8)]
CRATER, DEPTH = 11.0, 3.5  # its crater's width across its rim, and how deep it is


def anak(x, y):
    d = np.hypot(x - AX, y - AY) * (1 + 0.04 * fbm(x, y, 3, (4, 8)))
    z = (H + DEEP + 12.0) * np.clip(1 - d / 19.0, 0, 1) ** 1.15
    z = np.minimum(z, H + DEEP)  # cut off flat at its rim, a little wider than its crater
    return z - DEPTH * np.clip(1 - (d / (CRATER / 2)) ** 2, 0, 1) ** 0.5  # the crater, a bowl in its rim


def arc(x, y, r, a0, a1, w, h, seed):
    # An island along the old caldera's rim, from bearing a0 to a1 (degrees), w wide and h high at its crest.
    a = np.degrees(np.arctan2(y, x)); mid = (a0 + a1) / 2; half = (a1 - a0) / 2
    along = np.clip(1 - np.abs(((a - mid + 180) % 360) - 180) / half, 0, 1) ** 0.5
    across = np.clip(1 - np.abs(np.hypot(x, y) - r) / w, 0, 1)
    return (h + DEEP) * along * across ** 0.7 * (0.85 + 0.25 * fbm(x, y, seed, (6, 12)))


def rakata(x, y):
    # Rakata, the old volcano's southern half: high on its far side, falling sheer to the caldera on its near side.
    dx, dy = x - 22.0, y + 26.0
    d = np.hypot(dx, dy * 1.2)
    z = (16.0 + DEEP) * np.clip(1 - d / 22.0, 0, 1) ** 0.8
    toward = (dx * -0.6 + dy * 0.8)  # towards the caldera (north-west)
    return np.where(toward > 3.0, z * np.clip(1 - (toward - 3.0) / 1.5, 0, 1), z)


def others(x, y):
    # The old volcano's islands, round Anak Krakatau.
    return np.maximum.reduce([rakata(x, y), arc(x, y, 40.0, 120, 205, 7.0, 5.0, 5),
                              arc(x, y, 38.0, 20, 75, 5.0, 3.5, 7)])


def outline_middle(n):
    # The middle of the box of what surface() keeps of the islands (each cell with a corner above the sea floor, all
    #  its corners), which Anak Krakatau, well inside it, doesn't change: where the model's centred.
    xs = np.linspace(-HALF, HALF, n + 1)
    X, Y = np.meshgrid(xs, xs, indexing='ij')
    z = others(X, Y)
    above = z - DEEP + 0.3 * fbm(X, Y, 9, (16, 32)) * (z > 0.5) > 1e-6 - DEEP
    padded = np.pad(above, 1)  # (nothing past the grid's edge)
    kept = np.zeros_like(above)
    for di in (0, 1, 2):
        for dj in (0, 1, 2):
            kept |= padded[di:di + n + 1, dj:dj + n + 1]
    return (X[kept].min() + X[kept].max()) / 2, (Y[kept].min() + Y[kept].max()) / 2


def height(x, y):
    z = np.maximum(anak(x, y), others(x, y))
    return z - DEEP + 0.3 * fbm(x, y, 9, (16, 32)) * (z > 0.5)  # (the sea floor round them left flat, so left out)


def paint(x, y, z, slope):
    da = np.hypot(x - AX, y - AY)
    on_anak = da < 20
    k = np.where(on_anak, np.where(fbm(x, y, 11, (8, 16)) > 0.1, 1, 0),
                 np.where(slope > 0.55, 3, np.where(z > 1.2, 2, 4)))
    k = np.where(on_anak & (z < 1.0), 5, k)
    k = np.where((da < CRATER / 2 * 0.8) & (z < H - DEPTH * 0.3), 7, k)  # the crater's floor, red with lava
    return np.where(z < -0.4, 6, k)


N = 110
# Anak Krakatau, at the middle of the islands' outline, so that its crater is the model's middle once it's centred.
AX, AY = outline_middle(N)
surface('krakatoa', height, paint, mats, n=N, floor=-DEEP)
join_all('krakatoa')
export(out)
