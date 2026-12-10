"""Mount Kailash, a natural wonder: the lone dark peak in western Tibet, a near-symmetrical four-sided pyramid rounded
at its top under a dome of snow, its sheer south face banded with horizontal layers of rock and split down its middle
by a snow-filled gash, standing above a ring of lower brown ridges and the high steppe. Its outline after the real
mountain's (6,638 m), its height made up to read at map scale; nothing built on it. Blender z up; the south face faces
-y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 44.0
mats = [texture('snow', (0.93, 0.94, 0.97), 0.03, 1), texture('band_dark', (0.28, 0.24, 0.22), 0.10, 2),
        texture('band_light', (0.46, 0.40, 0.35), 0.10, 3), texture('ridge_rock', (0.50, 0.42, 0.33), 0.12, 4),
        texture('steppe', (0.60, 0.54, 0.40), 0.10, 5)]


def peak(x, y):
    # A four-sided pyramid, its sides facing the four quarters (a squarish distance), rounded at its top.
    d = (np.abs(x) ** 3 + np.abs(y + 1.0) ** 3) ** (1 / 3) * (1 + 0.03 * fbm(x, y, 5, (6, 12)))
    t = np.clip(d / 22.0, 0, 1)
    z = H * (1 - t ** 1.3)  # steep sides, rounded over at its top
    z -= 2.2 * np.exp(-(x / 0.9) ** 2) * (y < -2) * np.clip(z / H, 0, 1) * 2  # the gash down the south face
    return z


def ridges(x, y):
    r = np.hypot(x, y) * (1 + 0.08 * fbm(x, y, 7, (3, 6)))
    ring = np.exp(-((r - 31.0) / 9.0) ** 2)
    return 13.0 * ring * (0.25 + 0.85 * ridged(x, y, 11, (6, 12, 24)))


def height(x, y):
    r = np.hypot(x / 49.0, y / 49.0)
    edge = np.clip((1 - r) / 0.2, 0, 1)
    return (smax(peak(x, y), ridges(x, y), 0.6) - 1.5) * edge


def paint(x, y, z, slope):
    r = np.hypot(x, y)
    on_peak = (r < 20) & (z > 14)
    band = np.where(np.sin(z * 1.4 + 0.6 * fbm(x, y, 13, (8,))) > 0, 1, 2)
    snow = (z > H - 7 + 2 * fbm(x, y, 17, (8, 16)))
    snow |= on_peak & (slope < 0.55) & (z > 24)
    snow |= on_peak & (np.abs(x) < 1.6) & (y < -2) & (z > 18)  # the gash
    snow |= (~on_peak) & (z > 12 + 2 * fbm(x, y, 19, (12,))) & (slope < 0.45) & (fbm(x, y, 23, (16,)) > 0.1)
    k = np.where(on_peak | ((r < 22) & (z > 10)), band, np.where(z > 2.0, 3, 4))
    return np.where(snow, 0, k)


surface('kailash', height, paint, mats, n=110)
join_all('mount_kailash')
export(out)
