"""Kilimanjaro, a natural wonder: the great massif standing alone above the plain, its three volcanoes in a line from
west to east: Shira's worn plateau, Kibo's broad flat-topped cone with its crater and the remnants of its glaciers on
the rim and the southern slopes, and Mawenzi's jagged, eroded peak. Belts of savanna, forest, heath and alpine desert
up its slopes. Its outline after the real mountain's (5,895 m; Kibo about 4,900 m above the plain), its height made
up to read at map scale. Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 30.0  # Kibo's rim
mats = [texture('ice', (0.92, 0.94, 0.97), 0.03, 1), texture('alpine_desert', (0.48, 0.44, 0.40), 0.10, 2),
        texture('heath', (0.52, 0.50, 0.33), 0.10, 3), texture('montane_forest', (0.16, 0.32, 0.14), 0.15, 4),
        texture('savanna', (0.55, 0.53, 0.30), 0.10, 5), texture('dark_rock', (0.30, 0.27, 0.25), 0.12, 6)]
KX, KY = -6.0, 2.0  # Kibo's summit
MX, MY = 24.0, -3.0  # Mawenzi's


def kibo(x, y):
    d = np.hypot(x - KX, y - KY) * (1 + 0.04 * fbm(x, y, 3, (3, 6)))
    z = H * np.clip(1 - np.maximum(d - 10.0, 0) / 38.0, 0, 1) ** 1.9
    z = np.minimum(z, H - 2.5 + 2.5 * np.clip(1 - (d / 12.0) ** 2, 0, 1) ** 0.3)  # the broad, flat top
    return z - 2.0 * np.clip(1 - (d / 7.5) ** 2, 0, 1) ** 0.5 + 1.0 * np.exp(-d ** 2 / 3.0)  # the crater and its ash cone


def mawenzi(x, y):
    d = np.hypot((x - MX) * 1.2, y - MY)
    z = 24.0 * np.clip(1 - d / 18.0, 0, 1) ** 1.1
    return z * (0.55 + 0.7 * ridged(x, y, 13, (8, 16, 32)))


def shira(x, y):
    d = np.hypot((x + 30.0) * 0.9, y - 6.0)
    return 11.0 * np.clip(1 - d / 18.0, 0, 1) ** 0.8 * (0.9 + 0.1 * fbm(x, y, 17, (6, 12)))


def foot(x, y):
    # The massif's outline, longer east to west: 1 inside, falling to 0 at its edge.
    e = np.hypot(x / 49.0, y / 42.0) * (1 + 0.05 * fbm(x, y, 19, (3, 6)))
    return np.clip((1 - e) / 0.25, 0, 1)


def height(x, y):
    z = smax(smax(kibo(x, y), mawenzi(x, y), 0.5), shira(x, y), 0.5) - 2.0
    z += 0.8 * fbm(x, y, 23, (8, 16, 32))
    return z * foot(x, y)


def paint(x, y, z, slope):
    dk = np.hypot(x - KX, y - KY)
    patches = fbm(x, y, 29, (8, 16)) > 0.05
    ice = ((dk > 6.0) & (dk < 13.0) & (z > H - 4.5) & patches) | ((y < KY) & (z > H - 8 + 2 * fbm(x, y, 31, (12,))) & (dk < 17) & patches)
    k = np.where(z > 17 + 1.5 * fbm(x, y, 37, (8,)), 1, np.where(z > 10, 2, np.where(z > 3.5 + fbm(x, y, 41, (6, 12)), 3, 4)))
    k = np.where((np.hypot(x - MX, y - MY) < 15) & (z > 9), 5, k)
    return np.where(ice, 0, k)


surface('kilimanjaro', height, paint, mats, n=110)
join_all('kilimanjaro')
export(out)
