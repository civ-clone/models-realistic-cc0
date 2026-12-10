"""Mount Fuji, a natural wonder: the lone stratovolcano's cone, its flanks curving up concave to a flat-topped summit
with its crater, snow from the top down its gullies, bare volcanic scree below the snow, forest on its lower slopes
and the Hoei crater on its south-east flank. Its outline after the real mountain's (3,776 m, about 40 km across at
its foot), its height made up to read at map scale, about three and a half times the real one for its width; no
shrine or gate on it. Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 36.0  # the summit's height
RB = 47.0  # its foot's radius
mats = [texture('snow', (0.93, 0.94, 0.97), 0.03, 1), texture('lava_rock', (0.36, 0.27, 0.24), 0.12, 2),
        texture('scree', (0.50, 0.43, 0.38), 0.10, 3), texture('forest', (0.17, 0.30, 0.14), 0.15, 4),
        texture('grass', (0.36, 0.48, 0.24), 0.10, 5)]


def gullies(x, y):
    # Ridges and gullies running down from the summit, wavering (-1 to 1).
    a = np.arctan2(y, x)
    return np.sin(19 * a + 4.0 * fbm(x, y, 11, (3, 6, 12))) * (0.6 + 0.4 * noise(x, y, 7, 12))


def hoei(x, y):
    # The Hoei crater (1707) on the south-east flank, a bowl, with Hoeizan, the hump below it.
    a = math.radians(-50); cx, cy = 0.40 * RB * math.cos(a), 0.40 * RB * math.sin(a)
    hx, hy = 0.52 * RB * math.cos(a), 0.52 * RB * math.sin(a)
    return -3.2 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / 12.0) + 1.6 * np.exp(-((x - hx) ** 2 + (y - hy) ** 2) / 10.0)


def height(x, y):
    r = np.hypot(x, y) * (1 + 0.035 * fbm(x, y, 21, (3, 6)))
    t = np.clip(r / RB, 0, 1)
    top = 5.0 / RB  # the summit plateau's radius, as a share of the foot's
    z = H * np.minimum((1 - t) / (1 - top), 1.0) ** 1.4
    z -= 2.4 * np.clip(1 - (np.hypot(x, y) / 3.6) ** 2, 0, 1)  # the summit crater
    z += 0.55 * gullies(x, y) * np.clip(t * 3, 0, 1) * (1 - t) * 2
    z += hoei(x, y) * (1 - t)
    z += 1.2 * fbm(x, y, 31, (8, 16)) * (1 - t) * t * 2
    return z


def paint(x, y, z, slope):
    t = np.hypot(x, y) / RB
    snowline = H * 0.58 - 6.0 * np.clip(-gullies(x, y), 0, 1) * (0.5 + 0.5 * noise(x, y, 9, 42)) + 1.5 * fbm(x, y, 41, (8, 16))
    treeline = H * 0.26 + 2.5 * fbm(x, y, 51, (6, 12))
    k = np.where(z > snowline, 0, np.where(z > treeline + 3, 1, np.where(z > treeline, 2, 3)))
    return np.where((k == 3) & (t > 0.86 + 0.05 * fbm(x, y, 61, (6,))), 4, k)


surface('fuji', height, paint, mats, n=110)
join_all('mount_fuji')
export(out)
