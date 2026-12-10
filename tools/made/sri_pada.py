"""Sri Pada (Adam's Peak), a natural wonder: the steep, sharp cone of the peak standing above the forested hills of
central Sri Lanka, rainforest up its ridges and grass and bare rock near its narrow summit; no snow. Its outline
after the real mountain's (2,243 m), its height made up to read at map scale; nothing built on it (no shrine at its
summit, no steps). Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 46.0
mats = [texture('summit_rock', (0.45, 0.43, 0.40), 0.10, 1), texture('montane_grass', (0.42, 0.52, 0.26), 0.10, 2),
        texture('rainforest', (0.10, 0.28, 0.12), 0.18, 3), texture('hill_forest', (0.18, 0.38, 0.16), 0.15, 4),
        texture('cliff', (0.33, 0.33, 0.28), 0.12, 5)]


def height(x, y):
    a = np.arctan2(y, x)
    r = np.hypot(x, y) * (1 + 0.05 * fbm(x, y, 3, (3, 6)))
    # the peak: steep and a little convex, to a narrow top, ridges running down from it
    cone = H * np.clip(1 - r / 26.0, 0, 1) ** 1.05
    cone *= 1 + 0.08 * np.sin(6 * a + 1.5 * fbm(x, y, 5, (3,))) * np.clip(r / 8.0, 0, 1)
    hills = 12.0 * np.clip(1 - r / 50.0, 0, 1) ** 0.6 * (0.3 + 0.9 * ridged(x, y, 7, (4, 8, 16)))
    z = smax(cone, hills, 0.5) - 1.0
    return z * np.clip((1 - r / 49.0) / 0.15, 0, 1)


def paint(x, y, z, slope):
    n = fbm(x, y, 11, (8, 16))
    k = np.where(z > H - 5 + n, 0, np.where(z > H - 13 + 2 * n, 1, np.where(z > 9 + 2 * n, 2, 3)))
    return np.where((slope > 0.7) & (z > 8), 4, k)


surface('sri_pada', height, paint, mats, n=110)
join_all('sri_pada')
export(out)
