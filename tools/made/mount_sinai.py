"""Mount Sinai (Jebel Musa), a natural wonder: the rugged granite massif in the south of the Sinai peninsula, its
summit a craggy knob of red and pink granite above a jumble of bare domes and ridges, cut by dry wadis floored with
sand; no snow. Its outline after the real mountain's (2,285 m), its height made up to read at map scale; nothing
built on it (no chapel or mosque at its summit, no monastery at its foot). Blender z up; south faces -y (the export's
+z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 30.0
mats = [texture('red_granite', (0.58, 0.32, 0.22), 0.12, 1), texture('pink_granite', (0.70, 0.46, 0.36), 0.10, 2),
        texture('dark_granite', (0.36, 0.22, 0.17), 0.12, 3), texture('wadi_sand', (0.80, 0.68, 0.50), 0.06, 4)]


def height(x, y):
    e = np.hypot(x / 48.0, y / 46.0) * (1 + 0.06 * fbm(x, y, 3, (3, 6)))
    edge = np.clip((1 - e) / 0.3, 0, 1)
    # the massif: a broad rise, its summit a little south of its middle, a ridge running north from it (Ras Safsafa)
    mass = 22.0 * np.clip(1 - e, 0, 1) ** 0.8
    summit = 28.0 * np.exp(-(((x + 2) ** 2 + (y + 6) ** 2) / 160.0) ** 1.6)
    north = 20.0 * np.exp(-((x - 3) ** 2) / 70.0 - ((y - 16) ** 2) / 260.0)
    z = smax(smax(mass, summit, 0.4), north, 0.4)
    crag = ridged(x, y, 7, (5, 10, 20, 40))
    z = z * (0.5 + 0.65 * crag)
    wadi = np.exp(-((y - 0.35 * x - 4 + 6 * fbm(x, y, 9, (3,))) / 3.5) ** 2)  # a dry valley through it
    z -= 6.0 * wadi * np.clip(e * 1.5, 0, 1)
    return np.maximum(z, 1.0) * edge


def paint(x, y, z, slope):
    n = fbm(x, y, 21, (6, 12, 24))
    k = np.where(slope > 0.55, 2, np.where(n > 0.1, 1, 0))
    return np.where((z < 3.0 + 1.5 * n) & (slope < 0.35), 3, k)


surface('sinai', height, paint, mats, n=110)
join_all('mount_sinai')
export(out)
