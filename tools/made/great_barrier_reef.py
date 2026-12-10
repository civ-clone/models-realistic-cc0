"""The Great Barrier Reef, a natural wonder: reefs off the coast of Queensland seen at low tide, their flats awash,
patched with corals (brown, ochre, pink, purple and green) round lagoons of pale sand, the reef heads breaking the
surface, falling away at their edges to deep water, and a sand cay on one of them, green with low scrub, as Heron
Island is. Its sizes made up to read at map scale. Its origin is at the waterline; most of it lies just under it,
the reef heads and the cay above. Blender z up; south faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
DEEP = 3.0  # how far the reefs' edges go down below the waterline
mats = [texture('coral_brown', (0.52, 0.40, 0.26), 0.12, 1), texture('coral_ochre', (0.72, 0.56, 0.30), 0.10, 2),
        texture('coral_pink', (0.80, 0.45, 0.52), 0.10, 3), texture('coral_purple', (0.48, 0.34, 0.58), 0.10, 4),
        texture('lagoon_sand', (0.86, 0.84, 0.72), 0.05, 5), texture('reef_slope', (0.18, 0.36, 0.40), 0.10, 6),
        texture('cay_sand', (0.93, 0.90, 0.80), 0.04, 7), texture('coral_green', (0.40, 0.55, 0.38), 0.10, 8)]
scrub = texture('scrub', (0.22, 0.40, 0.18), 0.12, 11); heads = [mats[2], mats[3], mats[1], mats[7]]
REEFS = ((-18.0, 14.0, 26.0, 15.0, 0.5), (20.0, -10.0, 24.0, 17.0, -0.4), (-24.0, -28.0, 14.0, 9.0, 0.9),
         (28.0, 30.0, 13.0, 8.0, 0.2))  # each reef: its middle, its half-length and half-width, and its turn
CX, CY = 26.0, -12.0  # the cay


def reef(x, y):
    # 1 on a reef's flat, falling to 0 at its edge, with its lagoon lower inside it.
    best = np.zeros_like(x, dtype=float); lagoon = np.zeros_like(x, dtype=float)
    for cx, cy, a, b, t in REEFS:
        u = (x - cx) * math.cos(t) + (y - cy) * math.sin(t); v = -(x - cx) * math.sin(t) + (y - cy) * math.cos(t)
        e = np.hypot(u / a, v / b) * (1 + 0.15 * fbm(x, y, 3 + int(cx + 50), (4, 8, 16)))
        best = np.maximum(best, np.clip((1 - e) / 0.18, 0, 1))
        lagoon = np.maximum(lagoon, np.clip((0.62 - e) / 0.12, 0, 1))
    return best, lagoon


def height(x, y):
    flat, lagoon = reef(x, y)
    z = -DEEP + DEEP * flat ** 0.6 - 1.0 * lagoon - 0.12
    z += 0.6 * np.clip(fbm(x, y, 7, (12, 24, 48)) + 0.25, 0, 1) * flat * (1 - lagoon)  # the flats, awash at low tide
    cay = np.hypot((x - CX) / 9.0, (y - CY) / 6.0)
    return np.where(cay < 1, np.maximum(z, 1.5 * np.clip(1 - cay, 0, 1) ** 0.5 - 0.2), z)


def paint(x, y, z, slope):
    flat, lagoon = reef(x, y)
    n = fbm(x, y, 9, (8, 16))
    coral = np.where(n > 0.35, 2, np.where(n > 0.1, 1, np.where(n > -0.15, 0, np.where(n > -0.35, 7, 3))))
    k = np.where(lagoon > 0.3, 4, coral)
    k = np.where(flat < 0.5, 5, k)
    return np.where(np.hypot((x - CX) / 9.0, (y - CY) / 6.0) < 1.0, 6, k)


surface('reef', height, paint, mats, n=110, floor=-DEEP)
# coral heads breaking the surface on the reef flats, and scrub on the cay
rng = np.random.default_rng(1770)
placed = 0
while placed < 40:
    x, y = rng.uniform(-48, 48, 2)
    flat, lagoon = reef(np.array([x]), np.array([y]))
    if flat[0] > 0.9 and lagoon[0] < 0.2 and math.hypot((x - CX) / 9.0, (y - CY) / 6.0) > 1.2:
        r = 0.9 + 1.0 * rng.random()
        puff(f'head{placed}', (x, y, -0.2), r, heads[placed % 4], 300 + placed, lump=0.3, squash=0.6, segs=8, rings=5)
        placed += 1
for i in range(9):
    a = 2 * math.pi * i / 9; rr = 3.0 * rng.random()
    puff(f'scrub{i}', (CX + rr * 1.4 * math.cos(a), CY + rr * math.sin(a), 1.2), 1.6 + 0.6 * rng.random(), scrub, 400 + i,
         lump=0.25, squash=0.7, segs=8, rings=5)
join_all('great_barrier_reef')
export(out)
