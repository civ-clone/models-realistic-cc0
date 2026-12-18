"""Old Faithful, a natural wonder: the geyser in Yellowstone erupting, its column of water and steam rising from the
vent at the top of its low mound of grey-white sinter, a hot pool beside the vent, runoff channels stained orange and
brown by the mats that grow in them spreading down the mound, and lodgepole pines round about. Its outline after the
real geyser's and its cone's, its sizes made up to read at map scale. Its vent is the model's middle, VENT metres up:
the map lays the column of steam rising from it, so it isn't modelled. The pines, which reach furthest, are moved
together so the model's box is centred on the vent, as the build centres every model on its box.
Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
mats = [texture('sinter', (0.84, 0.83, 0.79), 0.05, 1), texture('sinter_grey', (0.66, 0.65, 0.62), 0.06, 2),
        texture('mat_orange', (0.80, 0.48, 0.20), 0.10, 3), texture('mat_brown', (0.48, 0.32, 0.20), 0.10, 4),
        texture('pool', (0.25, 0.62, 0.72), 0.05, 5), texture('vent', (0.30, 0.30, 0.29), 0.06, 6),
        texture('meadow', (0.50, 0.53, 0.36), 0.08, 7)]  # the mound's grassy foot
trunk = mat('pine_trunk', (0.30, 0.22, 0.15), 0.9); pine = texture('pine', (0.15, 0.27, 0.15), 0.12, 13)
PX, PY = 4.0, 8.0  # the hot pool
VENT = 4.7  # the vent's height, at the middle of its cone's mouth


def channels(x, y):
    # The runoff channels running down the mound from the vent, wavering (-1 to 1, low in a channel).
    a = np.arctan2(y, x)
    return np.sin(5 * a + 3.5 * fbm(x, y, 3, (3, 6, 12))) * (0.4 + 0.6 * noise(x, y, 5, 4))


def height(x, y):
    r = np.hypot(x, y) * (1 + 0.08 * fbm(x, y, 5, (3, 6)))
    mound = 4.5 * np.clip(1 - r / 34.0, 0, 1) ** 1.3
    mound -= 0.35 * np.clip(-channels(x, y), 0, 1) * np.clip(r / 6, 0, 1) * (r < 34)
    mound += 1.4 * np.exp(-r ** 2 / 6.0) - 1.2 * np.exp(-r ** 2 / 0.8)  # the vent's cone, open at its top
    mound -= 0.6 * np.exp(-((x - PX) ** 2 + (y - PY) ** 2) / 6.0)  # the pool's hollow
    return mound


def paint(x, y, z, slope):
    r = np.hypot(x, y)
    k = np.where(fbm(x, y, 7, (8, 16)) > 0.2, 1, 0)
    ch = channels(x, y)
    k = np.where((ch < -0.45) & (r > 3) & (r < 33), np.where(r > 16 + 6 * fbm(x, y, 9, (6,)), 3, 2), k)
    k = np.where(np.hypot(x - PX, y - PY) < 2.3, 4, k)
    k = np.where(r < 1.6, 5, k)
    return np.where(z < 0.25, 6, k)


surface('old_faithful', height, paint, mats, n=110, uv=10.0)
# lodgepole pines round about, beyond the mound
rng = np.random.default_rng(1870)
for i in range(14):
    a = 2 * math.pi * i / 14 + 0.3 * rng.random(); r = 38.0 + 7.0 * rng.random()
    x, y = r * math.cos(a), r * math.sin(a)
    conifer(f'pine{i}', x, y, 9.0 + 4.0 * rng.random(), trunk, pine, z=0.0)
# the pines moved together so the box round them, which is the model's, is centred on the vent
pines = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith('pine')]
box = np.array([v.co[:2] for o in pines for v in o.data.vertices])
shift = -(box.min(0) + box.max(0)) / 2
for o in pines:
    for v in o.data.vertices:
        v.co.x += shift[0]; v.co.y += shift[1]
every = np.array([v.co[:2] for o in bpy.context.scene.objects if o.type == 'MESH' for v in o.data.vertices])
assert np.abs(every.min(0) + every.max(0)).max() < 1e-4, 'the mound reaches past the pines'
assert abs(height(np.array(0.0), np.array(0.0)) - VENT) < 0.05, 'VENT is not the vent\'s height'
join_all('old_faithful')
export(out)
